"""Shared real analysis dispatch used by immediate API and queued Worker runs."""
from __future__ import annotations

from typing import Any

from riboreg_bioengine.sequence import analyze_rna


def run_analysis(payload: dict[str, Any]) -> dict[str, object]:
    kind = payload.get("kind")
    composition = analyze_rna(str(payload.get("sequence", "")))
    composition.update({"evidence_type": "algorithmic_result", "method": "nucleotide composition"})
    parameters = payload.get("parameters") or {}

    if kind == "sequence_stats":
        return composition
    if kind == "vienna_mfe":
        from riboreg_bioengine.structure import predict_mfe

        temperature = float(parameters.get("temperature_c", 37.0))
        return {
            **composition,
            **predict_mfe(str(composition["sequence"]), temperature_c=temperature),
            "method": "ViennaRNA minimum free energy",
            "parameters": {"temperature_c": temperature},
        }
    if kind == "pwm_scan":
        from riboreg_bioengine.motif import scan_pwm

        background = parameters.get("background")
        effective_background = ({base: 0.25 for base in "ACGU"}
                                if background is None else background)
        threshold = float(parameters.get("threshold_bits", 0.0))
        pwm = payload.get("pwm")
        pwm_specs = payload.get("pwms")
        if pwm is not None and pwm_specs is not None:
            raise ValueError("pwm 与 pwms 不能同时提供，请只选择一种输入格式。")
        if pwm_specs is None:
            hits = scan_pwm(str(composition["sequence"]), pwm or [],
                            background=effective_background, threshold=threshold)
        else:
            if not isinstance(pwm_specs, list) or not pwm_specs:
                raise ValueError("至少提供一个用户 PWM 才能执行 Motif 扫描。")
            seen_ids: set[str] = set()
            hits = []
            for spec in pwm_specs:
                if not isinstance(spec, dict) or not isinstance(spec.get("matrix"), list):
                    raise ValueError("每个 PWM 项都必须包含 motif_id 和 matrix 概率矩阵。")
                motif_id = spec.get("motif_id")
                if not isinstance(motif_id, str) or not motif_id.strip():
                    raise ValueError("多 PWM 输入的每个 motif_id 都必须是非空字符串。")
                if motif_id in seen_ids:
                    raise ValueError("多 PWM 输入中的 motif_id 必须唯一。")
                seen_ids.add(motif_id)
                name = spec.get("name")
                if name is not None and (not isinstance(name, str) or not name.strip()):
                    raise ValueError("PWM name 如有提供，必须是非空字符串。")
                motif_hits = scan_pwm(str(composition["sequence"]), spec["matrix"],
                                      background=effective_background, threshold=threshold)
                hits.extend({**hit, "motif_id": motif_id, "motif_name": name or motif_id}
                            for hit in motif_hits)
        return {
            **composition,
            "hits": hits,
            "method": "user-provided PWM log-odds scan",
            "parameters": {"background": effective_background, "threshold_bits": threshold},
        }
    if kind == "snv_analysis":
        from riboreg_bioengine.snv import apply_snv, compare_motif_hits, parse_dot_bracket
        from riboreg_bioengine.structure import predict_mfe

        snv = payload.get("snv")
        if not isinstance(snv, dict):
            raise ValueError("SNV 分析必须提供突变位置、REF 和 ALT。")
        position = snv.get("position")
        ref, alt = snv.get("ref"), snv.get("alt")
        if not isinstance(position, int) or isinstance(position, bool):
            raise ValueError("突变位置必须是 1-based 正整数。")
        if not isinstance(ref, str) or not isinstance(alt, str):
            raise ValueError("REF 和 ALT 必须分别提供一个 RNA 碱基。")
        wt = str(composition["sequence"])
        mut = apply_snv(wt, position, ref, alt)
        temperature = float(parameters.get("temperature_c", 37.0))
        wt_fold = predict_mfe(wt, temperature_c=temperature)
        mut_fold = predict_mfe(mut, temperature_c=temperature)
        wt_pairs = parse_dot_bracket(str(wt_fold["dot_bracket"]), len(wt))
        mut_pairs = parse_dot_bracket(str(mut_fold["dot_bracket"]), len(mut))
        motif_payload = payload.get("pwm")
        motif_specs = payload.get("pwms")
        if motif_payload is None and motif_specs is None:
            motif_result: dict[str, object] = {
                "executed": False,
                "reason": "未提供 PWM，本次未执行 Motif 差异分析。",
            }
        else:
            from riboreg_bioengine.motif import scan_pwm

            background = parameters.get("background")
            effective_background = ({base: 0.25 for base in "ACGU"}
                                    if background is None else background)
            threshold = float(parameters.get("threshold_bits", 0.0))
            if motif_payload is not None and motif_specs is not None:
                raise ValueError("pwm 与 pwms 不能同时提供，请只选择一种输入格式。")
            specs = motif_specs if isinstance(motif_specs, list) else [
                {"motif_id": parameters.get("motif_id", "user_pwm_1"), "name": parameters.get("motif_name", "用户 PWM"),
                 "matrix": motif_payload}
            ]
            if not specs:
                raise ValueError("至少提供一个用户 PWM 才能执行 Motif 差异分析。")
            seen_ids: set[str] = set()
            per_motif: list[dict[str, object]] = []
            aggregate = {"retained": [], "score_changed": [], "lost": [], "gained": []}
            for index, spec in enumerate(specs, start=1):
                if not isinstance(spec, dict) or not isinstance(spec.get("matrix"), list):
                    raise ValueError("每个 PWM 项必须包含 motif_id、name 和 matrix 概率矩阵。")
                raw_motif_id = spec.get("motif_id")
                if motif_specs is not None and (not isinstance(raw_motif_id, str) or not raw_motif_id.strip()):
                    raise ValueError("多 PWM 输入的每个 motif_id 都必须是非空字符串。")
                motif_id = str(raw_motif_id or f"user_pwm_{index}")
                if motif_id in seen_ids:
                    raise ValueError("多 PWM 输入中的 motif_id 必须唯一。")
                seen_ids.add(motif_id)
                if "name" in spec and (not isinstance(spec["name"], str) or not spec["name"].strip()):
                    raise ValueError("PWM name 如有提供，必须是非空字符串。")
                wt_hits = scan_pwm(wt, spec["matrix"], background=effective_background, threshold=threshold)
                mut_hits = scan_pwm(mut, spec["matrix"], background=effective_background, threshold=threshold)
                differences = compare_motif_hits(wt_hits, mut_hits, motif_id)
                for category in aggregate:
                    aggregate[category].extend(differences[category])
                motif_result_item = {"motif_id": motif_id, "name": str(spec.get("name") or motif_id),
                                     "wt_hits": wt_hits, "mut_hits": mut_hits, "differences": differences}
                source_metadata = spec.get("source_metadata")
                if isinstance(source_metadata, dict):
                    motif_result_item["source_metadata"] = source_metadata
                motif_result_item["evidence_type"] = "algorithmic_result"
                per_motif.append(motif_result_item)
            contains_reference = any(isinstance(spec.get("source_metadata"), dict) for spec in specs)
            contains_user = any(not isinstance(spec.get("source_metadata"), dict) for spec in specs)
            motif_source = ("CISBP-RNA reference PWM + user-provided PWM" if contains_reference and contains_user
                            else "CISBP-RNA reference PWM" if contains_reference else "用户提供 PWM")
            motif_result = {
                "executed": True,
                "source": motif_source,
                "evidence_type": "algorithmic_result",
                "parameters": {"background": effective_background, "threshold_bits": threshold,
                               "strand_strategy": "forward_only"},
                "motifs": per_motif,
                "differences": aggregate,
            }
        gained = sorted(mut_pairs - wt_pairs)
        lost = sorted(wt_pairs - mut_pairs)
        changed_positions = sorted({position for pair in gained + lost for position in pair})
        version = str(wt_fold["version"])
        return {
            **composition,
            "kind": "snv_analysis",
            "evidence_type": "algorithmic_result",
            "method": "ViennaRNA WT/Mut MFE comparison" + (" + PWM log-odds comparison" if motif_result["executed"] else ""),
            "snv": {"position": position, "ref": ref.upper(), "alt": alt.upper(),
                    "coordinate_system": "1-based", "sequence_version_id": payload.get("sequence_version_id")},
            "wt": {"sequence": wt, "mfe_kcal_mol": wt_fold["mfe_kcal_mol"],
                   "dot_bracket": wt_fold["dot_bracket"]},
            "mut": {"sequence": mut, "mfe_kcal_mol": mut_fold["mfe_kcal_mol"],
                    "dot_bracket": mut_fold["dot_bracket"]},
            "delta_mfe_kcal_mol": float(mut_fold["mfe_kcal_mol"]) - float(wt_fold["mfe_kcal_mol"]),
            "structure_difference": {
                "gained_pairs": [list(pair) for pair in gained],
                "lost_pairs": [list(pair) for pair in lost],
                "changed_positions": changed_positions,
                "coordinate_system": "1-based",
            },
            "motif_analysis": motif_result,
            "viennarna": {"version": version, "parameters": {"temperature_c": temperature}},
            "parameters": {"temperature_c": temperature,
                           "snv": {"position": position, "ref": ref.upper(), "alt": alt.upper()},
                           "pwm_background": (effective_background if motif_result["executed"] else None),
                           "pwm_threshold_bits": parameters.get("threshold_bits", 0.0) if motif_result["executed"] else None,
                           "pwm_strand_strategy": "forward_only" if motif_result["executed"] else None},
            "scientific_limitations": ["MFE 及 Motif 差异为算法计算结果，不等同于实验测得结构或细胞内 RBP 结合。"],
        }
    if kind == "structure_mapping":
        from riboreg_bioengine.structure_mapping import map_rna_sequence_to_structure

        structure = payload.get("_structure")
        if not isinstance(structure, dict) or not isinstance(structure.get("content"), bytes):
            raise ValueError("结构映射任务缺少本地结构文件内容。")
        mapping = map_rna_sequence_to_structure(
            str(composition["sequence"]), structure["content"], str(structure.get("format", "")),
        )
        return {
            **mapping,
            "sequence_version_id": payload.get("sequence_version_id"),
            "structure_asset_id": structure.get("structure_asset_id"),
            "artifact_id": structure.get("artifact_id"),
            "structure_source": {
                "source_id": structure.get("source_id"),
                "name": structure.get("source_name"),
                "accession": structure.get("accession"),
                "claimed_accession": structure.get("claimed_accession"),
                "source_verified": bool(structure.get("source_verified", False)),
                "artifact_sha256": structure.get("sha256"),
            },
            "method": "Gemmi polymer extraction + Biopython local pairwise alignment",
            "evidence_type": "algorithmic_result",
            "parameters": mapping["alignment_parameters"],
        }
    raise ValueError("Unsupported analysis task kind.")
