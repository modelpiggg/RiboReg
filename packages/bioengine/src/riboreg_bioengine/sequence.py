from collections import Counter

RNA_ALPHABET = frozenset("ACGURYSWKMBDHVN")


def analyze_rna(sequence: str) -> dict[str, object]:
    lines = [line.strip() for line in sequence.splitlines() if line.strip()]
    headers = [line for line in lines if line.startswith(">")]
    if len(headers) > 1:
        raise ValueError("当前分析接口一次接受一个 FASTA 记录。")
    sequence_lines = [line for line in lines if not line.startswith(">")]
    normalized = "".join("".join(sequence_lines).split()).upper()
    if not normalized:
        raise ValueError("RNA 序列不能为空。")
    invalid = sorted(set(normalized) - RNA_ALPHABET)
    if invalid:
        raise ValueError(f"RNA 序列包含不支持的字符：{', '.join(invalid)}。请勿将 DNA 的 T 静默转换为 U。")
    counts = Counter(normalized)
    canonical = sum(counts[b] for b in "ACGU")
    gc = ((counts["G"] + counts["C"]) / canonical * 100) if canonical else None
    return {
        "sequence": normalized,
        "length": len(normalized),
        "counts": {base: counts[base] for base in "ACGU"},
        "ambiguous_count": len(normalized) - canonical,
        "gc_percent_canonical": gc,
    }


def parse_fasta_records(text: str) -> list[dict[str, str]]:
    """Parse multiple FASTA records while preserving each raw record sequence."""
    records: list[dict[str, str]] = []
    header: str | None = None
    chunks: list[str] = []
    plain_chunks: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith(">"):
            if header is None and plain_chunks:
                raise ValueError("纯序列不能与 FASTA 标题混合。")
            if header is not None:
                sequence = "\n".join(chunks)
                if not sequence:
                    raise ValueError(f"FASTA 记录 {header!r} 没有序列内容。")
                records.append({"header": header, "sequence": sequence})
            header, chunks = line[1:].strip(), []
            if not header:
                raise ValueError("FASTA 标题不能为空。")
        else:
            if header is None:
                plain_chunks.append(line)
            else:
                chunks.append(line)
    if header is not None:
        sequence = "\n".join(chunks)
        if not sequence:
            raise ValueError(f"FASTA 记录 {header!r} 没有序列内容。")
        records.append({"header": header, "sequence": sequence})
    if not records:
        if plain_chunks:
            return [{"header": "sequence_1", "sequence": "\n".join(plain_chunks)}]
        raise ValueError("输入中没有可解析的 FASTA 记录。")
    return records
