# RiboReg v0.1.0-alpha.2

**面向 RNA 序列与结构分析的中文生物信息学平台**

*An open-source preview for RNA sequence, structure and RNA–RBP evidence analysis.*

RiboReg 将 RNA 序列统计、二级结构预测、结构映射、公开 RBP 实验证据、变异影响计算和分析报告放在同一个本地工作台中。程序面向课程项目、方法演示和研究原型；它不是临床诊断工具，也不把算法预测当作实验验证。

## 三维分子结构浏览 · Mol*

**支持从 RNA 序列到三维结构的联动探索。** RiboReg 使用 Mol* 展示 PDB/mmCIF 结构，配合序列—残基映射、残基选择与三种结构表示。以下展示的是此前实际浏览器验收中使用的 **RCSB PDB 1EHZ（酵母 tRNA-Phe）**，不是人工绘制的产品概念图。

![1EHZ tRNA-Phe 三维分子浏览——Cartoon 表示](docs/validation/screenshots/06-1EHZ-cartoon.png)

*1EHZ 的 Mol* 三维结构浏览：Cartoon 表示。以上为实际运行界面的历史截图，而不是可在 README 内旋转的交互式模型。*

<div align="center">
  <img src="docs/validation/screenshots/06-1EHZ-ball-and-stick.png" alt="1EHZ Ball & Stick 三维显示" width="48%">
  <img src="docs/validation/screenshots/06-1EHZ-spacefill.png" alt="1EHZ Spacefill 三维显示" width="48%">
</div>

*同一真实结构的 Ball & Stick 与 Spacefill 表示；与上方 Cartoon 对应三种已验收的结构呈现方式。*

![1EHZ RNA 序列与三维结构残基映射](docs/validation/screenshots/06-1EHZ-sequence-residue-mapping.png)

*序列—残基映射界面。历史隔离验收记录了 1EHZ chain A 的 76/76 残基映射；截图中的上传来源字段为“未核验”，不能据此宣称产品自动认证了 PDB 来源。*

