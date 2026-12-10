# Third-party notices — v0.1.0-alpha.1（待完整审计）

RiboReg 使用多个独立授权的 Python 与 npm 组件。发布副本不捆绑依赖二进制；安装说明要求用户从各自包仓库安装。RiboReg 自有代码依 Apache-2.0 发布；这不改变第三方组件或数据的授权条款。

## 已核对的重点依赖

| 组件 | 锁定版本 | 许可证 | 说明 |
|---|---:|---|---|
| Mol* | 5.13.1 | MIT | 精确标签 package.json 标明 MIT；如再分发其代码应保留许可文本。 |
| React / React DOM | 19.3.1 | MIT | 精确版本的上游/registry 元数据标明 MIT。 |
| Three.js | 0.187.0 | MIT | 上游 r187 package.json 标明 MIT。 |
| Vite | 8.4.0 | MIT | 上游 v8.4.0 package.json 标明 MIT。 |
| Vitest | 4.0.18 | MIT | 上游 v4.0.18 package.json 标明 MIT。 |
| Playwright | 1.65.1 | Apache-2.0 | 精确版本 package.json 标明 Apache-2.0；NOTICE 要求需按该发行包核对。 |
| TypeScript | 7.0.2 | Apache-2.0 | 精确 npm 版本元数据标示 Apache-2.0；TypeScript 7 属于 native Go 发行线，仍需检查具体发行包所带文件。 |
| Gemmi | 0.7.5 | MPL-2.0 | 修改并分发 MPL 覆盖文件时需遵守其文件级源码义务。 |
| Biopython | 1.88 | Biopython License Agreement | 官方说明部分文件另有 BSD-3-Clause 双许可。本项目通过 pip 安装且不复制其源码；捆绑发行需核对精确 wheel 的逐文件许可。 |
| ViennaRNA | 2.8.0 | 自定义 COPYING 条款（无 SPDX 标识） | 精确 `v2.8.0` 标签的 COPYING 已核对。允许研究、教育、商业使用和修改；对包及衍生作品收费再分发有限制，并要求署名。若纳入商业产品需联系作者。RiboReg 不捆绑 ViennaRNA 二进制。 |

## 全量依赖与 NOTICE 状态

`DEPENDENCY_LICENSES.md` 列出 `pylock.toml` 与 `pnpm-lock.yaml` 中的 416 个精确组件版本。仍有多个 npm/Python 传递依赖需逐包复核。本次生成的 `SBOM.cdx.json` 是带 `NEEDS_REVIEW` 属性的组件身份清单；未确认许可证的包没有填造许可证表达式，因此它不是完整合规 SBOM。NOTICE 是维护者检查草稿，不表示所有第三方 NOTICE 义务已经关闭。

GitHub Windows CI 曾在干净 runner 成功安装锁定依赖；本维护者环境随后进行的干净隔离安装被 Windows 网络套接字权限（WinError 10013）阻断。`DEPENDENCY_LICENSES.md` 中的 NEEDS_REVIEW 项仍未关闭。不能仅凭包名、默认分支或主依赖许可推断传递依赖许可；在所有需复核条目完成精确发行件核对前，本清单仍是审计草稿。

## 数据与模型边界

- ENCODE 原始文件不随仓库分发；用户须从官方 accession 获取、校验并遵照数据提供方的引用要求。
- CISBP-RNA `M00087_2.00` 再分发权限未确认，不包含。
- 用户上传结构、序列、SQLite 数据库、Artifact 和日志不包含。
- `apps/web/public/demo/rna-hairpin-demo.pdb` 文件头注明人工构造坐标，仅作预览，不是实验结构。
- 项目代码许可证不授予第三方数据或软件的再分发权。

## 官方来源

精确版本的官方包元数据/许可证来源按包列在 `DEPENDENCY_LICENSES.md`。重点来源包括：[ViennaRNA 2.8.0 PyPI 页面](https://pypi.org/project/ViennaRNA/2.8.0/)、[精确 v2.8.0 COPYING](https://github.com/ViennaRNA/ViennaRNA/blob/v2.8.0/COPYING)、[Biopython 官方许可说明](https://biopython.org/docs/latest/Tutorial/chapter_introduction.html#how-is-biopython-licensed) 和 [Gemmi 0.7.5 官方文档](https://gemmi.readthedocs.io/en/stable/program.html)。
