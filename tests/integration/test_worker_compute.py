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
