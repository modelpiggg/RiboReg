# 锁定依赖许可证清单

> 按 `pylock.toml` 与 `pnpm-lock.yaml` 的精确版本生成。未在可信精确发行材料中确认的许可一律标记 `NEEDS_REVIEW`；本清单不构成法律意见。

- Python：38 个锁定项。本轮依据精确 PyPI 1.45.3 / 26.4 release metadata、精确 Colorama 0.4.6 LICENSE.txt 及 NumPy 2.4.6 上游 LICENSE，补齐此前 4 个待核许可证字段；NumPy wheel 的第三方文件许可不等同于其主许可证。
- npm：378 个锁定项（包含 pnpm lock 中的 package-manager 组件）。Windows pnpm frozen install 的精确版本 `package.json` 元数据核实了 259 个原先标记待核的组件。
- 仍有 111 个 NEEDS_REVIEW 行：主要是本次 Windows x64 安装未选取的其他操作系统/CPU 可选二进制包，未把未安装发行件推断为已核实。它们不在源码仓库中，也不属于当前 Windows 安装实际展开的包；若增加平台支持或打包二进制，应再核查相应精确发行件。
- 项目自有代码采用 Apache-2.0；该许可不覆盖第三方依赖或数据。
- 仍有 111 个 NEEDS_REVIEW 行，主要是 Windows x64 安装未展开的其他系统/CPU 可选包。它们没有复制进源码仓库；对当前“源码 + Windows 安装说明”的发布不是已知许可冲突，但在支持其他平台或捆绑二进制前需对精确发行件补齐审查。许可证字段与 NOTICE/文件级义务是两个不同检查项。

## 按首发分发方式分类

| 类别 | 当前内容 | 分发边界 |
|---|---|---|
| 仓库直接包含的第三方代码/资源 | 当前未发现复制进仓库的第三方源代码或字体；Mol*、React、Three.js、ViennaRNA 等均通过包管理器安装。内置 `rna-hairpin-demo.pdb` 是 RiboReg 人工构造的演示坐标，不是上游实验数据。 | 重新核对当前候选白名单中的 145 个文件；不要把 `node_modules`、`dist` 或数据文件加入仓库。 |
| 浏览器运行依赖 | pnpm 锁定的 `react`、`react-dom`、`molstar`、`three`。生产 Vite build 会将其代码打入前端构建产物；当前仓库不提交 `dist/`。 | 若未来发布构建包/容器，需为实际产物生成 SBOM 并保留相应许可/NOTICE。 |
| 用户本地安装的 Python 运行依赖 | `fastapi`、`uvicorn`、`sqlalchemy`、`alembic`、`pydantic-settings`、`ViennaRNA`、`biopython`、`gemmi`。 | 本项目不把这些 wheel/binary 放进源码仓库；安装器会从配置的软件包源获取。ViennaRNA 特殊条款仍需按部署/组合分发模式判断。 |
| 仅开发/测试依赖 | Python `pytest`、标准 `httpx`；npm `typescript`、`vite`、`vitest`、`@vitejs/plugin-react`、`playwright` 及其传递依赖。 | 不随源码以二进制形式分发；CI 会按锁文件安装。具体每个锁定项见下方两张全量版本表。 |
| 外部数据 | ENCODE eCLIP、CISBP-RNA PWM、用户 PDB/mmCIF。 | 均不随仓库分发；用户自行从官方来源获取或使用合法自有文件。项目 Apache-2.0 不改变数据授权。 |

上述为按当前 `package.json`、`pyproject.toml` 和锁文件的安装/打包方式分类，不代表所有传递依赖许可已经逐包审查。`NEEDS_REVIEW` 项仍须保留并关闭；此文件不能替代法律意见。

## Python / PyPI

