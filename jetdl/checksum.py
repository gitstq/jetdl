"""文件完整性校验模块。

支持 md5 / sha1 / sha256 等标准哈希算法，采用分块读取以适配大文件。
"""

from __future__ import annotations

import hashlib
from pathlib import Path

_CHUNK = 1024 * 1024  # 1 MiB
_SUPPORTED = {"md5", "sha1", "sha224", "sha256", "sha384", "sha512"}


class ChecksumMismatch(RuntimeError):
    """实际哈希与期望值不一致。"""


def normalize_spec(spec: str | None) -> tuple[str, str] | None:
    """解析校验和说明。

    接受两种写法：
      * ``"sha256:<hex>"`` —— 显式指定算法
      * ``"<hex>"`` —— 根据长度自动推断（32/40/64/96/128 位十六进制）

    返回 ``(算法名, 期望十六进制串)``；无法解析时返回 ``None``。
    """
    if not spec:
        return None
    spec = spec.strip()
    if ":" in spec:
        algo, expected = spec.split(":", 1)
        algo = algo.strip().lower()
        expected = expected.strip().lower()
        if algo in _SUPPORTED and expected:
            return algo, expected
        return None
    hexstr = spec.lower()
    by_len = {32: "md5", 40: "sha1", 56: "sha224", 64: "sha256", 
              96: "sha384", 128: "sha512"}
    algo = by_len.get(len(hexstr))
    if algo and all(c in "0123456789abcdef" for c in hexstr):
        return algo, hexstr
    return None


def hash_file(path: str | Path, algo: str = "sha256") -> str:
    """流式计算文件哈希，返回小写十六进制字符串。"""
    algo = algo.lower()
    if algo not in _SUPPORTED:
        raise ValueError(f"不支持的哈希算法：{algo}")
    digest = hashlib.new(algo)
    with open(path, "rb") as fh:
        while True:
            block = fh.read(_CHUNK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def verify(path: str | Path, spec: str) -> str:
    """按 spec 校验文件，成功返回算法名，失败抛出 ChecksumMismatch。"""
    parsed = normalize_spec(spec)
    if parsed is None:
        raise ValueError(f"无法识别的校验和说明：{spec}")
    algo, expected = parsed
    actual = hash_file(path, algo)
    if actual != expected:
        raise ChecksumMismatch(
            f"校验失败（{algo}）：期望 {expected}，实际 {actual}"
        )
    return algo
