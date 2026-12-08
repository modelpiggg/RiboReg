"""Strict parsers for public, processed RBP evidence files."""
from __future__ import annotations

import gzip
from dataclasses import dataclass


@dataclass(frozen=True)
class NarrowPeakRecord:
    record_id: str
    chrom: str
    start: int
    end: int
    name: str
    score: str
    strand: str | None
    signal_value: str | None
    p_value: str | None
    q_value: str | None
    peak_offset: str | None
    raw_fields: tuple[str, ...]


def parse_narrowpeak(data: bytes, *, accession: str, max_records: int = 2_000_000) -> list[NarrowPeakRecord]:
    """Parse narrowPeak/BED6+4; coordinates remain BED 0-based half-open."""
    if data[:2] == b"\x1f\x8b":
        try:
            data = gzip.decompress(data)
        except (OSError, EOFError) as exc:
            raise ValueError("narrowPeak gzip 文件无法解压。") from exc
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("narrowPeak 文件必须是 UTF-8 文本。") from exc
    records: list[NarrowPeakRecord] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.startswith(("#", "track ", "browser ")):
            continue
        fields = tuple(line.rstrip("\r").split("\t"))
        if len(fields) != 10:
            raise ValueError(f"第 {line_number} 行字段数为 {len(fields)}，narrowPeak 必须恰好为 10 列。")
        try:
            start, end = int(fields[1]), int(fields[2])
        except ValueError as exc:
            raise ValueError(f"第 {line_number} 行坐标不是整数。") from exc
        if not fields[0] or start < 0 or end <= start:
            raise ValueError(f"第 {line_number} 行 BED 区间非法。")
        if fields[5] not in {"+", "-", "."}:
            raise ValueError(f"第 {line_number} 行链字段非法。")
        if len(records) >= max_records:
            raise ValueError(f"文件记录数超过上限 {max_records}。")
        records.append(NarrowPeakRecord(
            record_id=f"{accession}:{line_number}", chrom=fields[0], start=start, end=end,
            name=fields[3], score=fields[4], strand=None if fields[5] == "." else fields[5],
            signal_value=None if fields[6] == "." else fields[6],
            p_value=None if fields[7] == "." else fields[7],
            q_value=None if fields[8] == "." else fields[8],
            peak_offset=None if fields[9] == "." else fields[9], raw_fields=fields,
        ))
    if not records:
        raise ValueError("narrowPeak 文件没有可导入记录。")
    return records
