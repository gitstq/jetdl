<div align="center">

# jetdl

**零相依 · 多執行緒 · 可續傳的命令列下載加速器**

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](#-打包部署)

**語言 / Language：** [简体中文](README.md) · [繁體中文](README.zh-TW.md) · [English](README.en.md)

</div>

---

## 🎉 介紹

`jetdl` 是一個用**純 Python 標準函式庫**打造的下載加速器——不需安裝任何第三方套件，下載完就能用。它把一個大檔案切成多個區間，用多執行緒平行抓取再拼接，速度通常可達單連接的數倍；中途斷線也不必重頭來過，續傳會從中斷點接著下載。

它既能當命令列工具使用，也能當成 Python 函式庫整合進你的專案：

```python
from jetdl import download

download("https://example.com/big.zip", "big.zip", connections=16)
```

設計理念很單純：**下載這件事，不該為了追求速度就犧牲可攜性，也不該為了輕量就捨棄可靠性。** jetdl 用單一檔案、零相依的實作，把分段加速、斷點續傳、限速、校驗這些能力全部裝進去。

---

## ✨ 特性

- 🚀 **多執行緒分段加速** —— 自動把檔案切成 N 段平行下載，執行緒數可設定，小檔案會自動減段避免過度切分
- 🔄 **斷點續傳** —— 每段獨立寫入磁碟，中斷後只補未完成的部分；服務端檔案有變動時自動作廢舊進度
- 🛡️ **完整性校驗** —— 內建 MD5 / SHA1 / SHA256 等雜湊校驗，下載完自動比對，杜絕損壞檔案
- 🐢 **智慧限速** —— 權杖桶（token bucket）演算法在執行緒間共用，精確控制總頻寬，不拖垮網路
- 🔁 **自動重試降級** —— 遇到限流或暫時性錯誤會以指數退避重試；服務端不支援 Range 時自動退回單連接
- 🧩 **零第三方相依** —— 僅使用 Python 標準函式庫，不需 `pip install` 即可執行
- 🌍 **真正跨平台** —— Windows / macOS / Linux 皆可使用，可打包成單檔 `.pyz`
- 📦 **佇列批次下載** —— 一個指令下載多個 URL，自動命名並逐項彙總結果
- 🎚️ **函式庫 + CLI 雙形態** —— 既可 `jetdl URL` 直接上手，也可 `import jetdl` 靈活整合
- 📊 **即時進度顯示** —— 進度條、速度、預計剩餘時間一目了然，安靜模式可完全靜默

---

## 🚀 快速開始

jetdl 需要 **Python 3.9+**，不需安裝任何相依套件。

**方式一：直接執行單檔（推薦）**

從 [Releases](https://github.com/gitstq/jetdl/releases) 下載 `jetdl.pyz`：

```bash
python jetdl.pyz https://example.com/big.zip
```

**方式二：複製原始碼即用**

```bash
git clone https://github.com/gitstq/jetdl.git
cd jetdl
python -m jetdl https://example.com/big.zip
```

**方式三：安裝為命令列工具**

```bash
pip install .
jetdl https://example.com/big.zip
```

第一個檔案就這麼下載完成了。

---

## 📖 使用指南

### 命令列

```bash
# 基礎下載（預設 8 連接）
jetdl https://example.com/big.zip

# 指定輸出路徑與連接數
jetdl -o ./downloads/app.zip -n 16 https://example.com/big.zip

# 限速下載（每秒 2MB）
jetdl --rate 2M https://example.com/big.zip

# 下載後校驗 SHA256
jetdl -c sha256:9f86d081884c7d659a2feaa0c55ad015... https://example.com/big.zip

# 斷點續傳 / 強制重新下載
jetdl https://example.com/big.zip             # 預設續傳
jetdl --no-resume https://example.com/big.zip  # 從頭開始

# 佇列批次下載到指定目錄
jetdl --list -o ./downloads URL1 URL2 URL3

# 安靜模式（適合指令稿呼叫）
jetdl -q -o out.bin https://example.com/big.zip
```

**常用參數：**

| 參數 | 說明 | 預設值 |
| --- | --- | --- |
| `-o, --output` | 輸出檔案或目錄 | 由 URL 推斷 |
| `-n, --connections` | 並行連接數 | `8` |
| `--rate` | 限速，如 `500K` / `2M` / `1G` | 不限速 |
| `-c, --checksum` | 校驗和，`sha256:<hex>` 或純十六進位 | 無 |
| `--no-resume` | 忽略斷點重新下載 | 關 |
| `--timeout` | 請求逾時秒數 | `15` |
| `--retries` | 失敗重試次數 | `3` |
| `-q, --quiet` | 安靜模式 | 關 |
| `--list` | 佇列模式下載多個 URL | 關 |

### 當成函式庫使用

```python
from jetdl import download, Downloader, verify

# 一步下載
download("https://example.com/big.zip", "big.zip", connections=16, rate_limit=2*1024**2)

# 可重複使用、可取消的下載器
d = Downloader(connections=8, rate_limit=1024**2)
d.download("https://example.com/a.zip", "a.zip")
d.cancel()  # 必要時中斷

# 獨立校驗既有檔案
verify("big.zip", "sha256:9f86d081...")
```

---

## 💡 設計迭代

jetdl 專注於「把一件事做到極致」，與同類工具相比，取捨體現在這些地方：

| 維度 | 傳統單連接下載 | jetdl 的做法 |
| --- | --- | --- |
| 速度 | 單連接受限於服務端與鏈路 | 多段平行，聚合頻寬 |
| 中斷恢復 | 從頭再來 | 分段落碟 + 中繼資料，只補未完成部分 |
| 服務端相容 | 仰賴 Range | 偵測不支援則無縫退回單連接 |
| 正確性 | 下載完就當作可信 | 內建雜湊校驗，損壞檔案直接報錯 |
| 可攜性 | 常需編譯或裝相依 | 純標準函式庫，單檔跨平台 |
| 頻寬友善 | 不是全速就是沒有 | 共用權杖桶限速，精準控速 |

**迭代路線：**

- **v1.0.0** —— 多執行緒分段、斷點續傳、限速、校驗、佇列、雙形態 API 全部到位
- **下一階段（規劃中）** —— 斷點續傳視覺化管理、多來源鏡像加速、斷點雜湊校驗、並行佇列排程最佳化

> 我們堅持：每個新功能都要有測試守護，寧可少做，也不留半成品。

---

## 📦 打包部署

**一鍵打包成單檔（跨平台）：**

```bash
python build.py --checksum
# 產物：dist/jetdl.pyz + dist/SHA256SUMS
```

產生的 `.pyz` 在裝有 Python 3.9+ 的任意平台都能執行：

```bash
python jetdl.pyz --help
```

**建立標準 Python 發行套件：**

```bash
make build     # 產生 sdist + wheel 到 dist/
make install   # 以可編輯模式安裝
```

**校驗發布產物：**

```bash
cd dist && sha256sum -c SHA256SUMS
```

**從原始碼執行測試：**

```bash
make test
# 或：python -m unittest discover -s tests -v
```

專案包含 14 個單元測試，涵蓋分段策略、校驗和、CLI 解析，以及基於本機 Range 伺服器的端對端下載與斷點續傳驗證。

---

## 🤝 貢獻

歡迎任何形式的貢獻！提交前請留意：

1. Fork 本倉庫並建立功能分支：`git checkout -b feat/your-feature`
2. 遵循 [Angular 提交規範](https://www.conventionalcommits.org/)：`feat:` / `fix:` / `docs:` / `refactor:` / `test:`
3. 新增功能請補上單元測試，並確保 `make test` 全綠
4. 維持零第三方相依的設計原則
5. 發起 Pull Request，說明改動動機與影響範圍

詳細約定請見 [CONTRIBUTING.md](CONTRIBUTING.md)。

---

## 📄 授權

本專案採用 [MIT License](LICENSE) 開源——可自由使用、修改、商用，只需保留版權聲明。

> jetdl 為獨立自研實作，僅參考下載加速器這類工具產品概念，未使用任何第三方專案的原始碼。
