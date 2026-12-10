# Release notes — v0.1.0-alpha.1

首个公开源码预览，提供本地运行的 RNA 序列与结构分析工作台。

## 已包含

- 项目/样本、FASTA 统计、ViennaRNA MFE 任务与 Worker。
- ENCODE RBP evidence 导入/查询能力（数据文件需自行获取）。
- WT/Mut 与 PWM 扫描工作流。
- PDB/mmCIF 序列映射和 Mol* Viewer。
- 报告预览、持久化及导出。

## 已知限制

- RiboReg 自有代码采用 Apache-2.0；第三方依赖和数据保持各自授权边界。
- CISBP-RNA 原始矩阵及 ENCODE 原始数据不随代码分发。
- GitHub Windows CI #15（提交 `783df4a`）：Python 全量测试、前端测试与构建、WebGL 探针、RNA 统计 smoke 和独立报告 smoke 通过；七模块 smoke 在 Mol* Ball & Stick 表示切换断言失败。本地完整浏览器 smoke 曾通过，该 runner 差异仍待复核。
- CI 的依赖安装在干净 Windows runner 成功。维护者 Windows 宿主机后续完成了 `pnpm install --frozen-lockfile`；独立全新 Python 环境仍未从零复验，不能据此宣称任意新机器安装已验证。
- Worker deadline 使用子进程 ready 握手后计时；既有专项测试记录短任务、超时终止和后续任务继续处理均通过。
- 全量依赖许可证审计未完成，第三方清单仍含 NEEDS_REVIEW。
- 没有完成真实人类 SNV 联合验证；项目编辑/删除入口仍缺少；部分修饰核苷酸颜色主题待改进。
- 当前版本仅定位为本地预览，不宣称可直接安全开放匿名公网写入。
