# 数据来源与致谢

## ENCODE eCLIP

示例公开记录来自 ENCODE。已验证来源为文件 accession `ENCFF613UUR`，实验 `ENCSR381VNR`，SRSF9、Homo sapiens、K562 eCLIP、GRCh38。官方文件页：<https://www.encodeproject.org/files/ENCFF613UUR/>。已记录官方 MD5：`287106917170417a4ec373fd68daac02`。原始 BED 文件和导入数据库不随本仓库分发；使用者应从官方页面获取、遵循 ENCODE 的使用/引用说明并保留 accession。

ENCODE peak 表示对应实验条件下的区域信号，不自动等同于特定转录本级结合结论。

## RNA 结构

结构浏览接受用户本地 PDB/mmCIF。作为验收例子的 PDB 1EHZ 是酵母 tRNA-Phe（链 A）；结构页面会区分内置合成演示结构和用户文件。引用真实结构时请按 RCSB PDB 条目要求引用：<https://www.rcsb.org/structure/1EHZ>。仓库的 `apps/web/public/demo/rna-hairpin-demo.pdb` 是人工构造的演示坐标，不是实验结构。

## CISBP-RNA PWM

历史验收使用过 SRSF9 PWM `M00087_2.00`，官方数据入口：<https://cisbp-rna.ccbr.utoronto.ca/>。目前没有确认该矩阵可再分发。因此本仓库不包含它；用户应自行查阅数据提供方的条款。算法读取用户提供或本地导入矩阵，PWM 命中属于计算结果。

## 软件引用

- ViennaRNA：<https://github.com/ViennaRNA/ViennaRNA>；正式引用请以其官方文档/论文为准。
- Biopython：<https://biopython.org/>。
- Gemmi：<https://gemmi.readthedocs.io/>。
- Mol*：<https://molstar.org/>。
- Three.js：<https://threejs.org/>。

项目代码使用这些依赖，不代表本项目拥有其版权或能够替数据/依赖重新授权。
