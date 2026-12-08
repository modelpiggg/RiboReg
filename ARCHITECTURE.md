# RiboReg 系统架构

```mermaid
flowchart LR
  Browser[React + Vite] -->|same-origin HTTP| API[FastAPI]
  API --> DB[(SQLite / WAL)]
  API --> Store[本地文件存储]
  API --> Queue[(SQLite 任务队列)]
  Worker[独立 Worker] --> Queue
  Worker --> Bio[Bioengine]
  Bio --> RNA[ViennaRNA]
  Bio --> Align[Biopython]
  Bio --> Struct[Gemmi]
  Worker --> DB
  Browser --> Molstar[Mol* Viewer]
```

## 请求与任务

`apps/web/src/App.tsx` 通过 `apps/web/src/api-client.ts` 调用 FastAPI。API 入口在 `apps/api/src/riboreg_api/main.py`，访客 Cookie、Workspace 归属和 CSRF 检查在请求中间件处理。项目、样本、序列、结构、任务、结果、报告和 Artifact 使用 `packages/platform-core/src/riboreg_platform_core/infrastructure/models.py` 中的 SQLAlchemy 模型；迁移位于 `migrations/versions/`。

API 将分析任务写入 SQLite 队列并返回 task ID。独立 Worker 从队列领取任务，计算后由平台服务持久化结果并更新任务状态。API 和 Worker 必须通过相同的 `RIBOREG_DATABASE_PATH` 访问同一数据库。不要将数据库、上传文件或 Artifact 放到 Vite 的静态目录。

## 计算与可视化

`packages/bioengine/` 包含序列统计、PWM/SNV 和结构映射逻辑；`packages/platform-core/application/` 组织任务、项目和报告服务。ViennaRNA 用于二级结构预测，Biopython 用于序列/比对操作，Gemmi 用于结构文件解析。Mol* 在浏览器中显示 PDB/mmCIF 坐标。首页艺术化模型和内置 hairpin PDB 是演示视觉资源，不是实验结构。

## 公共与用户数据

公开源码不预装 ENCODE peak 或 CISBP-RNA PWM。用户从数据提供方取得资源后可按来源校验并导入；这些外部资源仍受各自条款约束。新建本地数据库从 Alembic 初始迁移升级，不依赖维护者数据库。
