<div align="center">

# jetdl

**A zero-dependency, multi-threaded, resumable command-line download accelerator**

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](#-packaging--deployment)

**Language / 语言：** [简体中文](README.md) · [繁體中文](README.zh-TW.md) · [English](README.en.md)

</div>

---

## 🎉 Introduction

`jetdl` is a download accelerator written in **pure Python standard library** — no third-party packages, no install step, just run it. It splits a large file into several ranges, fetches them in parallel across threads, and stitches them back together, typically reaching several times the speed of a single connection. If the transfer is interrupted, you don't start over — it resumes exactly where it left off.

It works both as a command-line tool and as a Python library you can drop into your own project:

```python
from jetdl import download

download("https://example.com/big.zip", "big.zip", connections=16)
```

The idea is simple: **downloading shouldn't sacrifice portability for speed, or reliability for lightness.** A single-file, zero-dependency implementation packs in segmented acceleration, resumable transfers, rate limiting, and integrity verification.

---

## ✨ Features

- 🚀 **Multi-threaded segmentation** — automatically splits a file into N ranges downloaded in parallel; the connection count is configurable and small files use fewer segments
- 🔄 **Resumable downloads** — each segment is written to disk independently, so interruptions only re-fetch what is missing; stale progress is discarded if the remote file changes
- 🛡️ **Integrity verification** — built-in MD5 / SHA1 / SHA256 hashing verifies the file after download and rejects corruption
- 🐢 **Smart rate limiting** — a token bucket shared across threads controls total bandwidth precisely without flooding your network
- 🔁 **Retry with graceful fallback** — transient errors and rate limits trigger exponential-backoff retries; servers without Range support fall back to a single stream seamlessly
- 🧩 **Zero third-party dependencies** — standard library only, runs without `pip install`
- 🌍 **Truly cross-platform** — works on Windows, macOS, and Linux; packages into a single `.pyz` file
- 📦 **Batch queue downloads** — fetch multiple URLs in one command with automatic naming and per-item summaries
- 🎚️ **Library + CLI** — use `jetdl URL` directly or `import jetdl` for flexible integration
- 📊 **Live progress display** — progress bar, speed, and estimated time remaining at a glance, with a fully silent mode

---

## 🚀 Quick Start

jetdl requires **Python 3.9+** and needs no dependencies.

**Option 1: Run the single file (recommended)**

Grab `jetdl.pyz` from [Releases](https://github.com/gitstq/jetdl/releases):

```bash
python jetdl.pyz https://example.com/big.zip
```

**Option 2: Clone and run from source**

```bash
git clone https://github.com/gitstq/jetdl.git
cd jetdl
python -m jetdl https://example.com/big.zip
```

**Option 3: Install as a CLI tool**

```bash
pip install .
jetdl https://example.com/big.zip
```

That's it — your first file is downloaded.

---

## 📖 Usage Guide

### Command line

```bash
# Basic download (8 connections by default)
jetdl https://example.com/big.zip

# Specify output path and connection count
jetdl -o ./downloads/app.zip -n 16 https://example.com/big.zip

# Rate-limited download (2 MB per second)
jetdl --rate 2M https://example.com/big.zip

# Verify SHA256 after download
jetdl -c sha256:9f86d081884c7d659a2feaa0c55ad015... https://example.com/big.zip

# Resume / force a fresh download
jetdl https://example.com/big.zip             # resumes by default
jetdl --no-resume https://example.com/big.zip  # start from scratch

# Batch queue into a directory
jetdl --list -o ./downloads URL1 URL2 URL3

# Quiet mode (for scripts)
jetdl -q -o out.bin https://example.com/big.zip
```

**Common options:**

| Option | Description | Default |
| --- | --- | --- |
| `-o, --output` | Output file or directory | inferred from URL |
| `-n, --connections` | Concurrent connections | `8` |
| `--rate` | Rate limit, e.g. `500K` / `2M` / `1G` | unlimited |
| `-c, --checksum` | Checksum, `sha256:<hex>` or plain hex | none |
| `--no-resume` | Ignore saved progress and restart | off |
| `--timeout` | Request timeout in seconds | `15` |
| `--retries` | Number of retries on failure | `3` |
| `-q, --quiet` | Quiet mode | off |
| `--list` | Queue mode for multiple URLs | off |

### As a library

```python
from jetdl import download, Downloader, verify

# One-shot download
download("https://example.com/big.zip", "big.zip", connections=16, rate_limit=2*1024**2)

# Reusable, cancellable downloader
d = Downloader(connections=8, rate_limit=1024**2)
d.download("https://example.com/a.zip", "a.zip")
d.cancel()  # interrupt when needed

# Verify an existing file independently
verify("big.zip", "sha256:9f86d081...")
```

---

## 💡 Design & Iteration

jetdl focuses on "doing one thing extremely well." Compared with similar tools, its trade-offs show up in these areas:

| Dimension | Traditional single-connection | jetdl's approach |
| --- | --- | --- |
| Speed | Limited by server and link | Parallel segments aggregate bandwidth |
| Interruption recovery | Start over | Segment files + metadata, only missing parts |
| Server compatibility | Requires Range | Detects and falls back to single stream |
| Correctness | Trusts a completed file | Built-in hashing rejects corrupted files |
| Portability | Often needs compilation or deps | Pure stdlib, single file, cross-platform |
| Bandwidth friendliness | All-out or nothing | Shared token bucket for precise throttling |

**Roadmap:**

- **v1.0.0** — multi-threaded segmentation, resumable transfers, rate limiting, verification, queue, and dual-form API all delivered
- **Next (planned)** — visual resume management, multi-source mirror acceleration, per-segment hash verification, optimized queue scheduling

> Our rule: every feature needs a test behind it. We'd rather ship less than leave anything half-finished.

---

## 📦 Packaging & Deployment

**One-command packaging into a cross-platform single file:**

```bash
python build.py --checksum
# outputs: dist/jetdl.pyz + dist/SHA256SUMS
```

The resulting `.pyz` runs on any platform with Python 3.9+:

```bash
python jetdl.pyz --help
```

**Build a standard Python distribution:**

```bash
make build     # produce sdist + wheel into dist/
make install   # editable install
```

**Verify a release artifact:**

```bash
cd dist && sha256sum -c SHA256SUMS
```

**Run the test suite from source:**

```bash
make test
# or: python -m unittest discover -s tests -v
```

The project includes 14 unit tests covering segmentation strategy, checksums, CLI parsing, and end-to-end download plus resume against a local Range server.

---

## 🤝 Contributing

Contributions of any kind are welcome. Before submitting, please note:

1. Fork the repo and create a feature branch: `git checkout -b feat/your-feature`
2. Follow the [Angular commit convention](https://www.conventionalcommits.org/): `feat:` / `fix:` / `docs:` / `refactor:` / `test:`
3. Add unit tests for new features and keep `make test` green
4. Preserve the zero-dependency design principle
5. Open a Pull Request describing the motivation and scope of your change

See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

---

## 📄 License

This project is open-sourced under the [MIT License](LICENSE) — free to use, modify, and commercialize, provided the copyright notice is retained.

> jetdl is an independent implementation. It only references the general product concept of download accelerators and contains no source code from any third-party project.
