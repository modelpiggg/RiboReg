"""Verified, local-only access to the single CISBP-RNA SRSF9 probability PWM."""
from __future__ import annotations

import hashlib
import os
from math import isfinite
from pathlib import Path

MOTIF_ID = "M00087_2.00"
EXPECTED_SHA256 = "335842db0bd982cd04068aef8ae20fe99fefc5cf93819211a3124900416203c7"
SOURCE_URL = "https://cisbp-rna.ccbr.utoronto.ca/data/2_00/DataFiles/PWMs/Files/M00087_2.00.txt"
RECORD_URL = "https://cisbp-rna.ccbr.utoronto.ca/TFreport.php?orderby=N&searchTF=T080430_2.00"


def parse_cisbp_probability_matrix(text: str) -> list[dict[str, float]]:
    """Parse the official Pos/A/C/G/U probability matrix without normalization."""
    rows = [line.split() for line in text.splitlines() if line.strip()]
    if not rows or rows[0] != ["Pos", "A", "C", "G", "U"]:
        raise ValueError("CISBP-RNA 矩阵表头必须为 Pos A C G U。")
    if len(rows) != 8:
        raise ValueError("SRSF9 M00087_2.00 应包含恰好 7 个矩阵位置。")
    matrix: list[dict[str, float]] = []
    for expected_position, row in enumerate(rows[1:], start=1):
        if len(row) != 5 or row[0] != str(expected_position):
            raise ValueError("矩阵位置必须从 1 到 7 连续，且每行含四个概率值。")
        try:
            values = [float(value) for value in row[1:]]
        except ValueError as exc:
            raise ValueError(f"位置 {expected_position} 含非法概率值。") from exc
        if any(not isfinite(value) or not 0.0 <= value <= 1.0 for value in values):
            raise ValueError(f"位置 {expected_position} 的概率必须为有限数且位于 [0, 1]。")
        if abs(sum(values) - 1.0) > 1e-8:
            raise ValueError(f"位置 {expected_position} 的 A/C/G/U 概率和不为 1。")
        matrix.append(dict(zip(("A", "C", "G", "U"), values, strict=True)))
    return matrix


def default_source_path() -> Path:
    configured = os.environ.get("RIBOREG_REFERENCE_MOTIF_PATH")
    if configured:
        return Path(configured).resolve()
    return (Path.cwd() / "runtime-data" / "reference-motifs" / "cisbp-rna" / f"{MOTIF_ID}.txt").resolve()


def load_srsf9_reference(path: Path | None = None) -> dict[str, object]:
    """Read the unmodified official source file and enforce its pinned checksum."""
    source_path = path or default_source_path()
    raw = source_path.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    if sha256 != EXPECTED_SHA256:
        raise ValueError("CISBP-RNA 原始文件 SHA-256 不匹配，拒绝导入。")
    text = raw.decode("utf-8")
    matrix = parse_cisbp_probability_matrix(text)
    return {
        "motif_id": MOTIF_ID,
        "motif_name": "SRSF9",
        "tf_id": "T080430_2.00",
        "rbp_name": "SRSF9",
        "species": "Homo sapiens",
        "source_database": "CISBP-RNA",
        "source_version": "2.00",
        "source_url": SOURCE_URL,
        "record_url": RECORD_URL,
        "study": "Ray et al. (2013)",
        "evidence_type": "Direct",
        "matrix": matrix,
        "matrix_type": "probability PWM",
        "base_order": ["A", "C", "G", "U"],
        "sequence_length": 7,
        "sha256": sha256,
        "source_bytes": len(raw),
    }
