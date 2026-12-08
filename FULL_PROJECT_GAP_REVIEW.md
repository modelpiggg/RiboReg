# 首次公开发布差距审查与整改优先级

审查对象：独立发布副本 `runtime-data/github-release/repo`。全部候选修改和测试数据均位于该副本；原项目源码、Git 历史和主数据库未作为写入目标。

## 源码覆盖核对

| 范围 | 原项目 | 当前候选 | 状态 |
|---|---:|---:|---|
| `apps` | 25 | 26 | 原文件完整；新增轻量 Worker subprocess target；候选版本号及许可元数据已更新 |
| `packages` | 24 | 24 | 对应完整 |
| `migrations` | 13 | 13 | 完整迁移链 |
| `scripts` | 8 | 12 | 原数据库、备份、清理、ENCODE 工具完整；新增 Windows setup/start/stop/verify |
| `tests` | 29 | 25 | 原 5 个本机 Edge/CDP 脚本未纳入；新增便携 Playwright smoke，更新 API 测试客户端 |

文件数相符不代表模块验收通过。历史数据库、ENCODE 原始文件、CISBP-RNA 矩阵、用户上传结构、Artifact、私人截图及原项目 Git 历史均不包含。仓库示例 FASTA/PWM 与 PDB 坐标明确标为合成/人工构造演示。

## 剩余差距（按优先级）

### P0：公开发布前关闭

1. **Python API 测试受当前 Windows 执行环境阻塞。** 原 Starlette TestClient、独立最小 FastAPI 测试和候选 HTTPX ASGITransport 测试均在事件循环创建 socketpair/self-pipe 时阻塞；堆栈进入 `socket.accept` fallback。候选测试客户端已换成 ASGITransport/SelectorEventLoop 以便在正常 Windows runner 执行，但本机限制仍在路由调用前阻止请求。必须在普通 Windows 或 GitHub runner 完成 API 全量验证。
2. **干净依赖安装未验证。** 本轮探测：Python index 为 Aliyun 镜像，npm registry 为官方 `registry.npmjs.org`；两者均返回 WinError 10013。当前进程继承代理变量，但未读取其值或修改网络设置；现有证据不能将故障精确归因于具体代理规则或 OS socket 限制。
3. **依赖许可未全量闭环。** Python 38 项、npm 378 项精确版本已有清单，仍有大量 `NEEDS_REVIEW`。维护者授权的 Apache-2.0 已应用于 RiboReg 自有代码；ViennaRNA 2.8.0 使用自定义 COPYING 条款，未来二进制捆绑/收费组合需另行判断。
4. **七模块真实业务验收未完成。** 本轮没有完成真实 Uvicorn+浏览器闭环；ENCODE ENCFF613UUR 和 PDB 1EHZ 获取被同一网络限制阻碍。新数据库不预置 ENCODE；CISBP-RNA 原始 SRSF9 PWM 不随仓库提供，授权未确认；没有完整核验的真实人类 SNV 候选。

### P1：首次安装与使用体验

1. 新增 Windows `setup.ps1`、`start.ps1`、`stop.ps1`、`verify.ps1`。setup 的跳过依赖安装模式已在候选副本成功创建全新隔离数据库；PowerShell 语法通过。start/verify 完整流程因前端依赖未安装及 loopback 限制未验证。
2. Windows Actions 工作流和便携 Playwright 序列统计 smoke 已加入，但尚未在 GitHub runner 实际执行。
3. 项目编辑/删除入口未实现，README 已披露。

### P2：Alpha 后续改善

1. 自动下载每个精确发行件的 LICENSE/COPYING/NOTICE 并生成完整 SBOM。
2. 补充各页中文操作教程及更多真实浏览器业务路径。
3. Linux 支持仍需独立锁文件和实际环境验收；当前声明范围为 Windows x64 / CPython 3.11。

## 本轮修复及测试证据

1. Worker 使用轻量 subprocess target，并通过 `starting` / `ready` 消息区分模块加载和计算时间；任务硬期限从 ready 后开始。
2. Worker deadline 测试改为核对 ready 后的计算耗时、终止耗时、子进程清理及超时后继续处理短任务；本轮 3/3 通过。
3. Python 非 API 集合（unit、bioinformatics、integration、worker）本轮候选源码测试为 **81 passed、2 skipped**。
4. 设置 HTTPX ASGITransport/SelectorEventLoop API test facade，保留路由、中间件、cookie/CSRF 和数据库断言；本机 loopback/self-pipe 被 OS/执行环境阻断，因此 API 测试仍未通过或执行至断言。
5. 安装脚本以 PID、进程启动时间和命令行为停止保护；setup 拒绝意外覆盖既有数据库，start 拒绝已占用端口。

## 结论

候选已可作为**私有 GitHub CI 诊断候选**，不等于所有测试通过。当前仍非 `PUBLIC_RELEASE_READY`；需要在有正常网络和 loopback 权限的 Windows runner 上完成依赖安装、Python API/全量测试、前端构建、Playwright smoke 和官方数据获取验收，再决定公开 alpha。
