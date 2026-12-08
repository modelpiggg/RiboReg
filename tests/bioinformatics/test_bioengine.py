import pytest

from riboreg_bioengine.motif import scan_pwm
from riboreg_bioengine.sequence import analyze_rna, parse_fasta_records
from riboreg_bioengine.structure import predict_mfe


def test_sequence_statistics_and_single_record_fasta():
    result = analyze_rna(">sample\nACGUAC")
    assert result["sequence"] == "ACGUAC"
    assert result["length"] == 6
    assert result["counts"] == {"A": 2, "C": 2, "G": 1, "U": 1}
    assert result["gc_percent_canonical"] == pytest.approx(50.0)


def test_multi_record_fasta_parsing():
    records = parse_fasta_records(">alpha\nacgu\n>beta description\nGGG\nAAACCC")
    assert records == [
        {"header": "alpha", "sequence": "acgu"},
        {"header": "beta description", "sequence": "GGG\nAAACCC"},
    ]


def test_sequence_rejects_silent_dna_conversion():
    with pytest.raises(ValueError, match="T"):
        analyze_rna("ACGT")


def test_pwm_scan_returns_zero_based_half_open_hits():
    pwm = [
        {"A": 0.97, "C": 0.01, "G": 0.01, "U": 0.01},
        {"A": 0.01, "C": 0.97, "G": 0.01, "U": 0.01},
    ]
    hits = scan_pwm("ACNAC", pwm, threshold=3.0)
    assert [(hit["start"], hit["end"]) for hit in hits] == [(0, 2), (3, 5)]
    assert all(hit["score_bits"] > 0 for hit in hits)


@pytest.mark.parametrize("bad_column", [
    {"A": 0.2, "C": 0.2, "G": 0.2, "U": 0.2},
    {"A": float("nan"), "C": 0.0, "G": 0.0, "U": 0.0},
    {"A": float("inf"), "C": 0.0, "G": 0.0, "U": 0.0},
    {"A": -0.1, "C": 0.4, "G": 0.4, "U": 0.3},
])
def test_pwm_scan_rejects_invalid_probability_columns(bad_column):
    with pytest.raises(ValueError):
        scan_pwm("A", [bad_column])


def test_pwm_threshold_is_inclusive_and_ambiguity_windows_are_skipped():
    pwm = [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}]
    assert scan_pwm("A", pwm, threshold=2.0) == [{"start": 0, "end": 1, "score_bits": 2.0}]
    assert scan_pwm("A", pwm, threshold=2.000001) == []
    assert scan_pwm("N", pwm, threshold=-10.0) == []


def test_pwm_default_background_is_uniform_and_explicit_empty_background_is_rejected():
    pwm = [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}]
    assert scan_pwm("A", pwm)[0]["score_bits"] == 2.0
    with pytest.raises(ValueError, match="背景频率"):
        scan_pwm("A", pwm, background={})


@pytest.mark.parametrize("threshold", [float("nan"), float("inf"), float("-inf")])
def test_pwm_scan_rejects_non_finite_threshold(threshold):
    pwm = [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}]
    with pytest.raises(ValueError, match="阈值"):
        scan_pwm("A", pwm, threshold=threshold)


def test_viennarna_real_mfe_prediction():
    result = predict_mfe("GGGAAACCC")
    assert result["version"] == "2.8.0"
    assert len(result["dot_bracket"]) == len(result["sequence"]) == 9
    assert isinstance(result["mfe_kcal_mol"], float)
    assert result["engine"] == "ViennaRNA"
