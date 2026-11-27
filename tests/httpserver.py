"""测试辅助：一个支持 HTTP Range 的本地文件服务器。

仅用于测试，不依赖任何第三方包。通过 threading 在后台线程运行。
"""

from __future__ import annotations

import http.server
import os
import re
import threading


_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")


def make_handler(root: str, throttle: bool = False):
    """返回一个绑定根目录的 RequestHandler 类。

    :param root: 提供文件的根目录
    :param throttle: 为 True 时每次只写少量数据，便于测试中断续传
    """
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # 静默日志
            pass

        def _resolve(self):
            rel = self.path.split("?", 1)[0].lstrip("/")
            full = os.path.join(root, rel)
            if not os.path.isfile(full):
                return None
            return full

        def do_HEAD(self):
            full = self._resolve()
            if not full:
                self.send_error(404)
                return
            size = os.path.getsize(full)
            self.send_response(200)
            self.send_header("Content-Length", str(size))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("ETag", f'"{size}-{os.path.getmtime(full):.0f}"')
            self.end_headers()

        def do_GET(self):
            full = self._resolve()
            if not full:
                self.send_error(404)
                return
            size = os.path.getsize(full)
            rng = self.headers.get("Range")
            status = 200
            start, end = 0, size - 1
            if rng:
                m = _RANGE_RE.match(rng.strip())
                if m:
                    s, e = m.group(1), m.group(2)
                    if s:
                        start = int(s)
                        end = int(e) if e else size - 1
                    else:
                        # bytes=-N：最后 N 字节
                        length = int(e)
                        start = max(0, size - length)
                        end = size - 1
                    end = min(end, size - 1)
                    status = 206
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
            length = end - start + 1
            self.send_response(status)
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("ETag", f'"{size}-{os.path.getmtime(full):.0f}"')
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()

            with open(full, "rb") as fh:
                fh.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = fh.read(min(8192, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
                    if throttle:
                        import time
                        time.sleep(0.001)

    return Handler


class RangeHTTPServer:
    """在后台线程运行的测试服务器（上下文管理器）。"""

    def __init__(self, root: str, throttle: bool = False):
        self.handler = make_handler(root, throttle)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), self.handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        host, port = self.server.server_address[:2]
        return f"http://{host}:{port}"

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
