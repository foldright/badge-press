# AGENTS.md

## 测试文档与执行报告

- 测试用例（Case 梳理）放在 `docs/`，只写用例设计、分类与预期，不写执行工具、执行方式或实际结果。
- 测试执行统一放在 `docs.local/` 下的测试执行目录（`docs.local/test-execution/`）。
- 每次测试执行单独建一个子目录，命名建议 `YYYY-MM-DD-<主题>/`，目录内放本次执行报告（如 `report.md`）及本次证据（如 `evidence/`）。
- `docs.local/` 不进 Git，测试执行相关内容不要写入 `docs/`。
