# 合成体验数据

本目录中的 FASTA 和 PWM 都是人工构造的功能测试输入，不对应真实样本、实验或 RBP motif。

- `synthetic-rna.fasta`：可用于序列统计、ViennaRNA 和 SNV 对照流程。
- `synthetic-pwm.json`：符合工作台多 PWM JSON 输入格式的合成概率矩阵。

矩阵每列依 A/C/G/U 给出概率，四个值相加为 1。导入后界面结果应按算法预测理解。请勿引用为实验结合证据。
