# RiboReg v0.1.0-alpha.2 安装指南（Windows）

本指南对应 Windows 10/11 x64、Python 3.11、Node.js 26.14.x 和 pnpm 12.25.1。请在仓库根目录执行命令。首次安装需要连接所配置的 Python 包源和 npm registry；若出现网络或 registry 权限错误，请先解决本机网络访问问题，不要跳过依赖安装或使用其他版本锁文件。

**alpha.2 修复核验（2026-12-12）**：[Windows CI #44](https://github.com/modelpiggg/RiboReg/actions/runs/48918222248) 在 Windows runner 上通过 Python/前端测试、源码归档检查、隔离数据库初始化及 API/Worker/Web/Chromium smoke。Windows 启停脚本现在对服务进程身份进行更严格的核验。它并不构成不同个人设备安装、真实 ENCODE 数据或真实 PDB 映射的重新验收。

**alpha.1 历史验收边界（2026-12-11）**：[Windows CI #41（main）](https://github.com/modelpiggg/RiboReg/actions/runs/48552040854) 与 [Windows CI #42（v0.1.0-alpha.1 标签）](https://github.com/modelpiggg/RiboReg/actions/runs/48559716297) 对应发布提交 `13b9c42f014b964a864f9a257af1297d4e1e05db`，均在干净 Windows Server 2025 runner 通过依赖安装、Python 全量测试、前端测试/构建、WebGL 探测、七模块综合浏览器 smoke 和独立报告 smoke。七模块 smoke 使用合成数据和人工构造演示结构，不等同于真实 ENCODE 数据或真实 PDB 映射验收。CI 结果证明该 runner 上的安装与测试流程可用，但不替代不同 Windows 10/11 用户设备上的独立安装验证。

推荐先在激活的 Python 3.11 环境中运行 `scripts\setup.ps1`，它会检查版本、安装 Python/前端依赖并创建新的 `runtime-data\local\riboreg.sqlite3`。若目标数据库已存在，脚本默认拒绝迁移或覆盖。随后运行 `scripts\start.ps1`，浏览器打开 `http://127.0.0.1:5173`；在另一终端运行 `scripts\verify.ps1`，关闭时运行 `scripts\stop.ps1`。脚本仅按 PID、启动时间和命令行核对自己记录的服务，不会停止其他同名进程。手动启动方式仍见下文。

如默认端口被其他程序占用，可显式指定空闲端口；脚本不会自动终止占用端口的进程：

```powershell
$env:RIBOREG_PYTHON = (Get-Command python).Source # 必须指向 Python 3.11
$env:RIBOREG_API_PORT = '18000'
$env:RIBOREG_WEB_PORT = '15173'
$env:RIBOREG_DATABASE_PATH = (Join-Path $PWD 'runtime-data\local\riboreg-test.sqlite3')
.\scripts\setup.ps1 -DatabasePath $env:RIBOREG_DATABASE_PATH
.\scripts\start.ps1 -ApiPort 18000 -WebPort 15173 -DatabasePath $env:RIBOREG_DATABASE_PATH
.\scripts\verify.ps1
.\scripts\stop.ps1
```

`RIBOREG_API_PORT`、`RIBOREG_WEB_PORT` 和 `RIBOREG_DATABASE_PATH` 必须在 start、verify 之间保持一致。正常使用时不需要设置这些变量；确认 `verify.ps1` 完成后再运行 `stop.ps1`。

## 依赖准备

```powershell
conda env create -f environment.yml
conda activate riboreg
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pip check
corepack enable
corepack prepare pnpm@12.25.1 --activate
pnpm install --frozen-lockfile
```

若采用普通 venv，确保 Python 为 3.11 x64。当前 `pylock.toml` 绑定 Windows x64/Python 3.11，不能视作跨平台锁文件。

## 数据库

```powershell
New-Item -ItemType Directory -Force runtime-data | Out-Null
$env:RIBOREG_DATABASE_PATH = Join-Path $PWD 'runtime-data\riboreg.db'
python scripts\database.py upgrade
```

这会在本机创建/升级指定数据库。不要把 SQLite 数据库、WAL/SHM 或 Artifact 提交到 Git。

## 启动三个进程

API、Worker 和 Web 分别在三个 PowerShell 窗口运行。三个 Python 命令必须设置同一个 `RIBOREG_DATABASE_PATH`。

```powershell
# API
$env:RIBOREG_DATABASE_PATH = Join-Path $PWD 'runtime-data\riboreg.db'
python -m uvicorn riboreg_api.main:app --app-dir apps/api/src --host 127.0.0.1 --port 8000
```

```powershell
# Worker
$env:RIBOREG_DATABASE_PATH = Join-Path $PWD 'runtime-data\riboreg.db'
python -m riboreg_worker.main
```

```powershell
# Web
pnpm dev
```

访问 `http://127.0.0.1:5173`。开发阶段仅绑定本机回环地址。按 Ctrl+C 分别停止服务。

## ENCODE 与 PWM 数据

ENCODE 和 CISBP-RNA 原始文件不包含在源码包。执行 `python scripts/fetch_encode_eclip.py --help` 查看 ENCODE 本地导入选项；仅在取得官方文件并校验来源后导入。CISBP-RNA M00087_2.00 的授权尚未确认，不要传播原始矩阵。

## 常见问题

- 任务一直排队：确认 Worker 使用同一数据库并保持运行。
- API 无法连接：确认 8000 端口服务运行；Vite 代理默认目标是 127.0.0.1:8000。
- ViennaRNA 无法导入：确认 64 位 Python 3.11，并重新检查 pip 安装输出和 `python -m pip check`。
- Windows TestClient/pytest 卡住：若本机受限执行环境无法创建临时目录或 loopback socket，请保留错误记录并核对权限；发布提交的 GitHub Windows CI #41/#42 全量 Python 测试已通过。不要跳过 API 测试并宣称全量通过。
