import pytest

from riboreg_bioengine.snv import apply_snv, compare_motif_hits, parse_dot_bracket
from riboreg_platform_core.application.analysis_service import run_analysis


@pytest.mark.parametrize("position", [1, 9])
def test_apply_snv_uses_one_based_coordinates(position):
    wt = "GGGAAACCC"
    ref = wt[position - 1]
    mut = apply_snv(wt, position, ref, "A" if ref != "A" else "C")
    assert len(mut) == len(wt)
    assert [i + 1 for i, (a, b) in enumerate(zip(wt, mut)) if a != b] == [position]


@pytest.mark.parametrize(("seq", "pos", "ref", "alt", "message"), [
    ("ACGU", 0, "A", "C", "位置"),
    ("ACGU", 5, "A", "C", "位置"),
    ("ACGU", 2, "A", "C", "REF"),
    ("ACGU", 1, "A", "A", "相同"),
    ("ACGU", 1, "A", "T", "RNA 碱基"),
    ("ANGU", 2, "N", "C", "模糊碱基"),
    ("ACGT", 2, "C", "G", "T"),
])
def test_apply_snv_rejects_invalid_input(seq, pos, ref, alt, message):
    with pytest.raises(ValueError, match=message):
        apply_snv(seq, pos, ref, alt)


def test_dot_bracket_pair_parser_and_difference():
    assert parse_dot_bracket("((...))", 7) == {(1, 7), (2, 6)}
    assert parse_dot_bracket(".......", 7) == set()
    with pytest.raises(ValueError, match="未匹配"):
        parse_dot_bracket("(...", 4)
    with pytest.raises(ValueError, match="不支持"):
        parse_dot_bracket("[....]", 6)


def test_motif_diff_classification_keeps_scanner_coordinates():
    wt = [{"start": 0, "end": 2, "score_bits": 1.0}, {"start": 3, "end": 4, "score_bits": 2.0}, {"start": 5, "end": 7, "score_bits": 2.0}]
    mut = [{"start": 0, "end": 2, "score_bits": 1.5}, {"start": 3, "end": 4, "score_bits": 2.0}, {"start": 8, "end": 10, "score_bits": 2.0}]
    diff = compare_motif_hits(wt, mut, "pwm-x")
    assert len(diff["score_changed"]) == 1
    assert diff["score_changed"][0]["score_delta_bits"] == 0.5
    assert len(diff["retained"]) == 1
    assert diff["lost"][0]["start"] == 5
    assert diff["gained"][0]["start"] == 8


def test_snv_can_compare_multiple_user_pwms_with_shared_parameters():
    result = run_analysis({
        "kind": "snv_analysis", "sequence": "ACGUACGU",
        "snv": {"position": 1, "ref": "A", "alt": "C"},
        "pwms": [
            {"motif_id": "A-only", "name": "A 模式", "matrix": [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}]},
            {"motif_id": "C-only", "name": "C 模式", "matrix": [{"A": 0.0, "C": 1.0, "G": 0.0, "U": 0.0}]},
        ],
        "parameters": {"threshold_bits": 1.5, "temperature_c": 37.0},
    })
    assert [item["motif_id"] for item in result["motif_analysis"]["motifs"]] == ["A-only", "C-only"]
    assert result["motif_analysis"]["differences"]["lost"]
    assert result["motif_analysis"]["differences"]["gained"]
    assert result["motif_analysis"]["evidence_type"] == "algorithmic_result"
    assert result["motif_analysis"]["parameters"]["background"] == {base: 0.25 for base in "ACGU"}
    assert result["parameters"]["pwm_background"] == {base: 0.25 for base in "ACGU"}
    assert result["motif_analysis"]["differences"] == {
        category: [hit for item in result["motif_analysis"]["motifs"] for hit in item["differences"][category]]
        for category in ("retained", "score_changed", "lost", "gained")
    }


def test_snv_single_pwm_reports_per_motif_scores_and_threshold_results():
    result = run_analysis({
        "kind": "snv_analysis", "sequence": "ACGU",
        "snv": {"position": 1, "ref": "A", "alt": "C"},
        "pwm": [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}],
        "parameters": {"threshold_bits": 2.0},
    })
    motif = result["motif_analysis"]["motifs"][0]
    assert motif["motif_id"] == "user_pwm_1"
    assert motif["wt_hits"] == [{"start": 0, "end": 1, "score_bits": 2.0}]
    assert motif["mut_hits"] == []
    assert motif["differences"]["lost"][0]["score_bits"] == 2.0
    assert result["motif_analysis"]["differences"]["lost"] == motif["differences"]["lost"]


@pytest.mark.parametrize("pwms", [
    [{"motif_id": "same", "matrix": [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}]},
     {"motif_id": "same", "matrix": [{"A": 0.0, "C": 1.0, "G": 0.0, "U": 0.0}]}],
    [{"motif_id": "", "matrix": [{"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}]}],
])
def test_snv_rejects_ambiguous_or_duplicate_multi_pwm_ids(pwms):
    with pytest.raises(ValueError):
        run_analysis({
            "kind": "snv_analysis", "sequence": "ACGU",
            "snv": {"position": 1, "ref": "A", "alt": "C"}, "pwms": pwms,
        })


def test_snv_rejects_both_single_and_multi_pwm_inputs():
    col = {"A": 1.0, "C": 0.0, "G": 0.0, "U": 0.0}
    with pytest.raises(ValueError, match="不能同时"):
        run_analysis({
            "kind": "snv_analysis", "sequence": "ACGU",
            "snv": {"position": 1, "ref": "A", "alt": "C"},
            "pwm": [col], "pwms": [{"motif_id": "m", "matrix": [col]}],
        })
