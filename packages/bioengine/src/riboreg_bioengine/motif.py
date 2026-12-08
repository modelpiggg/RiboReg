from collections.abc import Mapping, Sequence
from math import isfinite, log2


def scan_pwm(
    sequence: str,
    pwm: Sequence[Mapping[str, float]],
    *,
    background: Mapping[str, float] | None = None,
    threshold: float = 0.0,
) -> list[dict[str, float | int]]:
    """Scan probability PWM using log2 odds; coordinates are 0-based half-open.

    Ambiguous windows are skipped. The input must contain A/C/G/U probabilities
    per column; count matrices need explicit normalization before calling.
    """
    if not isinstance(threshold, (int, float)) or isinstance(threshold, bool) or not isfinite(threshold):
        raise ValueError("PWM 阈值必须是有限数值。")
    bg = {base: 0.25 for base in "ACGU"} if background is None else background
    if (
        not isinstance(bg, Mapping)
        or set(bg) != set("ACGU")
        or any(not isinstance(v, (int, float)) or isinstance(v, bool) or not isfinite(v) or v <= 0 for v in bg.values())
        or abs(sum(bg.values()) - 1.0) > 1e-8
    ):
        raise ValueError("背景频率必须是正数且 A/C/G/U 总和为 1。")
    if not pwm or any(not isinstance(col, Mapping) or set(col) != set("ACGU") for col in pwm):
        raise ValueError("PWM 必须为非空的 A/C/G/U 概率列。")
    for col in pwm:
        values = col.values()
        if any(
            not isinstance(v, (int, float)) or isinstance(v, bool) or not isfinite(v) or v < 0 or v > 1
            for v in values
        ):
            raise ValueError("PWM 概率必须是有限数值且位于 [0, 1]。")
        if abs(sum(values) - 1.0) > 1e-6:
            raise ValueError("PWM 每列的 A/C/G/U 概率之和必须为 1。")
    hits: list[dict[str, float | int]] = []
    width = len(pwm)
    for start in range(len(sequence) - width + 1):
        window = sequence[start : start + width].upper()
        if any(base not in "ACGU" for base in window):
            continue
        score = sum(log2(max(pwm[i][base], 1e-12) / bg[base]) for i, base in enumerate(window))
        if score >= threshold:
            hits.append({"start": start, "end": start + width, "score_bits": score})
    return hits
