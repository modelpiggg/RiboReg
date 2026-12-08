from riboreg_bioengine.sequence import analyze_rna


def analyze_sequence(sequence: str) -> dict[str, object]:
    result = analyze_rna(sequence)
    result["evidence_type"] = "algorithmic_result"
    result["method"] = "nucleotide composition"
    return result
