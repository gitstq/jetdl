"""下载核心引擎。

差异化设计要点（相较传统单连接下载器）：
  1. 智能分段：按连接数把文件切成若干区间，多线程并行拉取再拼接。
  2. 断点续传：每个分段落盘到独立的 .partN 文件，中断后仅续下未完成部分。
  3. 限速：令牌桶算法在线程间共享，精确控制总带宽。
  4. 自适应降级：服务端不支持 Range 时自动回退为单连接流式下载。
  5. 原子发布：全部段完成后一次性重命名，避免产出半成品文件。
"""

from __future__ import annotations

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from . import http
from .checksum import verify
from .progress import Progress

_META_SUFFIX = ".jetdl.json"
_PART_SUFFIX = ".part"
_MIN_SEGMENT = 1024 * 1024  # 单段至少 1 MiB，避免产生过多小请求
_CHUNK = 64 * 1024  # 单次 socket 读取块大小


class DownloadError(RuntimeError):
    """下载流程中的高层错误。"""


@dataclass
class Segment:
    """一个下载区间 [start, end]（含两端）。"""

    index: int
    start: int
    end: int

    @property
    def length(self) -> int:
        return self.end - self.start + 1


class RateLimiter:
    """基于令牌桶的共享限速器，供所有下载线程共用。"""

    def __init__(self, rate_bps: int):
        self.rate = rate_bps
        self._tokens = float(rate_bps)
        self._last = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self, size: int) -> None:
        """获取 size 个令牌，不足时按需要休眠补足。"""
        if self.rate <= 0:
            return
        while size > 0:
            with self._lock:
                now = time.monotonic()
                self._tokens = min(
                    self.rate, self._tokens + (now - self._last) * self.rate
                )
                self._last = now
                take = min(self._tokens, size)
                if take <= 0:
                    wait = (size - self._tokens) / self.rate
                else:
                    self._tokens -= take
                    size -= int(take)
                    wait = 0
            if wait > 0:
                time.sleep(wait)


def split_segments(size: int, connections: int) -> list[Segment]:
    """把大小为 size 的文件均分为至多 connections 个区间。

    这是纯切分函数：只保证区间连续、无重叠、无空段，不掺入“最小段大小”
    这类策略（该策略由调用方 :class:`Downloader` 依据场景决定）。
    """
    if size <= 0:
        return []
    n = max(1, min(connections, size))
    base = size // n
    rem = size % n
    segments: list[Segment] = []
    start = 0
    for i in range(n):
        length = base + (1 if i < rem else 0)
        if length <= 0:
            continue
        segments.append(Segment(i, start, start + length - 1))
        start += length
    return segments


