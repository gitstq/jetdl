"""jetdl — 零依赖、多线程、可续传的命令行下载加速器。

库模式快速上手::

    from jetdl import download
    download("https://example.com/file.zip", "file.zip", connections=16)

主要导出：
    download       一步式下载便捷函数
    Downloader     可复用、可取消的下载器对象
    split_segments 分段策略（供测试 / 高级用法）
"""

from .core import (Downloader, DownloadError, RateLimiter, download,
                   split_segments, effective_connections)
from .checksum import ChecksumMismatch, hash_file, verify
from .http import HttpError, ResourceInfo

__version__ = "1.0.0"
__all__ = [
    "download",
    "Downloader",
    "DownloadError",
    "RateLimiter",
    "split_segments",
    "effective_connections",
    "verify",
    "hash_file",
    "ChecksumMismatch",
    "HttpError",
    "ResourceInfo",
    "__version__",
]
