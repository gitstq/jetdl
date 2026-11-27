# 贡献指南 / Contributing

感谢你愿意让 jetdl 变得更好！这份指南说明如何参与开发。

## 开发环境

- Python 3.9+
- 无需安装第三方依赖；测试用标准库 `unittest`

```bash
git clone https://github.com/gitstq/jetdl.git
cd jetdl
make test
```

## 开发原则

1. **零第三方依赖** —— 核心代码只使用 Python 标准库，这是 jetdl 的立身之本。
2. **测试兜底** —— 每个新功能/bugfix 都要配单元测试，保持 `make test` 全绿。
3. **注释清晰** —— 公开 API 要有 docstring，关键算法（分段、限速、续传）要说明设计意图。

## 提交规范

采用 [Angular 提交规范](https://www.conventionalcommits.org/)：

| 类型 | 用途 |
| --- | --- |
| `feat` | 新增功能 |
| `fix` | 修复缺陷 |
| `docs` | 文档改动 |
| `refactor` | 重构（不改变行为） |
| `test` | 测试相关 |
| `chore` | 构建/工具链 |

示例：`feat(core): add mirror fallback for failed segments`

## 流程

1. Fork 仓库，创建分支 `feat/xxx` 或 `fix/xxx`
2. 编写代码 + 测试，本地全量通过
3. 提交（遵循上述规范）
4. 推送并发起 Pull Request

## 行为准则

- 尊重所有贡献者，保持友善与专业
- 不提交任何第三方项目的源代码（jetdl 为独立自研实现）

感谢你的每一次贡献！
