<div align="center">

# jetdl

**零依赖 · 多线程 · 可续传的命令行下载加速器**

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](#-打包部署)

**语言 / Language：** [简体中文](README.md) · [繁體中文](README.zh-TW.md) · [English](README.en.md)

</div>

---

## 🎉 介绍

`jetdl` 是一个用**纯 Python 标准库**写成的下载加速器——不装任何第三方包，下载即开即用。它把一个大文件切成多个区间，用多线程并行拉取再拼接，速度通常能达到单连接的数倍；中途断了也不必重来，续传会从断点继续。

它既能当命令行工具用，也能当 Python 库集成进你的项目：

```python
from jetdl import download

download("https://example.com/big.zip", "big.zip", connections=16)
```

设计初衷很简单：**下载这件事，不该为了快就牺牲可移植性，也不该为了轻量就丢掉可靠性。** jetdl 用一个单文件、零依赖的实现，把分段加速、断点续传、限速、校验这些能力全部塞进去。

---

## ✨ 特性

- 🚀 **多线程分段加速** —— 自动把文件切成 N 段并行下载，线程数可配，小文件自动降段避免过度切分
- 🔄 **断点续传** —— 每段独立落盘，中断后只补下未完成部分；服务端文件变更时自动作废旧进度
- 🛡️ **完整性校验** —— 内置 MD5 / SHA1 / SHA256 等哈希校验，下载完自动比对，杜绝损坏文件
- 🐢 **智能限速** —— 令牌桶算法在线程间共享，精确控制总带宽，不拖垮网络
- 🔁 **自动重试降级** —— 遇到限流或临时错误按指数退避重试；服务端不支持 Range 时自动回退单连接
- 🧩 **零第三方依赖** —— 仅用 Python 标准库，无需 `pip install` 即可运行
- 🌍 **真正跨平台** —— Windows / macOS / Linux 通吃，可打包为单文件 `.pyz`
- 📦 **队列批量下载** —— 一条命令下载多个 URL，自动命名、逐项汇总结果
- 🎚️ **库 + CLI 双形态** —— 既可 `jetdl URL` 直接上手，也可 `import jetdl` 灵活集成
- 📊 **实时进度展示** —— 进度条、速度、预计剩余时间一目了然，安静模式可完全静默

---

## 🚀 快速开始

 jetdl 需要 **Python 3.9+**，无需安装任何依赖。

**方式一：直接运行单文件（推荐）**

从 [Releases](https://github.com/gitstq/jetdl/releases) 下载 `jetdl.pyz`：

```bash
python jetdl.pyz https://example.com/big.zip
```

**方式二：克隆源码即用**

```bash
git clone https://github.com/gitstq/jetdl.git
cd jetdl
python -m jetdl https://example.com/big.zip
```

**方式三：安装为命令行工具**

```bash
pip install .
jetdl https://example.com/big.zip
```

第一个文件下载完成，就是这么简单。

---

## 📖 使用指南

### 命令行

```bash
# 基础下载（默认 8 连接）
jetdl https://example.com/big.zip

# 指定输出路径与连接数
jetdl -o ./downloads/app.zip -n 16 https://example.com/big.zip

# 限速下载（每秒 2MB）
jetdl --rate 2M https://example.com/big.zip

# 下载后校验 SHA256
jetdl -c sha256:9f86d081884c7d659a2feaa0c55ad015... https://example.com/big.zip

# 断点续传 / 强制重新下载
jetdl https://example.com/big.zip            # 默认续传
jetdl --no-resume https://example.com/big.zip # 从头开始

# 队列批量下载到指定目录
jetdl --list -o ./downloads URL1 URL2 URL3

# 静默模式（适合脚本调用）
jetdl -q -o out.bin https://example.com/big.zip
```

**常用参数：**

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `-o, --output` | 输出文件或目录 | URL 推断 |
| `-n, --connections` | 并发连接数 | `8` |
| `--rate` | 限速，如 `500K` / `2M` / `1G` | 不限速 |
| `-c, --checksum` | 校验和，`sha256:<hex>` 或纯十六进制 | 无 |
| `--no-resume` | 忽略断点重新下载 | 关 |
| `--timeout` | 请求超时秒数 | `15` |
| `--retries` | 失败重试次数 | `3` |
| `-q, --quiet` | 静默模式 | 关 |
| `--list` | 队列模式下载多个 URL | 关 |

### 作为库使用

```python
from jetdl import download, Downloader, verify

# 一步下载
download("https://example.com/big.zip", "big.zip", connections=16, rate_limit=2*1024**2)

# 可复用、可取消的下载器
d = Downloader(connections=8, rate_limit=1024**2)
d.download("https://example.com/a.zip", "a.zip")
d.cancel()  # 需要时中断

# 独立校验已有文件
verify("big.zip", "sha256:9f86d081...")
```

---

## 💡 设计迭代

jetdl 聚焦于「把一件事做到极致」，与同类工具相比，取舍体现在这些地方：

| 维度 | 传统单连接下载 | jetdl 的做法 |
| --- | --- | --- |
| 速度 | 单连接受限于服务端与链路 | 多段并行，聚合带宽 |
| 中断恢复 | 从头再来 | 分段落盘 + 元数据，仅补未完成部分 |
| 服务端兼容 | 依赖 Range | 探测不支持则无缝回退单连接 |
| 正确性 | 下完即信 | 内置哈希校验，损坏文件直接报错 |
| 可移植性 | 常需编译或装依赖 | 纯标准库，单文件跨平台 |
| 带宽友好 | 要么全速要么无 | 共享令牌桶限速，精准控速 |

**迭代路线：**

- **v1.0.0** —— 多线程分段、断点续传、限速、校验、队列、双形态 API 全部落地
- **下一阶段（规划）** —— 断点可视化续传管理、多源镜像加速、断点哈希校验、并发队列调度优化

> 我们坚持：每一个新特性都要有测试兜底，宁可少做，也不留半成品。

---

## 📦 打包部署

**一键打包成单文件（跨平台）：**

```bash
python build.py --checksum
# 产物：dist/jetdl.pyz + dist/SHA256SUMS
```

生成的 `.pyz` 在装有 Python 3.9+ 的任意平台都能跑：

```bash
python jetdl.pyz --help
```

**构建标准 Python 分发包：**

```bash
make build     # 生成 sdist + wheel 到 dist/
make install   # 可编辑模式安装
```

**校验发布产物：**

```bash
cd dist && sha256sum -c SHA256SUMS
```

**从源码运行测试：**

```bash
make test
# 或：python -m unittest discover -s tests -v
```

项目包含 14 个单元测试，覆盖分段策略、校验和、CLI 解析，以及基于本地 Range 服务器的端到端下载与断点续传验证。

---

## 🤝 贡献

欢迎任何形式的贡献！提交前请留意：

1. Fork 本仓库并创建特性分支：`git checkout -b feat/your-feature`
2. 遵循 [Angular 提交规范](https://www.conventionalcommits.org/)：`feat:` / `fix:` / `docs:` / `refactor:` / `test:`
3. 新增功能请补充单元测试，并确保 `make test` 全绿
4. 保持零第三方依赖的设计原则
5. 发起 Pull Request，说明改动动机与影响范围

详细约定见 [CONTRIBUTING.md](CONTRIBUTING.md)。

---

## 📄 协议

本项目采用 [MIT License](LICENSE) 开源——可自由使用、修改、商用，只需保留版权声明。

> jetdl 为独立自研实现，仅参考下载加速器这一类工具的产品概念，未使用任何第三方项目的源代码。
