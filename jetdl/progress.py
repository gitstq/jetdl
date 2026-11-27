"""终端进度显示模块。

线程安全地聚合各分块的下载字节数，渲染进度条 / 速度 / 剩余时间。
"""

from __future__ import annotations

import sys
import threading
import time


def human_size(num: float) -> str:
    """把字节数格式化为人类可读大小。"""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(num) < 1024.0:
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024.0
    return f"{num:.1f} PB"


class Progress:
    """聚合下载进度并周期性刷新到 stderr。

    各下载线程通过 :meth:`update` 累加字节数；内部用一个单独的计算得到
    瞬时速度，并据此估算 ETA。
    """

    def __init__(self, total: int, quiet: bool = False, width: int = 32):
        self.total = total if total > 0 else -1
        self.quiet = quiet
        self.width = width
        self._done = 0
        self._lock = threading.Lock()
        self._last_done = 0
        self._last_time = time.monotonic()
        self._speed = 0.0
        self._start = self._last_time
        self._closed = False

    def update(self, n: int) -> None:
        """累加已下载的字节数 n。"""
        if self.quiet:
            return
        with self._lock:
            self._done += n

    def _snapshot(self) -> tuple[int, float]:
        """返回 (已完成字节, 瞬时速度 B/s)，并刷新速度采样。"""
        now = time.monotonic()
        with self._lock:
            done = self._done
        elapsed = now - self._last_time
        if elapsed >= 0.3:
            self._speed = (done - self._last_done) / elapsed
            self._last_done = done
            self._last_time = now
        return done, self._speed

    def render(self) -> None:
        """刷新一行进度到 stderr（非静默模式下）。"""
        if self.quiet:
            return
        done, speed = self._snapshot()
        if self.total > 0:
            pct = min(100.0, done / self.total * 100)
            filled = int(self.width * pct / 100)
            bar = "█" * filled + "░" * (self.width - filled)
            eta = ""
            if speed > 0:
                remain = max(0, self.total - done) / speed
                eta = f" ETA {self._fmt_time(remain)}"
            line = (f"\r  {bar} {pct:5.1f}%  "
                    f"{human_size(done)}/{human_size(self.total)}  "
                    f"{human_size(speed)}/s{eta}")
        else:
            line = f"\r  {human_size(done)}  {human_size(speed)}/s"
        sys.stderr.write(line.ljust(78))
        sys.stderr.flush()

    def finish(self) -> None:
        """结束显示：强制刷新一行最终状态并换行。"""
        if self.quiet or self._closed:
            return
        self._closed = True
        self.render()
        sys.stderr.write("\n")
        sys.stderr.flush()

    @staticmethod
    def _fmt_time(seconds: float) -> str:
        """把秒数格式化为 mm:ss 或 h:mm:ss。"""
        seconds = int(seconds)
        if seconds < 60:
            return f"0:{seconds:02d}"
        if seconds < 3600:
            return f"{seconds // 60:02d}:{seconds % 60:02d}"
        return f"{seconds // 3600}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"
