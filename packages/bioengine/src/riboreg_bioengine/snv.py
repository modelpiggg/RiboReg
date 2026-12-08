"""Conservative single-nucleotide RNA variant comparison helpers."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def apply_snv(sequence: str, position: int, ref: str, alt: str) -> str:
    """Return a single-base RNA substitution using 1-based coordinates."""
    seq = "".join(sequence.split()).upper()
    ref = ref.upper()
    alt = alt.upper()
    if not isinstance(position, int) or isinstance(position, bool) or position < 1 or position > len(seq):
        raise ValueError("突变位置必须是序列范围内的 1-based 正整数。")
    if any(base not in "ACGU" for base in seq):
        raise ValueError("ViennaRNA SNV 分析仅接受完全确定的 A/C/G/U 序列；序列含有模糊碱基或 DNA T。")
    if len(ref) != 1 or ref not in "ACGU" or len(alt) != 1 or alt not in "ACGU":
        raise ValueError("REF 和 ALT 必须分别是一个 RNA 碱基 A、C、G 或 U；不会自动转换 DNA T。")
    if seq[position - 1] != ref:
        raise ValueError(f"REF 与序列不一致：位置 {position} 的实际碱基为 {seq[position - 1]}。")
    if ref == alt:
        raise ValueError("REF 与 ALT 相同，不构成单核苷酸替换。")
    mutant = seq[: position - 1] + alt + seq[position:]
    if len(mutant) != len(seq) or sum(a != b for a, b in zip(seq, mutant)) != 1:
        raise RuntimeError("内部错误：SNV 生成结果未满足单碱基替换约束。")
    return mutant


def parse_dot_bracket(structure: str, sequence_length: int) -> set[tuple[int, int]]:
    """Parse simple MFE dot-bracket into ordered 1-based base-pair tuples."""
    if len(structure) != sequence_length:
        raise ValueError("dot-bracket 长度与 RNA 序列长度不一致。")
    stack: list[int] = []
    pairs: set[tuple[int, int]] = set()
    for index, char in enumerate(structure, start=1):
        if char == ".":
            continue
        if char == "(":
            stack.append(index)
        elif char == ")":
            if not stack:
                raise ValueError("dot-bracket 存在未匹配的右括号。")
            left = stack.pop()
            pairs.add((left, index))
        else:
            raise ValueError("MFE dot-bracket 仅支持括号与点；检测到不支持的符号。")
    if stack:
        raise ValueError("dot-bracket 存在未匹配的左括号。")
    return pairs


def compare_motif_hits(
    wt_hits: Sequence[Mapping[str, Any]],
    mut_hits: Sequence[Mapping[str, Any]],
    motif_id: str = "user_pwm_1",
) -> dict[str, object]:
    """Compare forward-only PWM hits retaining scanner's 0-based half-open coordinates."""
    def keyed(hits: Sequence[Mapping[str, Any]]) -> dict[tuple[str, int, int, str], float]:
        return {
            (motif_id, int(hit["start"]), int(hit["end"]), "+"): float(hit["score_bits"])
            for hit in hits
        }

    wt, mut = keyed(wt_hits), keyed(mut_hits)
    same = wt.keys() & mut.keys()
    retained, changed = [], []
    for key in sorted(same):
        item = {"motif_id": key[0], "start": key[1], "end": key[2], "strand": key[3],
                "wt_score_bits": wt[key], "mut_score_bits": mut[key],
                "score_delta_bits": mut[key] - wt[key]}
        (retained if abs(wt[key] - mut[key]) <= 1e-9 else changed).append(item)
    def rows(values: set[tuple[str, int, int, str]], scores: Mapping[tuple[str, int, int, str], float], side: str):
        return [{"motif_id": key[0], "start": key[1], "end": key[2], "strand": key[3],
                 "score_bits": scores[key], "state": side} for key in sorted(values)]
    return {"retained": retained, "score_changed": changed,
            "lost": rows(wt.keys() - mut.keys(), wt, "Lost"),
            "gained": rows(mut.keys() - wt.keys(), mut, "Gained"),
            "coordinate_system": "0-based half-open; scanner is forward-only"}