def effective_connections(size: int, connections: int) -> int:
    """依据文件大小返回实际使用的连接数。

    小文件不做过度切分：单段不足 _MIN_SEGMENT 时减少连接数，
    避免产生大量微小请求反而降低效率。
    """
    if size <= 0:
        return 1
    return max(1, min(connections, size // _MIN_SEGMENT or 1))


def _part_path(dest: Path, index: int) -> Path:
    return dest.with_name(dest.name + f"{_PART_SUFFIX}{index}")


def _load_meta(dest: Path, info: http.ResourceInfo) -> dict | None:
    """读取并校验续传元数据；信息不匹配则视为不可续传。"""
    meta_path = dest.with_name(dest.name + _META_SUFFIX)
    if not meta_path.exists():
        return None
    try:
        import json
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None
    token = meta.get("token")
    current = info.etag or info.last_modified or ""
    if token != current or meta.get("size") != info.size:
        return None  # 远端文件已变化，丢弃旧进度
    return meta


def _save_meta(dest: Path, info: http.ResourceInfo, completed: dict[int, int]) -> None:
    """把各段已完成字节数写入元数据文件。"""
    import json
    meta = {
        "version": 1,
        "url": info.final_url,
        "size": info.size,
        "token": info.etag or info.last_modified or "",
        "completed": {str(k): v for k, v in completed.items()},
    }
    meta_path = dest.with_name(dest.name + _META_SUFFIX)
    tmp = meta_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(meta), encoding="utf-8")
    os.replace(tmp, meta_path)


class Downloader:
    """可复用的下载器对象，支持回调与取消。"""

    def __init__(
        self,
        connections: int = 8,
        timeout: float = 15.0,
        retries: int = 3,
        rate_limit: int = 0,
        quiet: bool = False,
        resume: bool = True,
        headers: Optional[dict] = None,
    ):
        if connections < 1:
            raise ValueError("connections 必须 >= 1")
        self.connections = connections
        self.timeout = timeout
        self.retries = retries
        self.rate_limit = rate_limit
        self.quiet = quiet
        self.resume = resume
        self.headers = headers or {}
        self._cancel = threading.Event()

    def cancel(self) -> None:
        """请求取消当前下载。"""
        self._cancel.set()

    def download(
        self,
        url: str,
        dest: str | Path,
        checksum: Optional[str] = None,
    ) -> Path:
        """执行下载，返回最终文件路径。

        :param url: 下载地址
        :param dest: 本地目标路径（目录会自动创建）
        :param checksum: 可选校验和，形如 ``sha256:hex`` 或纯十六进制
        """
        self._cancel.clear()
        dest = Path(dest).expanduser()
        dest.parent.mkdir(parents=True, exist_ok=True)

        info = http.probe(url, self.timeout, self.retries)
        # 把用户自定义头合并进后续请求
        info.final_url = info.final_url or url

        if info.size == 0:
            dest.touch()
            if checksum:
                verify(dest, checksum)
            return dest

        # 不支持 Range / 大小未知 -> 单连接流式下载
        if not info.resumable or info.size < 0:
            self._download_stream(info.final_url, dest)
        else:
            self._download_segmented(info, dest)

        if checksum:
            verify(dest, checksum)
        self._cleanup(dest)
        return dest

    # ------------------------------------------------------------------ #
    # 分段下载
    # ------------------------------------------------------------------ #
    def _download_segmented(self, info: http.ResourceInfo, dest: Path) -> None:
        segments = split_segments(info.size, effective_connections(info.size, self.connections))
        progress = Progress(info.size, quiet=self.quiet)
        limiter = RateLimiter(self.rate_limit)

        meta = _load_meta(dest, info) if self.resume else None
        completed: dict[int, int] = {}
        if meta:
            completed = {int(k): int(v) for k, v in meta.get("completed", {}).items()}

        # 已完成的段直接计入进度；这里只统计确实存在的 part 文件。
        for seg in segments:
            already = completed.get(seg.index, 0)
            pp = _part_path(dest, seg.index)
            if already and pp.exists():
                actual = min(already, seg.length)
                progress.update(actual)
                completed[seg.index] = actual
            else:
                completed.pop(seg.index, None)
                pp.unlink(missing_ok=True)

        def worker(seg: Segment) -> None:
            pp = _part_path(dest, seg.index)
            already = completed.get(seg.index, 0)
            if already >= seg.length:
                return
            mode = "r+b" if already > 0 and pp.exists() else "wb"
            with open(pp, mode) as fh:
                fh.seek(already)
                start = seg.start + already
                resp = http.open_range(
                    info.final_url, start, seg.end,
                    self.timeout, self.retries, self.headers,
                )
                with resp:
                    got = 0
                    while not self._cancel.is_set():
                        block = resp.read(_CHUNK)
                        if not block:
                            break
                        limiter.acquire(len(block))
                        fh.write(block)
                        got += len(block)
                        progress.update(len(block))
                completed[seg.index] = already + got
            if self._cancel.is_set():
                raise DownloadError("下载已被取消")

        errors: list[BaseException] = []
        try:
            with ThreadPoolExecutor(max_workers=len(segments)) as pool:
                futures = [pool.submit(worker, seg) for seg in segments]
                for fut in as_completed(futures):
                    try:
                        fut.result()
                    except BaseException as exc:  # noqa: BLE001 - 汇总后统一抛出
                        errors.append(exc)
                        self._cancel.set()
        finally:
            progress.finish()
            # 保存续传元信息（失败时也保存，便于下次续传）。
            _save_meta(dest, info, completed)

        if errors:
            raise DownloadError(f"分段下载失败：{errors[0]}")

        self._assemble(dest, segments)

    def _assemble(self, dest: Path, segments: list[Segment]) -> None:
        """把所有段按序拼接为最终文件（原子替换）。"""
        tmp = dest.with_name(dest.name + ".assembling")
        with open(tmp, "wb") as out:
            for seg in segments:
                pp = _part_path(dest, seg.index)
                if not pp.exists():
                    raise DownloadError(f"缺少分段文件：{pp}")
                with open(pp, "rb") as fh:
                    while True:
                        block = fh.read(_CHUNK)
                        if not block:
                            break
                        out.write(block)
        os.replace(tmp, dest)

    # ------------------------------------------------------------------ #
    # 单连接下载
    # ------------------------------------------------------------------ #
    def _download_stream(self, url: str, dest: Path) -> None:
        progress = Progress(-1, quiet=self.quiet)
        limiter = RateLimiter(self.rate_limit)
        tmp = dest.with_name(dest.name + ".part")
        try:
            resp = http.open_stream(url, self.timeout, self.retries, self.headers)
            with resp, open(tmp, "wb") as fh:
                length = http._content_length(dict(resp.headers))
                if length > 0:
                    progress.total = length
                while not self._cancel.is_set():
                    block = resp.read(_CHUNK)
                    if not block:
                        break
                    limiter.acquire(len(block))
                    fh.write(block)
                    progress.update(len(block))
            if self._cancel.is_set():
                raise DownloadError("下载已被取消")
            os.replace(tmp, dest)
        finally:
            progress.finish()
            tmp.unlink(missing_ok=True)

    @staticmethod
    def _cleanup(dest: Path) -> None:
        """下载成功后清理所有临时文件。"""
        dest.with_name(dest.name + _META_SUFFIX).unlink(missing_ok=True)
        dest.with_name(dest.name + ".assembling").unlink(missing_ok=True)
        for p in dest.parent.glob(dest.name + _PART_SUFFIX + "*"):
            p.unlink(missing_ok=True)


def download(
    url: str,
    dest: str | Path,
    connections: int = 8,
    rate_limit: int = 0,
    checksum: Optional[str] = None,
    quiet: bool = False,
    resume: bool = True,
    timeout: float = 15.0,
    retries: int = 3,
    headers: Optional[dict] = None,
) -> Path:
    """便捷函数：一步完成下载。

    这是库模式下的主要入口：:

        from jetdl import download
        download("https://example.com/file.zip", "file.zip", connections=16)
    """
    d = Downloader(
        connections=connections,
        timeout=timeout,
        retries=retries,
        rate_limit=rate_limit,
        quiet=quiet,
        resume=resume,
        headers=headers,
    )
    return d.download(url, dest, checksum=checksum)
