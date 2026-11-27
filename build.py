#!/usr/bin/env python3
"""一键打包脚本：把 jetdl 打包成跨平台的单文件可执行归档（zipapp）。

用法：
    python build.py            # 生成 dist/jetdl.pyz
    python build.py --checksum # 同时生成 SHA256SUMS 校验文件

zipapp 产物在任意安装 Python 3.9+ 的平台（Windows / macOS / Linux）
上均可直接运行： ``python jetdl.pyz --help``。
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import tempfile
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"


def build_zipapp() -> Path:
    """构建 .pyz 单文件归档。

    通过临时暂存目录把 ``jetdl`` 作为子包放入归档根，并写入顶层
    ``__main__.py``，这样包内的相对导入才能正常工作。
    """
    DIST.mkdir(parents=True, exist_ok=True)
    out = DIST / "jetdl.pyz"
    with tempfile.TemporaryDirectory() as stage:
        stage = Path(stage)
        shutil.copytree(ROOT / "jetdl", stage / "jetdl",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (stage / "__main__.py").write_text(
            "from jetdl.cli import main\n"
            "raise SystemExit(main())\n",
            encoding="utf-8",
        )
        zipapp.create_archive(
            stage,
            target=out,
            interpreter="/usr/bin/env python3",
        )
    return out


def write_checksums(files: list[Path]) -> Path:
    """生成 SHA256SUMS 校验文件。"""
    lines = []
    for f in files:
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        lines.append(f"{digest}  {f.name}")
    out = DIST / "SHA256SUMS"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="一键打包 jetdl 为跨平台单文件")
    ap.add_argument("--checksum", action="store_true", help="生成 SHA256SUMS")
    args = ap.parse_args()

    out = build_zipapp()
    print(f"[OK] 已生成：{out}  ({out.stat().st_size} bytes)")
    if args.checksum:
        sums = write_checksums([out])
        print(f"[OK] 已生成：{sums}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
