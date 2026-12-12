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
- [GitHub Windows CI #41（main）](https://github.com/modelpiggg/RiboReg/actions/runs/48552040854) 与 [#42（v0.1.0-alpha.1 标签）](https://github.com/modelpiggg/RiboReg/actions/runs/48559716297)，均针对提交 `13b9c42f014b964a864f9a257af1297d4e1e05db`：Python 全量测试、前端测试与构建、WebGL 探针、RNA 统计 smoke、七模块综合 smoke 和独立报告 smoke 全部通过。七模块浏览器验收使用合成序列、合成 PWM 和人工构造演示 PDB；真实 ENCODE 导入及真实 PDB 映射不在该轮验收范围。
- 两次 CI 均在干净 Windows Server 2025 runner 完成依赖安装与验证；不同 Windows 10/11 用户设备仍需按安装指南独立验证。
- Worker deadline 使用子进程 ready 握手后计时；既有专项测试记录短任务、超时终止和后续任务继续处理均通过。
- 第三方依赖许可证清单仍有 `NEEDS_REVIEW` 项；本仓库不捆绑 ENCODE 原始文件或 CISBP-RNA PWM。该 alpha 不作为第三方依赖二进制再分发包。
- 没有完成真实人类 SNV 联合验证；项目编辑/删除入口仍缺少；部分修饰核苷酸颜色主题待改进。
- 当前版本仅定位为本地预览，不宣称可直接安全开放匿名公网写入。
