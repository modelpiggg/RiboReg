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
- 修正 Worker deadline 计时基准后，当前非 API 测试为 81 passed、2 skipped；deadline 专项 3/3 通过。API/full pytest 仍在当前 Windows 执行环境的 socketpair 初始化处阻塞，未计为通过。
- 候选副本加入子进程 ready 握手，使 Worker 任务期限从计算开始计时；干净 Windows runner 复核仍待完成。
- 干净 Windows Python/npm 依赖安装受本机 registry 网络权限限制，本轮未确认新用户安装成功。
- 全量依赖许可证审计未完成，第三方清单仍含 NEEDS_REVIEW。
- 没有完成真实人类 SNV 联合验证；项目编辑/删除入口仍缺少；部分修饰核苷酸颜色主题待改进。
- 当前版本仅定位为本地预览，不宣称可直接安全开放匿名公网写入。
