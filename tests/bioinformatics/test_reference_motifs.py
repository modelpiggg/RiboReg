from pathlib import Path

import pytest

from riboreg_bioengine.reference_motifs import (
    EXPECTED_SHA256,
    default_source_path,
    load_srsf9_reference,
    parse_cisbp_probability_matrix,
)


@pytest.mark.skipif(not default_source_path().is_file(), reason="CISBP-RNA source file is not locally available")
def test_official_srsf9_matrix_matches_pinned_source_without_normalization():
    source = default_source_path()
    record = load_srsf9_reference(source)
    raw_lines = [line.split() for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
    matrix = record["matrix"]

    assert record["sha256"] == EXPECTED_SHA256
    assert record["source_bytes"] == source.stat().st_size == 543
    assert record["motif_id"] == "M00087_2.00"
    assert record["tf_id"] == "T080430_2.00"
    assert record["evidence_type"] == "Direct"
    assert record["matrix_type"] == "probability PWM"
    assert record["base_order"] == ["A", "C", "G", "U"]
    assert len(matrix) == 7
    assert list(matrix[0]) == ["A", "C", "G", "U"]
    for position, (row, parsed) in enumerate(zip(raw_lines[1:], matrix, strict=True), start=1):
        assert int(row[0]) == position
        assert parsed == {base: float(value) for base, value in zip("ACGU", row[1:], strict=True)}
        assert abs(sum(parsed.values()) - 1.0) < 1e-8


@pytest.mark.parametrize(
    "text",
    [
        "Pos A C G T\n1 0.25 0.25 0.25 0.25",
        "Pos A C G U\n1 0.25 0.25 0.25 0.25\n3 0.25 0.25 0.25 0.25",
        "Pos A C G U\n1 0.25 0.25 0.25",
        "Pos A C G U\n1 0.1 0.1 0.1 0.1",
        "Pos A C G U\n1 nan 0.2 0.3 0.5",
        "Pos A C G U\n1 0.2 0.2 0.2 0.4\n2 0.2 0.2 0.2 0.4\n3 0.2 0.2 0.2 0.4\n4 0.2 0.2 0.2 0.4\n5 0.2 0.2 0.2 0.4\n6 0.2 0.2 0.2 0.4",
    ],
)
def test_reference_matrix_parser_rejects_invalid_headers_positions_width_sums_and_length(text):
    with pytest.raises(ValueError):
        parse_cisbp_probability_matrix(text)


def test_reference_loader_rejects_changed_source_bytes(tmp_path: Path):
    changed = tmp_path / "changed.txt"
    changed.write_text("Pos A C G U\n", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        load_srsf9_reference(changed)
