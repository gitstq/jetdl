"""命令行界面：jetdl 的参数解析与用户交互。"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from . import __version__
from .core import Downloader, DownloadError
from .http import HttpError
from .progress import human_size
from .checksum import ChecksumMismatch


_URL_RE = re.compile(r"^https?://", re.IGNORECASE)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jetdl",
        description="jetdl — 零依赖、多线程、可续传的命令行下载加速器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例：\n"
               "  jetdl https://example.com/big.zip\n"
               "  jetdl -o app.zip -n 16 https://example.com/big.zip\n"
               "  jetdl --rate 2M --checksum sha256:abc123... URL\n"
               "  jetdl --list URL1 URL2 URL3\n",
    )
    parser.add_argument("urls", nargs="*", help="一个或多个下载 URL")
    parser.add_argument("-o", "--output", help="输出文件路径；多文件时视为目录")
    parser.add_argument("-n", "--connections", type=int, default=8,
                        help="并发连接数（默认 8）")
    parser.add_argument("--rate", default="0",
                        help="限速，如 500K / 2M / 1G（默认不限速）")
    parser.add_argument("-c", "--checksum",
                        help="校验和，如 sha256:<hex> 或纯十六进制串")
    parser.add_argument("--no-resume", action="store_true",
                        help="忽略断点，从头重新下载")
    parser.add_argument("--timeout", type=float, default=15.0, help="超时秒数（默认 15）")
    parser.add_argument("--retries", type=int, default=3, help="重试次数（默认 3）")
    parser.add_argument("-q", "--quiet", action="store_true", help="静默模式")
    parser.add_argument("--list", action="store_true",
                        help="队列模式：把多个 URL 依次下载到当前目录")
    parser.add_argument("-v", "--version", action="version",
                        version=f"jetdl {__version__}")
    return parser


def parse_rate(value: str) -> int:
    """把 500K / 2M / 1G 等字符串解析为字节每秒。"""
    value = value.strip().upper()
    if not value or value in ("0", "0B", "OFF"):
        return 0
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([KMGT]?)(B?)", value)
    if not m:
        raise ValueError(f"无法解析限速值：{value}")
    num = float(m.group(1))
    unit = m.group(2)
    factor = {"": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3, "T": 1024 ** 4}[unit]
    return int(num * factor)


def filename_from_url(url: str) -> str:
    """从 URL 推断文件名；无有效名称时回退为 download。"""
    clean = url.split("?", 1)[0].split("#", 1)[0]
    # 以 / 结尾通常表示目录索引，无有效文件名。
    if clean.endswith("/"):
        return "download"
    name = clean.rsplit("/", 1)[-1]
    return name or "download"


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.urls:
        parser.print_help()
        return 2

    for url in args.urls:
        if not _URL_RE.match(url):
            parser.error(f"URL 必须以 http:// 或 https:// 开头：{url}")

    try:
        rate = parse_rate(args.rate)
    except ValueError as exc:
        parser.error(str(exc))

    if args.connections < 1:
        parser.error("连接数必须 >= 1")

    multiple = len(args.urls) > 1 or args.list
    downloader = Downloader(
        connections=args.connections,
        timeout=args.timeout,
        retries=args.retries,
        rate_limit=rate,
        quiet=args.quiet,
        resume=not args.no_resume,
    )

    failures = 0
    for url in args.urls:
        if args.output:
            if multiple or Path(args.output).is_dir():
                dest = Path(args.output) / filename_from_url(url)
            else:
                dest = Path(args.output)
        else:
            dest = Path(filename_from_url(url))

        if not args.quiet:
            print(f"==> {url}\n    -> {dest}", file=sys.stderr)
        try:
            result = downloader.download(url, dest, checksum=args.checksum)
            if not args.quiet:
                size = result.stat().st_size
                print(f"    完成：{result}  ({human_size(size)})", file=sys.stderr)
        except (DownloadError, HttpError, ChecksumMismatch, ValueError, OSError) as exc:
            failures += 1
            print(f"    失败：{exc}", file=sys.stderr)

    return 1 if failures else 0