| 包 | 版本 | 许可证 | 官方来源 | NOTICE / 再分发核对 |
|---|---:|---|---|---|
| `alembic` | `1.20.1` | `MIT` | [PyPI 1.20.1](https://pypi.org/project/alembic/1.20.1/) | 保留发行包版权/许可文本 |
| `annotated-doc` | `0.0.7` | `MIT` | [PyPI 0.0.7](https://pypi.org/project/annotated-doc/0.0.7/) | 保留发行包版权/许可文本 |
| `annotated-types` | `0.8.0` | `MIT` | [PyPI 0.8.0](https://pypi.org/project/annotated-types/0.8.0/) | 保留发行包版权/许可文本 |
| `anyio` | `4.16.0` | `MIT` | [PyPI 4.16.0](https://pypi.org/project/anyio/4.16.0/) | 保留发行包版权/许可文本 |
| `biopython` | `1.88` | `Biopython License Agreement` | [官方许可说明](https://biopython.org/docs/latest/Tutorial/chapter_introduction.html#how-is-biopython-licensed) | 官方说明部分文件另有 BSD-3-Clause 双许可；本项目通过包管理器安装，未复制其源码；若以后捆绑发行，必须审查 wheel 内逐文件许可和随包文本 |
| `certifi` | `2026.11.20` | `MPL-2.0` | [PyPI 2026.11.20](https://pypi.org/project/certifi/2026.11.20/) | 保留发行包 LICENSE；MPL 条款适用于其覆盖文件 |
| `click` | `8.5.1` | `BSD-3-Clause` | [PyPI 8.5.1](https://pypi.org/project/click/8.5.1/) | 保留发行包版权/许可文本 |
| `colorama` | `0.4.6` | `BSD-3-Clause` | [PyPI 0.4.6](https://pypi.org/project/colorama/0.4.6/) · [精确 LICENSE.txt](https://raw.githubusercontent.com/tartley/colorama/0.4.6/LICENSE.txt) | 精确 0.4.6 LICENSE.txt 为 BSD-3-Clause；本仓库不捆绑该发行包 |
| `fastapi` | `0.165.0` | `MIT` | [PyPI 0.165.0](https://pypi.org/project/fastapi/0.165.0/) | 保留发行包版权/许可文本 |
| `gemmi` | `0.7.5` | `MPL-2.0` | [Gemmi 0.7.5 官方文档](https://gemmi.readthedocs.io/en/stable/program.html) | 项目未复制 Gemmi 源码；若修改并再分发 MPL 覆盖文件，应按文件级义务提供源码和许可文本 |
| `h11` | `0.16.0` | `MIT` | [PyPI 0.16.0](https://pypi.org/project/h11/0.16.0/) | 保留发行包版权/许可文本 |
| `httpcore` | `1.0.9` | `BSD-3-Clause` | [PyPI 1.0.9](https://pypi.org/project/httpcore/1.0.9/) | 保留发行包版权/许可文本 |
| `httptools` | `0.9.0` | `MIT` | [PyPI 0.9.0](https://pypi.org/project/httptools/0.9.0/) | 保留发行包版权/许可文本 |
| `httpx` | `0.29.0` | `BSD-3-Clause` | [PyPI 0.29.0](https://pypi.org/project/httpx/0.29.0/) | 保留发行包版权/许可文本 |
| `idna` | `3.20` | `BSD-3-Clause` | [PyPI 3.20](https://pypi.org/project/idna/3.20/) | 保留发行包版权/许可文本 |
| `iniconfig` | `2.3.1` | `MIT` | [PyPI 2.3.1](https://pypi.org/project/iniconfig/2.3.1/) | 保留发行包版权/许可文本 |
| `mako` | `1.4.3` | `MIT` | [PyPI 1.4.3](https://pypi.org/project/mako/1.4.3/) | 保留发行包版权/许可文本 |
| `markupsafe` | `3.0.4` | `BSD-3-Clause` | [PyPI 3.0.4](https://pypi.org/project/markupsafe/3.0.4/) | 保留发行包版权/许可文本 |
| `numpy` | `2.4.6` | `BSD-3-Clause` | [PyPI 2.4.6](https://pypi.org/project/numpy/2.4.6/) · [精确 v2.4.6 LICENSE.txt](https://raw.githubusercontent.com/numpy/numpy/v2.4.6/LICENSE.txt) | 精确 2.4.6 主许可证为 BSD-3-Clause；wheel 含额外第三方许可证；本仓库不捆绑 NumPy |
| `opentelemetry-api` | `1.45.3` | `Apache-2.0` | [精确 PyPI JSON 元数据](https://pypi.org/pypi/opentelemetry-api/1.45.3/json) | 精确 PyPI 1.45.3 metadata 声明 Apache-2.0；本仓库不捆绑该发行包 |
| `packaging` | `26.4` | `Apache-2.0 OR BSD-2-Clause` | [精确 PyPI JSON 元数据](https://pypi.org/pypi/packaging/26.4/json) | 精确 PyPI 26.4 metadata 声明 Apache-2.0 OR BSD-2-Clause；本仓库不捆绑该发行包 |
| `pluggy` | `1.7.0` | `MIT` | [PyPI 1.7.0](https://pypi.org/project/pluggy/1.7.0/) | 保留发行包版权/许可文本 |
| `pydantic` | `2.14.4` | `MIT` | [PyPI 2.14.4](https://pypi.org/project/pydantic/2.14.4/) | 保留发行包版权/许可文本 |
| `pydantic-core` | `2.50.5` | `MIT` | [PyPI 2.50.5](https://pypi.org/project/pydantic-core/2.50.5/) | 保留发行包版权/许可文本 |
| `pydantic-settings` | `2.16.3` | `MIT` | [PyPI 2.16.3](https://pypi.org/project/pydantic-settings/2.16.3/) | 保留发行包版权/许可文本 |
| `pygments` | `2.21.0` | `BSD-2-Clause` | [PyPI 2.21.0](https://pypi.org/project/pygments/2.21.0/) | 保留发行包版权/许可文本 |
| `pytest` | `8.4.2` | `MIT` | [PyPI 8.4.2](https://pypi.org/project/pytest/8.4.2/) | 保留发行包版权/许可文本 |
| `python-dotenv` | `1.2.4` | `BSD-3-Clause` | [PyPI 1.2.4](https://pypi.org/project/python-dotenv/1.2.4/) | 保留发行包版权/许可文本 |
| `pyyaml` | `6.0.4` | `MIT` | [PyPI 6.0.4](https://pypi.org/project/pyyaml/6.0.4/) | 保留发行包版权/许可文本 |
| `setuptools` | `84.2.1` | `MIT` | [PyPI 84.2.1](https://pypi.org/project/setuptools/84.2.1/) | 保留发行包版权/许可文本 |
| `sqlalchemy` | `2.1.9` | `MIT` | [PyPI 2.1.9](https://pypi.org/project/sqlalchemy/2.1.9/) | 保留发行包版权/许可文本 |
| `starlette` | `1.10.0` | `BSD-3-Clause` | [PyPI 1.10.0](https://pypi.org/project/starlette/1.10.0/) | 保留发行包版权/许可文本 |
| `typing-extensions` | `4.16.0` | `PSF-2.0` | [PyPI 4.16.0](https://pypi.org/project/typing-extensions/4.16.0/) | 保留发行包版权/许可文本 |
| `typing-inspection` | `0.4.5` | `MIT` | [PyPI 0.4.5](https://pypi.org/project/typing-inspection/0.4.5/) | 保留发行包版权/许可文本 |
| `uvicorn` | `0.55.0` | `BSD-3-Clause` | [PyPI 0.55.0](https://pypi.org/project/uvicorn/0.55.0/) | 保留发行包版权/许可文本 |
| `viennarna` | `2.8.0` | `CUSTOM (ViennaRNA COPYING; no SPDX identifier)` | [PyPI 2.8.0](https://pypi.org/project/ViennaRNA/2.8.0/) · [精确 v2.8.0 COPYING](https://github.com/ViennaRNA/ViennaRNA/blob/v2.8.0/COPYING) · [官方许可说明](https://viennarna.readthedocs.io/latest/license.html) | 官方许可页及精确 v2.8.0 COPYING 允许研究、教育、商业使用和修改；收费再分发受限且要求署名，拟将其纳入商业产品时应联系作者。RiboReg 不捆绑 ViennaRNA 二进制；若以后打包分发/收费，需维护者进行专项许可评估 |
| `watchfiles` | `1.3.0` | `MIT` | [PyPI 1.3.0](https://pypi.org/project/watchfiles/1.3.0/) | 保留发行包版权/许可文本 |
| `websockets` | `17.4` | `BSD-3-Clause` | [PyPI 17.4](https://pypi.org/project/websockets/17.4/) | 保留发行包版权/许可文本 |

## npm / pnpm lock

| 包 | 版本 | 许可证 | 官方来源 | NOTICE / 再分发核对 |
|---|---:|---|---|---|
| `@dimforge/rapier3d-compat` | `0.12.0` | `Apache-2.0` | [发行元数据](https://registry.npmjs.org/@dimforge/rapier3d-compat/0.12.0) | 精确版本的已安装 package.json 声明 `Apache-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@esbuild/aix-ppc64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/aix-ppc64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/android-arm` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/android-arm/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/android-arm64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/android-arm64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/android-x64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/android-x64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/darwin-arm64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/darwin-arm64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/darwin-x64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/darwin-x64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/freebsd-arm64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/freebsd-arm64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/freebsd-x64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/freebsd-x64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/linux-arm` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/linux-arm/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/linux-arm64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/linux-arm64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/linux-ia32` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/linux-ia32/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/linux-loong64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/linux-loong64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/linux-mips64el` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/linux-mips64el/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/linux-ppc64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/linux-ppc64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/linux-riscv64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/linux-riscv64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/linux-s390x` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/linux-s390x/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/linux-x64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/linux-x64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/netbsd-arm64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/netbsd-arm64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/netbsd-x64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/netbsd-x64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/openbsd-arm64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/openbsd-arm64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/openbsd-x64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/openbsd-x64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/openharmony-arm64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/openharmony-arm64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/sunos-x64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/sunos-x64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/win32-arm64` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/win32-arm64/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/win32-ia32` | `0.28.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@esbuild/win32-ia32/0.28.2) | 核对包内 NOTICE/third-party notices |
| `@esbuild/win32-x64` | `0.28.2` | `MIT` | [发行元数据](https://registry.npmjs.org/@esbuild/win32-x64/0.28.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@jridgewell/sourcemap-codec` | `1.6.0` | `MIT` | [发行元数据](https://registry.npmjs.org/@jridgewell/sourcemap-codec/1.6.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@oxc-project/types` | `0.160.0` | `MIT` | [发行元数据](https://registry.npmjs.org/@oxc-project/types/0.160.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@pnpm/exe.android-arm64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.android-arm64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.android-x64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.android-x64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.darwin-arm64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.darwin-arm64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.darwin-x64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.darwin-x64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.freebsd-x64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.freebsd-x64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.linux-arm64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.linux-arm64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.linux-arm64-musl` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.linux-arm64-musl/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.linux-loong64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.linux-loong64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.linux-ppc64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.linux-ppc64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.linux-riscv64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.linux-riscv64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.linux-s390x` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.linux-s390x/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.linux-x64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.linux-x64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.linux-x64-musl` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.linux-x64-musl/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.netbsd-x64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.netbsd-x64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.win32-arm64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.win32-arm64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@pnpm/exe.win32-x64` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@pnpm/exe.win32-x64/12.25.1) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-android-arm-eabi` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-android-arm-eabi/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-android-arm64` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-android-arm64/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-darwin-arm64` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-darwin-arm64/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-darwin-x64` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-darwin-x64/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-freebsd-x64` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-freebsd-x64/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-linux-arm-gnueabihf` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-linux-arm-gnueabihf/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-linux-arm64-gnu` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-linux-arm64-gnu/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-linux-arm64-musl` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-linux-arm64-musl/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-linux-ppc64-gnu` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-linux-ppc64-gnu/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-linux-s390x-gnu` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-linux-s390x-gnu/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-linux-x64-gnu` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-linux-x64-gnu/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-linux-x64-musl` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-linux-x64-musl/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-openharmony-arm64` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-openharmony-arm64/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-wasm32-wasi` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-wasm32-wasi/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-win32-arm64-msvc` | `1.3.4` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-win32-arm64-msvc/1.3.4) | 核对包内 NOTICE/third-party notices |
| `@rolldown/binding-win32-x64-msvc` | `1.3.4` | `MIT` | [发行元数据](https://registry.npmjs.org/@rolldown/binding-win32-x64-msvc/1.3.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@rolldown/pluginutils` | `1.1.1` | `MIT` | [发行元数据](https://registry.npmjs.org/@rolldown/pluginutils/1.1.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@rollup/rollup-android-arm-eabi` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-android-arm-eabi/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-android-arm64` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-android-arm64/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-android-x64` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-android-x64/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-darwin-arm64` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-darwin-arm64/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-darwin-x64` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-darwin-x64/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-freebsd-arm64` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-freebsd-arm64/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-freebsd-x64` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-freebsd-x64/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-arm-gnueabihf` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-arm-gnueabihf/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-arm-musleabihf` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-arm-musleabihf/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-arm64-gnu` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-arm64-gnu/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-arm64-musl` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-arm64-musl/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-loong64-gnu` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-loong64-gnu/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-loong64-musl` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-loong64-musl/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-ppc64-gnu` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-ppc64-gnu/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-ppc64-musl` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-ppc64-musl/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-riscv64-gnu` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-riscv64-gnu/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-riscv64-musl` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-riscv64-musl/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-s390x-gnu` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-s390x-gnu/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-x64-gnu` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-x64-gnu/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-linux-x64-musl` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-linux-x64-musl/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-openbsd-x64` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-openbsd-x64/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-openharmony-arm64` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-openharmony-arm64/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-win32-arm64-msvc` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-win32-arm64-msvc/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-win32-ia32-msvc` | `4.69.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-win32-ia32-msvc/4.69.1) | 核对包内 NOTICE/third-party notices |
| `@rollup/rollup-win32-x64-gnu` | `4.69.1` | `MIT` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-win32-x64-gnu/4.69.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@rollup/rollup-win32-x64-msvc` | `4.69.1` | `MIT` | [发行元数据](https://registry.npmjs.org/@rollup/rollup-win32-x64-msvc/4.69.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@scarf/scarf` | `1.4.0` | `Apache-2.0` | [发行元数据](https://registry.npmjs.org/@scarf/scarf/1.4.0) | 精确版本的已安装 package.json 声明 `Apache-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@standard-schema/spec` | `1.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/@standard-schema/spec/1.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@tweenjs/tween.js` | `23.1.3` | `MIT` | [发行元数据](https://registry.npmjs.org/@tweenjs/tween.js/23.1.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/argparse` | `2.0.17` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/argparse/2.0.17) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/benchmark` | `2.1.5` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/benchmark/2.1.5) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/body-parser` | `2.2.0` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/body-parser/2.2.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/chai` | `5.2.3` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/chai/5.2.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/compression` | `1.8.1` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/compression/1.8.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/connect` | `3.4.38` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/connect/3.4.38) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/debug` | `4.1.13` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/debug/4.1.13) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/deep-eql` | `4.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/deep-eql/4.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/estree` | `1.0.11` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/estree/1.0.11) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/estree-jsx` | `1.0.5` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/estree-jsx/1.0.5) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/express` | `5.0.6` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/express/5.0.6) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/express-serve-static-core` | `5.1.3` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/express-serve-static-core/5.1.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/hast` | `3.0.5` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/hast/3.0.5) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/http-errors` | `2.0.5` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/http-errors/2.0.5) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/mdast` | `4.0.4` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/mdast/4.0.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/ms` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/ms/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/node` | `22.20.7` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/node/22.20.7) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/qs` | `6.15.1` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/qs/6.15.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/range-parser` | `1.2.7` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/range-parser/1.2.7) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/react` | `19.2.15` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/react/19.2.15) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/react-dom` | `19.2.3` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/react-dom/19.2.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/send` | `1.2.1` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/send/1.2.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/serve-static` | `2.2.0` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/serve-static/2.2.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/stats.js` | `0.17.4` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/stats.js/0.17.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/swagger-ui-dist` | `3.30.6` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/swagger-ui-dist/3.30.6) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/three` | `0.187.0` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/three/0.187.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/unist` | `2.0.11` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/unist/2.0.11) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/unist` | `3.0.3` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/unist/3.0.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@types/webxr` | `0.5.24` | `MIT` | [发行元数据](https://registry.npmjs.org/@types/webxr/0.5.24) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@typescript/typescript-aix-ppc64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-aix-ppc64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-darwin-arm64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-darwin-arm64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-darwin-x64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-darwin-x64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-freebsd-arm64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-freebsd-arm64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-freebsd-x64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-freebsd-x64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-linux-arm` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-linux-arm/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-linux-arm64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-linux-arm64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-linux-loong64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-linux-loong64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-linux-mips64el` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-linux-mips64el/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-linux-ppc64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-linux-ppc64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-linux-riscv64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-linux-riscv64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-linux-s390x` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-linux-s390x/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-linux-x64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-linux-x64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-netbsd-arm64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-netbsd-arm64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-netbsd-x64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-netbsd-x64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-openbsd-arm64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-openbsd-arm64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-openbsd-x64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-openbsd-x64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-sunos-x64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-sunos-x64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-win32-arm64` | `7.0.2` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-win32-arm64/7.0.2) | 核对包内 NOTICE/third-party notices |
| `@typescript/typescript-win32-x64` | `7.0.2` | `Apache-2.0` | [发行元数据](https://registry.npmjs.org/@typescript/typescript-win32-x64/7.0.2) | 精确版本的已安装 package.json 声明 `Apache-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@ungap/structured-clone` | `1.4.0` | `ISC` | [发行元数据](https://registry.npmjs.org/@ungap/structured-clone/1.4.0) | 精确版本的已安装 package.json 声明 `ISC`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@vitejs/plugin-react` | `6.3.0` | `MIT` | [发行元数据](https://registry.npmjs.org/@vitejs/plugin-react/6.3.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@vitest/expect` | `4.0.18` | `MIT` | [发行元数据](https://registry.npmjs.org/@vitest/expect/4.0.18) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@vitest/mocker` | `4.0.18` | `MIT` | [发行元数据](https://registry.npmjs.org/@vitest/mocker/4.0.18) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@vitest/pretty-format` | `4.0.18` | `MIT` | [发行元数据](https://registry.npmjs.org/@vitest/pretty-format/4.0.18) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@vitest/runner` | `4.0.18` | `MIT` | [发行元数据](https://registry.npmjs.org/@vitest/runner/4.0.18) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@vitest/snapshot` | `4.0.18` | `MIT` | [发行元数据](https://registry.npmjs.org/@vitest/snapshot/4.0.18) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@vitest/spy` | `4.0.18` | `MIT` | [发行元数据](https://registry.npmjs.org/@vitest/spy/4.0.18) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `@vitest/utils` | `4.0.18` | `MIT` | [发行元数据](https://registry.npmjs.org/@vitest/utils/4.0.18) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `accepts` | `2.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/accepts/2.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `argparse` | `2.0.1` | `Python-2.0` | [发行元数据](https://registry.npmjs.org/argparse/2.0.1) | 精确版本的已安装 package.json 声明 `Python-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `assertion-error` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/assertion-error/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `bail` | `2.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/bail/2.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `body-parser` | `2.4.0` | `MIT` | [发行元数据](https://registry.npmjs.org/body-parser/2.4.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `bytes` | `3.1.2` | `MIT` | [发行元数据](https://registry.npmjs.org/bytes/3.1.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `call-bind-apply-helpers` | `1.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/call-bind-apply-helpers/1.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `call-bound` | `1.0.4` | `MIT` | [发行元数据](https://registry.npmjs.org/call-bound/1.0.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `ccount` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/ccount/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `chai` | `6.3.0` | `MIT` | [发行元数据](https://registry.npmjs.org/chai/6.3.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `character-entities` | `2.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/character-entities/2.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `character-entities-html4` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/character-entities-html4/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `character-entities-legacy` | `3.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/character-entities-legacy/3.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `character-reference-invalid` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/character-reference-invalid/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `comma-separated-tokens` | `2.0.3` | `MIT` | [发行元数据](https://registry.npmjs.org/comma-separated-tokens/2.0.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `compressible` | `2.0.18` | `MIT` | [发行元数据](https://registry.npmjs.org/compressible/2.0.18) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `compression` | `1.8.2` | `MIT` | [发行元数据](https://registry.npmjs.org/compression/1.8.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `content-disposition` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/content-disposition/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `content-type` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/content-type/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `cookie` | `0.7.2` | `MIT` | [发行元数据](https://registry.npmjs.org/cookie/0.7.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `cookie-signature` | `1.2.2` | `MIT` | [发行元数据](https://registry.npmjs.org/cookie-signature/1.2.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `cors` | `2.8.6` | `MIT` | [发行元数据](https://registry.npmjs.org/cors/2.8.6) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `csstype` | `3.2.4` | `MIT` | [发行元数据](https://registry.npmjs.org/csstype/3.2.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `debug` | `2.6.9` | `MIT` | [发行元数据](https://registry.npmjs.org/debug/2.6.9) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `debug` | `4.4.3` | `MIT` | [发行元数据](https://registry.npmjs.org/debug/4.4.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `decode-named-character-reference` | `1.3.0` | `MIT` | [发行元数据](https://registry.npmjs.org/decode-named-character-reference/1.3.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `depd` | `2.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/depd/2.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `dequal` | `2.0.3` | `MIT` | [发行元数据](https://registry.npmjs.org/dequal/2.0.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `destroy` | `1.2.0` | `MIT` | [发行元数据](https://registry.npmjs.org/destroy/1.2.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `detect-libc` | `2.1.2` | `Apache-2.0` | [发行元数据](https://registry.npmjs.org/detect-libc/2.1.2) | 精确版本的已安装 package.json 声明 `Apache-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `devlop` | `1.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/devlop/1.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `dunder-proto` | `1.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/dunder-proto/1.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `ee-first` | `1.1.1` | `MIT` | [发行元数据](https://registry.npmjs.org/ee-first/1.1.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `encodeurl` | `2.0.3` | `MIT` | [发行元数据](https://registry.npmjs.org/encodeurl/2.0.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `es-define-property` | `1.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/es-define-property/1.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `es-errors` | `1.3.0` | `MIT` | [发行元数据](https://registry.npmjs.org/es-errors/1.3.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `es-module-lexer` | `1.7.0` | `MIT` | [发行元数据](https://registry.npmjs.org/es-module-lexer/1.7.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `es-object-atoms` | `1.1.2` | `MIT` | [发行元数据](https://registry.npmjs.org/es-object-atoms/1.1.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `esbuild` | `0.28.2` | `MIT` | [发行元数据](https://registry.npmjs.org/esbuild/0.28.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `escape-html` | `1.0.3` | `MIT` | [发行元数据](https://registry.npmjs.org/escape-html/1.0.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `escape-string-regexp` | `5.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/escape-string-regexp/5.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `estree-util-is-identifier-name` | `3.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/estree-util-is-identifier-name/3.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `estree-walker` | `3.0.3` | `MIT` | [发行元数据](https://registry.npmjs.org/estree-walker/3.0.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `etag` | `1.8.1` | `MIT` | [发行元数据](https://registry.npmjs.org/etag/1.8.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `expect-type` | `1.4.0` | `Apache-2.0` | [发行元数据](https://registry.npmjs.org/expect-type/1.4.0) | 精确版本的已安装 package.json 声明 `Apache-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `express` | `5.3.0` | `MIT` | [发行元数据](https://registry.npmjs.org/express/5.3.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `extend` | `3.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/extend/3.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `fdir` | `6.5.0` | `MIT` | [发行元数据](https://registry.npmjs.org/fdir/6.5.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `fflate` | `0.8.3` | `MIT` | [发行元数据](https://registry.npmjs.org/fflate/0.8.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `finalhandler` | `2.1.1` | `MIT` | [发行元数据](https://registry.npmjs.org/finalhandler/2.1.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `forwarded` | `0.2.0` | `MIT` | [发行元数据](https://registry.npmjs.org/forwarded/0.2.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `fp-ts` | `2.16.11` | `MIT` | [发行元数据](https://registry.npmjs.org/fp-ts/2.16.11) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `fresh` | `2.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/fresh/2.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `fsevents` | `2.3.3` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/fsevents/2.3.3) | 核对包内 NOTICE/third-party notices |
| `function-bind` | `1.1.2` | `MIT` | [发行元数据](https://registry.npmjs.org/function-bind/1.1.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `get-intrinsic` | `1.3.0` | `MIT` | [发行元数据](https://registry.npmjs.org/get-intrinsic/1.3.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `get-proto` | `1.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/get-proto/1.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `gopd` | `1.2.0` | `MIT` | [发行元数据](https://registry.npmjs.org/gopd/1.2.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `h264-mp4-encoder` | `1.0.12` | `MIT` | [发行元数据](https://registry.npmjs.org/h264-mp4-encoder/1.0.12) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `has-symbols` | `1.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/has-symbols/1.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `hasown` | `2.0.4` | `MIT` | [发行元数据](https://registry.npmjs.org/hasown/2.0.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `hast-util-to-jsx-runtime` | `2.3.7` | `MIT` | [发行元数据](https://registry.npmjs.org/hast-util-to-jsx-runtime/2.3.7) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `hast-util-whitespace` | `3.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/hast-util-whitespace/3.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `html-url-attributes` | `3.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/html-url-attributes/3.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `http-errors` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/http-errors/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `iconv-lite` | `0.7.3` | `MIT` | [发行元数据](https://registry.npmjs.org/iconv-lite/0.7.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `immutable` | `5.2.1` | `MIT` | [发行元数据](https://registry.npmjs.org/immutable/5.2.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `inherits` | `2.0.4` | `ISC` | [发行元数据](https://registry.npmjs.org/inherits/2.0.4) | 精确版本的已安装 package.json 声明 `ISC`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `inline-style-parser` | `0.2.9` | `MIT` | [发行元数据](https://registry.npmjs.org/inline-style-parser/0.2.9) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `io-ts` | `2.2.22` | `MIT` | [发行元数据](https://registry.npmjs.org/io-ts/2.2.22) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `ipaddr.js` | `1.9.1` | `MIT` | [发行元数据](https://registry.npmjs.org/ipaddr.js/1.9.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `is-alphabetical` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/is-alphabetical/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `is-alphanumerical` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/is-alphanumerical/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `is-decimal` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/is-decimal/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `is-hexadecimal` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/is-hexadecimal/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `is-plain-obj` | `4.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/is-plain-obj/4.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `is-promise` | `4.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/is-promise/4.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `lightningcss` | `1.33.0` | `MPL-2.0` | [发行元数据](https://registry.npmjs.org/lightningcss/1.33.0) | 精确版本的已安装 package.json 声明 `MPL-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `lightningcss-android-arm64` | `1.33.0` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/lightningcss-android-arm64/1.33.0) | 核对包内 NOTICE/third-party notices |
| `lightningcss-darwin-arm64` | `1.33.0` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/lightningcss-darwin-arm64/1.33.0) | 核对包内 NOTICE/third-party notices |
| `lightningcss-darwin-x64` | `1.33.0` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/lightningcss-darwin-x64/1.33.0) | 核对包内 NOTICE/third-party notices |
| `lightningcss-freebsd-x64` | `1.33.0` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/lightningcss-freebsd-x64/1.33.0) | 核对包内 NOTICE/third-party notices |
| `lightningcss-linux-arm-gnueabihf` | `1.33.0` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/lightningcss-linux-arm-gnueabihf/1.33.0) | 核对包内 NOTICE/third-party notices |
| `lightningcss-linux-arm64-gnu` | `1.33.0` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/lightningcss-linux-arm64-gnu/1.33.0) | 核对包内 NOTICE/third-party notices |
| `lightningcss-linux-arm64-musl` | `1.33.0` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/lightningcss-linux-arm64-musl/1.33.0) | 核对包内 NOTICE/third-party notices |
| `lightningcss-linux-x64-gnu` | `1.33.0` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/lightningcss-linux-x64-gnu/1.33.0) | 核对包内 NOTICE/third-party notices |
| `lightningcss-linux-x64-musl` | `1.33.0` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/lightningcss-linux-x64-musl/1.33.0) | 核对包内 NOTICE/third-party notices |
| `lightningcss-win32-arm64-msvc` | `1.33.0` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/lightningcss-win32-arm64-msvc/1.33.0) | 核对包内 NOTICE/third-party notices |
| `lightningcss-win32-x64-msvc` | `1.33.0` | `MPL-2.0` | [发行元数据](https://registry.npmjs.org/lightningcss-win32-x64-msvc/1.33.0) | 精确版本的已安装 package.json 声明 `MPL-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `longest-streak` | `3.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/longest-streak/3.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `magic-string` | `0.30.21` | `MIT` | [发行元数据](https://registry.npmjs.org/magic-string/0.30.21) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `markdown-table` | `3.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/markdown-table/3.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `math-intrinsics` | `1.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/math-intrinsics/1.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-find-and-replace` | `3.0.5` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-find-and-replace/3.0.5) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-from-markdown` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-from-markdown/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-gfm` | `3.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-gfm/3.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-gfm-autolink-literal` | `2.1.2` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-gfm-autolink-literal/2.1.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-gfm-footnote` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-gfm-footnote/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-gfm-strikethrough` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-gfm-strikethrough/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-gfm-table` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-gfm-table/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-gfm-task-list-item` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-gfm-task-list-item/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-mdx-expression` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-mdx-expression/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-mdx-jsx` | `3.2.2` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-mdx-jsx/3.2.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-mdxjs-esm` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-mdxjs-esm/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-phrasing` | `4.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-phrasing/4.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-to-hast` | `13.2.2` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-to-hast/13.2.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-to-markdown` | `2.2.5` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-to-markdown/2.2.5) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mdast-util-to-string` | `4.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/mdast-util-to-string/4.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `media-typer` | `1.1.1` | `MIT` | [发行元数据](https://registry.npmjs.org/media-typer/1.1.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `merge-descriptors` | `2.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/merge-descriptors/2.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `meshoptimizer` | `1.1.1` | `MIT` | [发行元数据](https://registry.npmjs.org/meshoptimizer/1.1.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark` | `4.0.3` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark/4.0.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-core-commonmark` | `2.0.4` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-core-commonmark/2.0.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-extension-gfm` | `3.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-extension-gfm/3.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-extension-gfm-autolink-literal` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-extension-gfm-autolink-literal/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-extension-gfm-footnote` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-extension-gfm-footnote/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-extension-gfm-strikethrough` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-extension-gfm-strikethrough/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-extension-gfm-table` | `2.1.2` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-extension-gfm-table/2.1.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-extension-gfm-tagfilter` | `2.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-extension-gfm-tagfilter/2.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-extension-gfm-task-list-item` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-extension-gfm-task-list-item/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-factory-destination` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-factory-destination/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-factory-label` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-factory-label/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-factory-space` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-factory-space/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-factory-title` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-factory-title/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-factory-whitespace` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-factory-whitespace/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-character` | `2.1.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-character/2.1.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-chunked` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-chunked/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-classify-character` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-classify-character/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-combine-extensions` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-combine-extensions/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-decode-numeric-character-reference` | `2.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-decode-numeric-character-reference/2.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-decode-string` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-decode-string/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-edit-map` | `1.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-edit-map/1.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-encode` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-encode/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-html-tag-name` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-html-tag-name/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-normalize-identifier` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-normalize-identifier/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-resolve-all` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-resolve-all/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-sanitize-uri` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-sanitize-uri/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-subtokenize` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-subtokenize/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-symbol` | `2.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-symbol/2.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `micromark-util-types` | `2.0.3` | `MIT` | [发行元数据](https://registry.npmjs.org/micromark-util-types/2.0.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mime-db` | `1.54.0` | `MIT` | [发行元数据](https://registry.npmjs.org/mime-db/1.54.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mime-types` | `3.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/mime-types/3.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `molstar` | `5.13.1` | `MIT` | [发行元数据](https://raw.githubusercontent.com/molstar/molstar/v5.13.1/package.json) | 核对包内 NOTICE/third-party notices |
| `ms` | `2.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/ms/2.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `ms` | `2.1.3` | `MIT` | [发行元数据](https://registry.npmjs.org/ms/2.1.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `mutative` | `1.3.0` | `MIT` | [发行元数据](https://registry.npmjs.org/mutative/1.3.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `nanoid` | `3.3.20` | `MIT` | [发行元数据](https://registry.npmjs.org/nanoid/3.3.20) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `napi-windows-process-start-time` | `0.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/napi-windows-process-start-time/0.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `negotiator` | `0.6.4` | `MIT` | [发行元数据](https://registry.npmjs.org/negotiator/0.6.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `negotiator` | `1.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/negotiator/1.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `object-assign` | `4.1.1` | `MIT` | [发行元数据](https://registry.npmjs.org/object-assign/4.1.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `object-inspect` | `1.14.0` | `MIT` | [发行元数据](https://registry.npmjs.org/object-inspect/1.14.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `obug` | `2.2.1` | `MIT` | [发行元数据](https://registry.npmjs.org/obug/2.2.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `on-finished` | `2.4.2` | `MIT` | [发行元数据](https://registry.npmjs.org/on-finished/2.4.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `on-headers` | `1.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/on-headers/1.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `once` | `1.4.0` | `ISC` | [发行元数据](https://registry.npmjs.org/once/1.4.0) | 精确版本的已安装 package.json 声明 `ISC`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `parse-entities` | `4.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/parse-entities/4.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `parseurl` | `1.3.3` | `MIT` | [发行元数据](https://registry.npmjs.org/parseurl/1.3.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `path-to-regexp` | `8.4.2` | `MIT` | [发行元数据](https://registry.npmjs.org/path-to-regexp/8.4.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `pathe` | `2.0.3` | `MIT` | [发行元数据](https://registry.npmjs.org/pathe/2.0.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `picocolors` | `1.1.1` | `ISC` | [发行元数据](https://registry.npmjs.org/picocolors/1.1.1) | 精确版本的已安装 package.json 声明 `ISC`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `picomatch` | `4.0.7` | `MIT` | [发行元数据](https://registry.npmjs.org/picomatch/4.0.7) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `playwright` | `1.65.1` | `Apache-2.0` | [发行元数据](https://raw.githubusercontent.com/microsoft/playwright/v1.65.1/packages/playwright/package.json) | 核对包内 NOTICE/third-party notices |
| `playwright-core` | `1.65.1` | `Apache-2.0` | [发行元数据](https://registry.npmjs.org/playwright-core/1.65.1) | 精确版本的已安装 package.json 声明 `Apache-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `pnpm` | `12.25.1` | `NEEDS_REVIEW` | [发行元数据](https://registry.npmjs.org/pnpm/12.25.1) | 核对包内 NOTICE/third-party notices |
| `postcss` | `8.5.34` | `MIT` | [发行元数据](https://registry.npmjs.org/postcss/8.5.34) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `property-information` | `7.2.0` | `MIT` | [发行元数据](https://registry.npmjs.org/property-information/7.2.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `proxy-addr` | `2.0.8` | `MIT` | [发行元数据](https://registry.npmjs.org/proxy-addr/2.0.8) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `qs` | `6.17.1` | `BSD-3-Clause` | [发行元数据](https://registry.npmjs.org/qs/6.17.1) | 精确版本的已安装 package.json 声明 `BSD-3-Clause`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `range-parser` | `1.3.0` | `MIT` | [发行元数据](https://registry.npmjs.org/range-parser/1.3.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `raw-body` | `3.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/raw-body/3.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `react` | `19.3.1` | `MIT` | [发行元数据](https://registry.npmjs.org/react/19.3.1) | 核对包内 NOTICE/third-party notices |
| `react-dom` | `19.3.1` | `MIT` | [发行元数据](https://raw.githubusercontent.com/facebook/react/v19.3.1/packages/react-dom/package.json) | 核对包内 NOTICE/third-party notices |
| `react-markdown` | `10.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/react-markdown/10.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `remark-gfm` | `4.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/remark-gfm/4.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `remark-parse` | `11.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/remark-parse/11.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `remark-rehype` | `11.1.2` | `MIT` | [发行元数据](https://registry.npmjs.org/remark-rehype/11.1.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `remark-stringify` | `11.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/remark-stringify/11.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `rolldown` | `1.3.4` | `MIT` | [发行元数据](https://registry.npmjs.org/rolldown/1.3.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `rollup` | `4.69.1` | `MIT` | [发行元数据](https://registry.npmjs.org/rollup/4.69.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `router` | `2.3.0` | `MIT` | [发行元数据](https://registry.npmjs.org/router/2.3.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `rxjs` | `7.8.2` | `Apache-2.0` | [发行元数据](https://registry.npmjs.org/rxjs/7.8.2) | 精确版本的已安装 package.json 声明 `Apache-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `safe-buffer` | `5.2.1` | `MIT` | [发行元数据](https://registry.npmjs.org/safe-buffer/5.2.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `safer-buffer` | `2.1.2` | `MIT` | [发行元数据](https://registry.npmjs.org/safer-buffer/2.1.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `scheduler` | `0.28.0` | `MIT` | [发行元数据](https://registry.npmjs.org/scheduler/0.28.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `send` | `1.2.1` | `MIT` | [发行元数据](https://registry.npmjs.org/send/1.2.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `serve-static` | `2.2.1` | `MIT` | [发行元数据](https://registry.npmjs.org/serve-static/2.2.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `setprototypeof` | `1.2.0` | `ISC` | [发行元数据](https://registry.npmjs.org/setprototypeof/1.2.0) | 精确版本的已安装 package.json 声明 `ISC`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `side-channel` | `1.1.1` | `MIT` | [发行元数据](https://registry.npmjs.org/side-channel/1.1.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `side-channel-list` | `1.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/side-channel-list/1.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `side-channel-map` | `1.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/side-channel-map/1.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `side-channel-weakmap` | `1.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/side-channel-weakmap/1.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `siginfo` | `2.0.0` | `ISC` | [发行元数据](https://registry.npmjs.org/siginfo/2.0.0) | 精确版本的已安装 package.json 声明 `ISC`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `source-map-js` | `1.3.0` | `BSD-3-Clause` | [发行元数据](https://registry.npmjs.org/source-map-js/1.3.0) | 精确版本的已安装 package.json 声明 `BSD-3-Clause`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `space-separated-tokens` | `2.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/space-separated-tokens/2.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `stackback` | `0.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/stackback/0.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `statuses` | `2.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/statuses/2.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `std-env` | `3.10.0` | `MIT` | [发行元数据](https://registry.npmjs.org/std-env/3.10.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `stringify-entities` | `4.0.5` | `MIT` | [发行元数据](https://registry.npmjs.org/stringify-entities/4.0.5) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `style-to-object` | `2.0.2` | `MIT` | [发行元数据](https://registry.npmjs.org/style-to-object/2.0.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `swagger-ui-dist` | `5.36.0` | `Apache-2.0` | [发行元数据](https://registry.npmjs.org/swagger-ui-dist/5.36.0) | 精确版本的已安装 package.json 声明 `Apache-2.0`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `three` | `0.187.0` | `MIT` | [发行元数据](https://raw.githubusercontent.com/mrdoob/three.js/r187/package.json) | 核对包内 NOTICE/third-party notices |
| `tinybench` | `2.9.0` | `MIT` | [发行元数据](https://registry.npmjs.org/tinybench/2.9.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `tinyexec` | `1.4.0` | `MIT` | [发行元数据](https://registry.npmjs.org/tinyexec/1.4.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `tinyglobby` | `0.2.17` | `MIT` | [发行元数据](https://registry.npmjs.org/tinyglobby/0.2.17) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `tinyrainbow` | `3.2.0` | `MIT` | [发行元数据](https://registry.npmjs.org/tinyrainbow/3.2.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `toidentifier` | `1.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/toidentifier/1.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `trim-lines` | `3.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/trim-lines/3.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `trough` | `2.2.0` | `MIT` | [发行元数据](https://registry.npmjs.org/trough/2.2.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `tslib` | `2.9.1` | `0BSD` | [发行元数据](https://registry.npmjs.org/tslib/2.9.1) | 精确版本的已安装 package.json 声明 `0BSD`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `type-is` | `2.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/type-is/2.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `typescript` | `7.0.2` | `Apache-2.0` | [发行元数据](https://www.npmjs.com/package/typescript/v/7.0.2) | 核对包内 NOTICE/third-party notices |
| `undici-types` | `6.21.0` | `MIT` | [发行元数据](https://registry.npmjs.org/undici-types/6.21.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `unified` | `11.0.5` | `MIT` | [发行元数据](https://registry.npmjs.org/unified/11.0.5) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `unist-util-is` | `6.0.1` | `MIT` | [发行元数据](https://registry.npmjs.org/unist-util-is/6.0.1) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `unist-util-position` | `5.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/unist-util-position/5.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `unist-util-stringify-position` | `4.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/unist-util-stringify-position/4.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `unist-util-visit` | `5.2.0` | `MIT` | [发行元数据](https://registry.npmjs.org/unist-util-visit/5.2.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `unist-util-visit-parents` | `6.1.0` | `MIT` | [发行元数据](https://registry.npmjs.org/unist-util-visit-parents/6.1.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `unpipe` | `1.0.0` | `MIT` | [发行元数据](https://registry.npmjs.org/unpipe/1.0.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `vary` | `1.1.2` | `MIT` | [发行元数据](https://registry.npmjs.org/vary/1.1.2) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `vfile` | `6.0.3` | `MIT` | [发行元数据](https://registry.npmjs.org/vfile/6.0.3) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `vfile-message` | `4.0.4` | `MIT` | [发行元数据](https://registry.npmjs.org/vfile-message/4.0.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `vite` | `7.3.8` | `MIT` | [发行元数据](https://registry.npmjs.org/vite/7.3.8) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `vite` | `8.4.0` | `MIT` | [发行元数据](https://raw.githubusercontent.com/vitejs/vite/v8.4.0/packages/vite/package.json) | 核对包内 NOTICE/third-party notices |
| `vitest` | `4.0.18` | `MIT` | [发行元数据](https://raw.githubusercontent.com/vitest-dev/vitest/v4.0.18/packages/vitest/package.json) | 核对包内 NOTICE/third-party notices |
| `why-is-node-running` | `2.3.0` | `MIT` | [发行元数据](https://registry.npmjs.org/why-is-node-running/2.3.0) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `wrappy` | `1.0.2` | `ISC` | [发行元数据](https://registry.npmjs.org/wrappy/1.0.2) | 精确版本的已安装 package.json 声明 `ISC`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |
| `zwitch` | `2.0.4` | `MIT` | [发行元数据](https://registry.npmjs.org/zwitch/2.0.4) | 精确版本的已安装 package.json 声明 `MIT`；本仓库不捆绑此包；若分发其代码/二进制，仍须检查其许可证文本及 NOTICE。 |

## 未决事项

- `NEEDS_REVIEW` 不能理解为宽松许可或默认可再分发。
- ViennaRNA 2.8.0 的 PyPI 页面指向版权文件；精确 v2.8.0 标签 COPYING 已核验。PyPI sdist 本身未下载到本机；如要打包或收费分发 ViennaRNA，仍需核对该分发形态并向作者咨询。
- Biopython 1.88 官方说明为 Biopython License Agreement，且部分文件另有 BSD-3-Clause 双许可。RiboReg 未复制其源码；如将来捆绑 wheel，需按文件审阅。
- 本机 Python 环境有 5 个锁定依赖缺少相同版本元数据或版本不一致；未知项保持 NEEDS_REVIEW。
- pnpm 全部锁定包中仍有 370 项未查到精确包的许可证/NOTICE 文件。
- `SBOM.cdx.json` 列出精确组件身份；许可证未知的组件未填造许可证表达式，因此 SBOM 是初步清单而非通过审计的发布 SBOM。