> **证据边界**：上述是真实 1EHZ 结构的历史浏览器截图。当前 [Windows CI #47](https://github.com/modelpiggg/RiboReg/actions/runs/48919391023) 使用合成 PDB 验证 Mol* 交互路径，不应被表述为本轮重新完成的 1EHZ 或其他真实 PDB 验收。完整截图说明见 [截图索引](docs/validation/screenshots/README.md)。

> **版本定位（2026-12-12）**：`v0.1.0-alpha.2` 是 `alpha.1` 后续的 Windows 稳定性修复预览，修复 PowerShell 安装/启动/停止/核验、Worker ready 协同和源码归档安全检查。14 文件修复提交 [b1c51fe](https://github.com/modelpiggg/RiboReg/commit/b1c51feef956bb35963692f3fef8de9b19600ff6) 已通过 [Windows CI #44](https://github.com/modelpiggg/RiboReg/actions/runs/48918222248)，并通过 [PR #4](https://github.com/modelpiggg/RiboReg/pull/4) 合并到 `main`。原 `alpha.1` 版本 [CI #41](https://github.com/modelpiggg/RiboReg/actions/runs/48552040854) / [#42](https://github.com/modelpiggg/RiboReg/actions/runs/48559716297) 的历史记录保持不变。CI 使用合成序列、PWM 与演示 PDB 验证功能路径，不代表真实 ENCODE 数据导入、真实 PDB 映射、真实人类 SNV 或实验结合结论通过了本轮验证；干净 Windows Server 2025 runner 的成功也不等同于多台 Windows 10/11 个人设备安装验收。

## 界面预览

以下为此前真实浏览器验收截图，按画面核对后整理；不是当前提交新截取的截图。三维结构浏览的实际截图已置于本 README 前部，便于直接查看。公开图不含会话 Cookie 或私人序列。RBP 和 SNV 的已保存截图证据当前不齐，因此这里不放 API 输出或合成占位图冒充浏览器结果。完整截图索引和来源说明见 [`docs/validation/screenshots/README.md`](docs/validation/screenshots/README.md)。

![项目概览](docs/validation/screenshots/01-project-overview-desktop.png)

*项目概览：项目与样本查看、近期任务入口。项目编辑/删除尚未实现。*

![1EHZ tRNA-Phe 序列统计](docs/validation/screenshots/02-public-tRNA-Phe-sequence-statistics.png)

*RCSB PDB 1EHZ 的酵母 tRNA-Phe chain A；76 nt、GC 53.9%。修饰碱基在序列统计/MFE 中按母碱基归一。*



<details>
<summary>单任务分析报告预览（展开）</summary>

![单任务报告预览](docs/validation/screenshots/07-single-task-report-preview.png)

报告对应成功完成的序列统计任务；当前支持单任务报告，不支持多模块综合报告。

</details>

## 项目目标与特点

- 在一处查看序列、结构和公开实验记录。
- 用项目、样本、任务、结果和报告组织本地分析。
- 保留算法参数、软件版本和数据来源字段，便于复核。
- 默认本机运行；访客工作空间功能用于本地体验，不代表已完成公网安全部署。
- 不随仓库捆绑 ENCODE 原始文件或授权未明确的 CISBP-RNA PWM。

## 七个功能模块

1. **项目概览**：创建项目、查看项目与样本、查看近期任务并进入分析工作台。当前无项目编辑/删除入口。
2. **RNA 序列分析**：解析 FASTA、检查 RNA 字母表并计算长度、碱基组成和 GC 含量。
3. **RNA 二级结构**：调用 ViennaRNA 计算 MFE 和 dot-bracket；结果是算法预测。
4. **RBP 实验证据**：查询本地已导入的 ENCODE eCLIP peak 和来源信息。新建数据库默认没有 ENCODE 记录。
5. **突变影响分析**：比较 WT/Mut 序列的结构和 PWM 命中；合成 SNV 只用于流程体验，不代表真实人类变异或实验结果。
6. **结构浏览**：用 Gemmi 解析 PDB/mmCIF、Biopython PairwiseAligner 映射序列，使用 Mol* 查看实际结构与残基联动。
7. **分析报告**：预览、保存、重开并导出 Markdown/HTML 报告。

## 技术栈

- Python 3.11；FastAPI、SQLAlchemy、Alembic、SQLite。
- ViennaRNA 2.8.0、Biopython 1.88、Gemmi 0.7.5。
- React 19、TypeScript 7、Vite 8、Mol* 5.13.1、Three.js。
- Node.js 26.14.x、pnpm 12.25.1。

`pylock.toml` 是 **Windows x64 / CPython 3.11** 的平台锁定记录，不是跨平台锁文件。当前 pip 安装流程按 `pyproject.toml` 的范围安装依赖；其他操作系统须重新解析并验证依赖。

## 架构

```mermaid
flowchart LR
  Browser[React + Vite] -->|HTTP / same-origin proxy| API[FastAPI]
  API --> DB[(SQLite / WAL)]
  API --> Files[本地 Artifact 与上传文件]
  API --> Queue[(SQLite task queue)]
  Worker[独立 Python Worker] --> Queue
  Worker --> Bio[ViennaRNA / Biopython / Gemmi]
  Worker --> DB
  API --> Public[本地导入的 ENCODE 与 PWM 参考数据]
```

API 创建任务并返回 task ID；Worker 从 SQLite 队列领取任务，计算后保存结果；前端轮询任务状态并读取结果。API 和 Worker 必须指向同一数据库文件。数据库、上传文件和 Artifact 不应放入 Web 静态目录。

组件职责和数据流见 [`ARCHITECTURE.md`](ARCHITECTURE.md)。

## Windows 环境要求

- Windows 10/11 x64。
- Python 3.11 x64；推荐独立 Conda 环境。
- Node.js 26.14.x、Corepack/pnpm 12.25.1。
- Git。
- 结构映射/浏览需要本机 Python 包 Gemmi、Biopython；MFE 需要 ViennaRNA wheel 可用于当前 Python/Windows。
- 不需要 GPU、Docker、WSL 或公网账号。

## Windows 安装与首次启动

以下命令在仓库根目录使用 PowerShell。首次安装需要能访问 Python 包源和 npm registry。

也可用脚本执行依赖安装和本地数据库初始化：

```powershell
conda activate riboreg
$env:RIBOREG_PYTHON = (Get-Command python).Source
.\scripts\setup.ps1
.\scripts\start.ps1
```

平台打开后，另开 PowerShell 运行 `.\scripts\verify.ps1` 做 API、Worker、Web 与合成 RNA 统计 smoke 检查；结束时运行 `.\scripts\stop.ps1`。脚本将数据库和日志放在 `runtime-data\local\`，遇到已有数据库或被占用端口会停止并保留现状。手动启动方法如下。

### 1. 获取源码并建立 Python 环境

```powershell
git clone https://github.com/modelpiggg/RiboReg.git
cd RiboReg
conda env create -f environment.yml
conda activate riboreg
python --version
```

Python 应为 3.11.x。也可以使用其他 Python 3.11 虚拟环境；请勿使用 Python 3.13。

### 2. 安装 Python 项目

```powershell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pip check
```

`pyproject.toml` 声明项目运行和测试依赖。`pylock.toml` 当前只针对 Windows x64 / Python 3.11；它不应被其他平台直接复用。由于 pip 当前没有对该文件的通用安装入口，本教程使用项目元数据安装，不宣称完全哈希锁定的离线复现。

### 3. 安装前端依赖

```powershell
corepack enable
corepack prepare pnpm@12.25.1 --activate
pnpm install --frozen-lockfile
```

### 4. 初始化数据库

```powershell
New-Item -ItemType Directory -Force runtime-data | Out-Null
$env:RIBOREG_DATABASE_PATH = Join-Path $PWD 'runtime-data\riboreg.db'
python scripts\database.py upgrade
```

迁移命令只应指向你自己的本地数据库。不要用本地现有数据库做测试。服务默认不自动迁移；生产/已有数据升级前需先备份并核对目标路径。

### 5. 分别启动 API、Worker、Web

在三个 PowerShell 终端中均先进入仓库根目录，并设置相同数据库路径：

**终端 1：API**

```powershell
conda activate riboreg
$env:RIBOREG_DATABASE_PATH = Join-Path $PWD 'runtime-data\riboreg.db'
python -m uvicorn riboreg_api.main:app --app-dir apps/api/src --host 127.0.0.1 --port 8000
```

**终端 2：Worker**

```powershell
conda activate riboreg
$env:RIBOREG_DATABASE_PATH = Join-Path $PWD 'runtime-data\riboreg.db'
python -m riboreg_worker.main
```

**终端 3：Web**

```powershell
pnpm dev
```

浏览器打开 `http://127.0.0.1:5173`。开发服务器将 `/api` 请求代理到 `http://127.0.0.1:8000`。本机首次访问会自动初始化访客工作空间。停止服务时在各自终端按 `Ctrl+C`。

也可通过 `RIBOREG_PYTHON` 指定 Python 3.11 可执行文件。访客 Cookie 及数据保留规则见安装目录中的 `docs/guides/PUBLIC_GUEST_WORKSPACES.md`。

## 首次体验

1. 打开首页并进入“项目概览”，创建一个项目。
2. 进入分析工作台，粘贴示例 FASTA：

   ```text
   >demo_rna
   GGGAAACCC
   ```
   也可打开 `examples/synthetic-rna.fasta` 复制序列；合成 PWM 示例见 `examples/synthetic-pwm.json`。
3. 选择序列统计或 ViennaRNA MFE，提交后确保 Worker 终端保持运行。
4. 查看任务结果；已保存任务可从任务历史重新打开。
5. 可用内置演示结构预览 Mol*。上传自己的 PDB/mmCIF 后会替换预览。
6. 生成报告并在报告模块保存或导出。

示例序列是功能演示输入，不是实验样本。公开 ENCODE 记录和参考 PWM 需按 `DATA_SOURCES_AND_ATTRIBUTION.md` 单独获取/导入。

## 七个模块的首次操作

1. **项目概览**：创建项目后进入详情，查看关联样本和任务；当前版本提供创建和查看，没有项目编辑/删除入口。
2. **序列分析**：在工作台粘贴 FASTA，选择“序列组成分析”并提交；Worker 完成后可从最近任务重新打开结果。
3. **二级结构**：选择“ViennaRNA MFE 二级结构”；结果包含 dot-bracket 和 MFE，属于算法预测。
4. **RBP 证据**：新数据库默认没有 ENCODE peak。可从官方 accession 获取文件，再运行 `python scripts/fetch_encode_eclip.py --local-file <本地文件>` 校验来源 MD5 和格式后导入。
5. **突变影响**：在工作台填写 WT、变异位置和 REF/ALT，按需使用用户 PWM。合成扰动只用于算法流程体验，不是已验证的人类真实 SNV。
6. **结构浏览**：内置结构是人工构造演示坐标。选择 RNA 样本与序列版本，上传自己的 PDB/mmCIF，再提交映射。
7. **分析报告**：选择已完成任务生成预览，保存后可从历史重开，并下载 Markdown 或 HTML。报告中的 PWM 命中和结构预测属于计算结果。

ENCODE 下载、PWM 输入和结构映射的细节见 `INSTALLATION_GUIDE.md` 与 `DATA_SOURCES_AND_ATTRIBUTION.md`。CISBP-RNA 原始矩阵不随仓库提供；其矩阵文件再分发权限尚未确认。

## 测试与构建

**alpha.2 修复验证：**[Windows CI #44（修复分支）](https://github.com/modelpiggg/RiboReg/actions/runs/48918222248) 通过 Python 完整测试、前端测试与生产构建、源码包环境与私有运行数据排除核验、隔离数据库初始化及 API/Worker/Web/Playwright 浏览器 smoke。此前的 alpha.1 测试链接属于独立的历史版本，不应视作 alpha.2 的新增真实数据验证。

```powershell
python -m pytest tests -q
pnpm test
pnpm --filter @riboreg/web build
```

GitHub Actions 的 Windows CI 在干净 Windows runner 上安装依赖，运行 Python 全量测试、Vitest、TypeScript/Vite 构建，并启动隔离 API、Worker、Web，执行 Chromium WebGL 探针及浏览器 smoke。[Windows CI #41（main）](https://github.com/modelpiggg/RiboReg/actions/runs/48552040854) 与 [Windows CI #42（v0.1.0-alpha.1 标签）](https://github.com/modelpiggg/RiboReg/actions/runs/48559716297) 对应提交 `13b9c42f014b964a864f9a257af1297d4e1e05db`，均通过。七模块综合测试使用仓库内合成 FASTA、合成 PWM 和人工构造的 RNA 发卡 PDB；它验证功能路径，不构成真实 ENCODE 数据导入、真实 PDB 映射或实验结论的证据。

## 已核验的公开数据案例

- **RCSB PDB 1EHZ**：酵母 tRNA-Phe，auth chain A，76 个聚合物残基；历史隔离测试中序列映射 identity/coverage 均为 100%。ViennaRNA 2.8.0 在 37 °C 对母碱基归一化序列计算 MFE −22.40 kcal/mol。预测不模拟化学修饰；原始 PDB 文件不随仓库分发。
- **ENCODE ENCFF613UUR / ENCSR381VNR**：本地隔离验证导入 20,810 条 SRSF9/K562/eCLIP/GRCh38 genomic intervals，并通过查询接口检索。新数据库默认没有该数据；原始 BED.gz 不随仓库分发。peak 区间不是转录本级结合结论。

案例校验值、方法和边界见 [`DATA_SOURCES_AND_ATTRIBUTION.md`](DATA_SOURCES_AND_ATTRIBUTION.md) 及本机课程交付材料；截图和测试没有把合成 PWM/SNV 说成实验结果。

## 数据来源与引用

详见 [`DATA_SOURCES_AND_ATTRIBUTION.md`](DATA_SOURCES_AND_ATTRIBUTION.md)。ENCODE 文件需用户本地获取并核对 accession/校验值；CISBP-RNA 原始矩阵授权未确认，不随仓库发布。PDB 结构需保留结构编号及来源。公开 peak 是实验区域证据，不直接证明某个转录本或条件下必然结合。

## 已知限制

以下限制在 alpha.2 中仍然适用；本次修复不引入新的生物学模型或临床证据。

- 尚无通过完整 WGS → GRCh38 → exon/peak → 转录本 REF/ALT 核验链的真实人类 SNV 候选。
- PWM 匹配是算法预测，不是 eCLIP 或结合实验结果。
- 项目编辑/删除操作尚未提供。
- 修饰核苷酸的 Mol* 配色仍有默认颜色回退，颜色图例需进一步完善。
- Windows CI #41/#42 已在干净 Windows Server 2025 runner 完成依赖安装、全量 Python 测试、前端构建和浏览器 smoke；这不等同于已在多台 Windows 10/11 用户设备上完成独立安装验收。
- Worker deadline 从子进程 ready 后开始计时；候选专项测试曾通过短任务、超时终止及超时后继续处理。该证据不代替本轮重新运行。
- Windows CI #41/#42 已通过合成演示结构上的三种 Mol* 表示切换、颜色模式、链选择、序列刷新、合成映射、残基选择、刷新恢复和不支持格式反馈；真实 PDB 的映射仍需独立验收。
- 本地 Windows 验收不证明 Linux 兼容，也不构成公网匿名写服务安全验收。
- 依赖许可清单仍有待复核项；ViennaRNA 2.8.0 有独立的自定义条款。

## 许可证

项目自有代码采用 Apache License 2.0，见根目录 `LICENSE` 和 `NOTICE`。该许可证不覆盖第三方依赖、ENCODE/CISBP-RNA 数据或用户上传内容；具体边界见 `DEPENDENCY_LICENSES.md`、`THIRD_PARTY_NOTICES.md` 与 `DATA_SOURCES_AND_ATTRIBUTION.md`。


## 版本与发布记录

- [v0.1.0-alpha.2 修复说明](RELEASE_NOTES.md) 与 [CHANGELOG](CHANGELOG.md)；以 GitHub Releases 中实际创建的标签为正式版本标识。
- [v0.1.0-alpha.1（历史预览版）](https://github.com/modelpiggg/RiboReg/releases/tag/v0.1.0-alpha.1)。
