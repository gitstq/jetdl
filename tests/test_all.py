"""jetdl 全量单元测试。

使用标准库 unittest，通过本地 Range 服务器做真实端到端验证。
运行：python -m unittest discover -s tests -v
"""

from __future__ import annotations

import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jetdl import download, split_segments, effective_connections
from jetdl.checksum import normalize_spec, hash_file, verify, ChecksumMismatch
from jetdl.cli import parse_rate, filename_from_url, build_parser
from jetdl.http import probe
from tests.httpserver import RangeHTTPServer


class TestSegments(unittest.TestCase):
    def test_even_split(self):
        segs = split_segments(1000, 4)
        self.assertEqual(len(segs), 4)
        self.assertEqual(segs[0].start, 0)
        self.assertEqual(segs[-1].end, 999)
        # 覆盖完整、无重叠
        covered = []
        for s in segs:
            covered.extend(range(s.start, s.end + 1))
        self.assertEqual(covered, list(range(1000)))

    def test_small_file_not_oversplit(self):
        # 小文件应减少连接数，避免切出大量微小分段。
        self.assertEqual(effective_connections(100, 16), 1)
        self.assertEqual(len(split_segments(100, effective_connections(100, 16))), 1)
        # 大文件则允许用满连接数。
        self.assertEqual(effective_connections(100 * 1024 * 1024, 16), 16)

    def test_zero_size(self):
        self.assertEqual(split_segments(0, 8), [])


class TestChecksum(unittest.TestCase):
    def test_normalize_spec(self):
        self.assertEqual(normalize_spec("sha256:" + "a" * 64), ("sha256", "a" * 64))
        self.assertEqual(normalize_spec("b" * 32), ("md5", "b" * 32))
        self.assertIsNone(normalize_spec("garbage"))

    def test_hash_and_verify(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "f.bin"
            p.write_bytes(b"hello jetdl" * 100)
            digest = hash_file(p, "sha256")
            self.assertEqual(verify(p, "sha256:" + digest), "sha256")
            with self.assertRaises(ChecksumMismatch):
                verify(p, "sha256:" + "0" * 64)


class TestCli(unittest.TestCase):
    def test_parse_rate(self):
        self.assertEqual(parse_rate("0"), 0)
        self.assertEqual(parse_rate("1K"), 1024)
        self.assertEqual(parse_rate("2M"), 2 * 1024 ** 2)
        self.assertEqual(parse_rate("1.5G"), int(1.5 * 1024 ** 3))

    def test_filename_from_url(self):
        self.assertEqual(filename_from_url("http://x/y/file.zip?a=1"), "file.zip")
        self.assertEqual(filename_from_url("http://x/y/"), "download")

    def test_parser(self):
        args = build_parser().parse_args(["-n", "4", "--rate", "1M", "http://x/f"])
        self.assertEqual(args.connections, 4)
        self.assertEqual(args.rate, "1M")


class TestIntegration(unittest.TestCase):
    """通过本地服务器做端到端下载验证。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.payload = bytes(range(256)) * 5000  # ~1.25 MiB，确保触发分段
        (cls.root / "src.bin").write_bytes(cls.payload)
        cls.server = RangeHTTPServer(str(cls.root))
        cls.server.__enter__()
        cls.url = cls.server.url + "/src.bin"
        cls.expected_sha = hashlib.sha256(cls.payload).hexdigest()

    @classmethod
    def tearDownClass(cls):
        cls.server.__exit__(None, None, None)
        cls.tmp.cleanup()

    def test_probe(self):
        info = probe(self.url)
        self.assertEqual(info.size, len(self.payload))
        self.assertTrue(info.resumable)

    def test_segmented_download_with_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "out.bin"
            result = download(self.url, out, connections=4, quiet=True,
                              checksum="sha256:" + self.expected_sha)
            self.assertEqual(result.read_bytes(), self.payload)

    def test_single_connection(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "single.bin"
            result = download(self.url, out, connections=1, quiet=True)
            self.assertEqual(result.read_bytes(), self.payload)

    def test_creates_parent_dirs(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "a" / "b" / "out.bin"
            result = download(self.url, out, quiet=True)
            self.assertTrue(result.exists())
            self.assertEqual(result.read_bytes(), self.payload)

    def test_checksum_failure_raises(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "bad.bin"
            with self.assertRaises(ChecksumMismatch):
                download(self.url, out, quiet=True, checksum="sha256:" + "0" * 64)

    def test_resume_from_partial(self):
        """模拟中断：预置各段前半部分 + 元数据，续传后应得到完整文件。"""
        from jetdl.core import (_save_meta, _part_path, effective_connections)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "resume.bin"
            info = probe(self.url)
            segs = split_segments(info.size, effective_connections(info.size, 4))
            completed = {}
            for seg in segs:
                half = seg.length // 2
                pp = _part_path(out, seg.index)
                pp.write_bytes(self.payload[seg.start:seg.start + half])
                completed[seg.index] = half
            _save_meta(out, info, completed)
            result = download(self.url, out, connections=4, quiet=True)
            self.assertEqual(result.read_bytes(), self.payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
