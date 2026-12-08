# Contributing

感谢参与 RiboReg。当前仓库是早期预览版，提交贡献前请先开 Issue 说明问题或改动范围。

## 开发要求

- Python 3.11；前端使用仓库 `packageManager` 声明的 pnpm 版本。
- 不提交 `runtime-data/`、数据库、用户上传文件、Artifact、密钥、ENCODE 原始文件或未获再分发许可的 PWM。
- 科学计算变更必须附测试，并说明输入、参数、数据来源和已知边界。
- 合成数据需明确标记为合成数据；算法预测不能表述为实验验证。
- 不要将用户数据放入测试夹具或截图。

## 本地检查

```powershell
python -m pytest tests -q
pnpm test
pnpm --filter @riboreg/web build
git diff --check
```

Windows 下如 Starlette TestClient 卡在 asyncio socketpair 初始化，应提交堆栈和环境信息，不要跳过断言或报告为通过。

贡献内容依赖项目贡献流程的明确许可；提交前确认你有权贡献相关代码、文档和素材。当前仓库未设置 CLA 或 DCO 流程。
