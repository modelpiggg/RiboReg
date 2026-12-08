from riboreg_worker.main import run_task


def test_worker_runs_real_viennarna_mfe():
    result = run_task({"kind": "vienna_mfe", "sequence": "GGGAAACCC"})
    assert result["engine"] == "ViennaRNA"
    assert result["version"] == "2.8.0"
    assert len(result["dot_bracket"]) == len(result["sequence"]) == 9
    assert result["evidence_type"] == "algorithmic_result"


def test_worker_runs_user_pwm_scan_without_calling_it_experimental_evidence():
    pwm = [
        {"A": 0.97, "C": 0.01, "G": 0.01, "U": 0.01},
        {"A": 0.01, "C": 0.97, "G": 0.01, "U": 0.01},
    ]
    result = run_task({"kind": "pwm_scan", "sequence": "ACGU", "pwm": pwm})
    assert [(hit["start"], hit["end"]) for hit in result["hits"]] == [(0, 2)]
    assert result["method"] == "user-provided PWM log-odds scan"


def test_worker_scans_browser_contract_multi_pwm_payload_and_preserves_zero_hits():
    import json
    from pathlib import Path

    pwms = json.loads(Path("examples/synthetic-pwm.json").read_text(encoding="utf-8"))
    hit_result = run_task({"kind": "pwm_scan", "sequence": "ACG", "pwms": pwms})
    assert [(hit["start"], hit["end"]) for hit in hit_result["hits"]] == [(0, 3)]
    assert hit_result["hits"][0]["motif_id"] == "SYNTHETIC-DEMO-1"
    assert hit_result["method"] == "user-provided PWM log-odds scan"

    no_hit_result = run_task({"kind": "pwm_scan", "sequence": "UUU", "pwms": pwms})
    assert no_hit_result["hits"] == []
    assert no_hit_result["length"] == 3


def test_worker_rejects_malformed_multi_pwm_payload():
    import pytest

    with pytest.raises(ValueError):
        run_task({"kind": "pwm_scan", "sequence": "ACG", "pwms": [{"matrix": []}]})
