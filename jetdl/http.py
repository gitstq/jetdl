"""HTTP 传输层。

封装 urllib.request，提供带重试（指数退避）的探测与分块下载能力。
仅使用 Python 标准库，保证零第三方依赖。
"""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Optional

USER_AGENT = "jetdl/1.0 (+https://github.com/gitstq/jetdl)"

# 可重试的 HTTP 状态码：限流、临时错误、服务端错误。
_RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


class HttpError(RuntimeError):
    """网络层错误（连接失败、非预期状态码、重试耗尽）。"""


@dataclass
class ResourceInfo:
    """远端资源的元信息。"""

    url: str
    size: int  # 总字节数；服务端未声明时为 -1
    resumable: bool  # 服务端是否支持字节范围请求
    etag: Optional[str] = None
    last_modified: Optional[str] = None
    final_url: str = ""  # 经过重定向后的最终 URL


def _open(url: str, method: str, headers: dict, timeout: float):
    """构造并发送一个请求，返回 HTTPResponse。"""
    merged = {"User-Agent": USER_AGENT, **headers}
    req = urllib.request.Request(url, method=method, headers=merged)
    return urllib.request.urlopen(req, timeout=timeout)


def _with_retries(fn: Callable, retries: int, backoff: float, what: str):
    """执行 fn，遇到可重试错误时按指数退避重试。

    fn 每轮被调用并传入当前尝试序号（从 0 开始）。
    """
    last: Optional[BaseException] = None
    for attempt in range(retries):
        try:
            return fn(attempt)
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code not in _RETRYABLE_STATUS:
                raise HttpError(f"{what} 失败：HTTP {exc.code} {exc.reason}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = exc
        if attempt < retries - 1:
            time.sleep(backoff * (2 ** attempt))
    raise HttpError(f"{what} 失败（已重试 {retries} 次）：{last}")


def probe(url: str, timeout: float = 15.0, retries: int = 3) -> ResourceInfo:
    """探测资源的大小、分块能力与校验标识。

    优先使用 HEAD；若服务端不允许 HEAD，则回退到带 ``Range: bytes=0-0``
    的 GET，从 Content-Range 中解析总大小。
    """
    def head(attempt: int):
        with _open(url, "HEAD", {}, timeout) as resp:
            return resp.status, dict(resp.headers), resp.geturl()

    status, headers, final_url = _with_retries(head, retries, 0.5, "探测资源(HEAD)")

    length = _content_length(headers)
    accept = headers.get("Accept-Ranges", "").lower()
    resumable = accept == "bytes" or (length > 0 and status == 206)

    info = ResourceInfo(
        url=url,
        size=length,
        resumable=resumable,
        etag=headers.get("ETag"),
        last_modified=headers.get("Last-Modified"),
        final_url=final_url or url,
    )

    # HEAD 未给出长度时，用 Range GET 探测（只看响应头，只读 1 字节）。
    if info.size < 0:
        def ranged(attempt: int):
            with _open(url, "GET", {"Range": "bytes=0-0"}, timeout) as resp:
                data = resp.read(1)
                return resp.status, dict(resp.headers), resp.geturl(), data

        st, hdr, final_url2, _ = _with_retries(ranged, retries, 0.5, "探测资源(Range)")
        crange = hdr.get("Content-Range", "")
        size = _content_length(hdr)
        if "/" in crange:
            try:
                size = int(crange.rsplit("/", 1)[1])
            except ValueError:
                pass
        info.size = size
        info.resumable = st == 206
        info.final_url = final_url2 or info.final_url

    return info


def _content_length(headers: dict) -> int:
    """安全解析 Content-Length，缺失或非法时返回 -1。"""
    raw = headers.get("Content-Length")
    if raw is None:
        return -1
    try:
        value = int(raw)
        return value if value >= 0 else -1
    except (TypeError, ValueError):
        return -1


def open_range(
    url: str,
    start: int,
    end: int,
    timeout: float = 15.0,
    retries: int = 3,
    headers: Optional[dict] = None,
):
    """打开一个字节范围请求 ``[start, end]``（含两端），返回响应对象。

    调用方负责在 with 语句中使用并在结束后关闭。
    """
    extra = dict(headers or {})
    extra["Range"] = f"bytes={start}-{end}"

    def attempt_open(_: int):
        return _open(url, "GET", extra, timeout)

    resp = _with_retries(attempt_open, retries, 0.5, "分块下载")
    # urllib 对 206 与非 206 都视为成功；这里严格校验。
    if resp.status not in (200, 206):
        resp.close()
        raise HttpError(f"分块下载返回异常状态码：{resp.status}")
    return resp


def open_stream(
    url: str,
    timeout: float = 15.0,
    retries: int = 3,
    headers: Optional[dict] = None,
):
    """打开整文件的流式 GET 请求。"""
    def attempt_open(_: int):
        return _open(url, "GET", dict(headers or {}), timeout)

    resp = _with_retries(attempt_open, retries, 0.5, "下载")
    if resp.status not in (200, 206):
        resp.close()
        raise HttpError(f"下载返回异常状态码：{resp.status}")
    return resp
