"""Build source-aware Markdown reports from persisted analysis task records."""
from __future__ import annotations

import json
import hashlib
from datetime import timezone
from typing import Any


def _without_private_sequences(value: Any) -> Any:
    """Keep report provenance useful without copying full private sequences."""
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if key in {"sequence", "original_sequence", "normalized_sequence"} and isinstance(item, str):
                result[f"{key}_summary"] = {"length": len(item)}
            else:
                result[key] = _without_private_sequences(item)
        return result
    if isinstance(value, list):
        return [_without_private_sequences(item) for item in value]
    return value


def build_analysis_report(*, task: Any, result: dict[str, Any], provenance: dict[str, Any] | None,
                          project_name: str | None, sample_name: str | None,
                          sequence_version: Any | None) -> str:
    payload = task.payload or {}
    kind = str(payload.get("kind", "unknown"))
    sequence = (sequence_version.normalized_sequence if sequence_version else payload.get("sequence", ""))
    algorithm = (provenance or {}).get("algorithm") or {}
    source = (provenance or {}).get("source") or {}
    created_at = task.created_at
    created_at = created_at.replace(tzinfo=timezone.utc) if created_at.tzinfo is None else created_at.astimezone(timezone.utc)
    created_at_iso = created_at.isoformat(timespec="microseconds").replace("+00:00", "Z")
    kind_labels = {"sequence_stats": "RNA 序列统计", "vienna_mfe": "ViennaRNA 二级结构预测",
                   "pwm_scan": "PWM Motif 扫描", "snv_analysis": "SNV WT/Mut 对照",
                   "structure_mapping": "RNA—结构映射"}
    lines = [
        "# RiboReg 分析报告", "",
        f"- 任务 ID：`{task.task_id}`",
        f"- 分析类型：{kind_labels.get(kind, kind)} (`{kind}`)",
        f"- 任务状态：`{task.status}`",
        f"- 创建时间（数据库记录）：{created_at_iso}",
        f"- 项目：{project_name or '未关联项目'}",
        f"- RNA 样本：{sample_name or '未关联样本'}",
        f"- 序列版本：`{task.sequence_version_id or '未关联已保存版本'}`",
        f"- 输入序列长度：{len(sequence) if isinstance(sequence, str) else '未记录'} nt",
        "",
        "## 方法与参数", "",
        f"- 算法：{algorithm.get('name', '任务结果中未记录')} {algorithm.get('version', '')}".rstrip(),
        f"- 工具版本：{algorithm.get('tool_version') or '未记录'}",
        "- 任务参数：",
        "```json",
        json.dumps(_without_private_sequences(payload.get("parameters", {})), ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
        "## 来源与证据类型", "",
    ]
    motif_analysis = result.get("motif_analysis") if isinstance(result, dict) else None
    result_evidence_type = result.get("evidence_type")
    if result_evidence_type:
        lines.append(f"- 结果证据类型字段：`{result_evidence_type}`")
    if source:
        lines.append(f"- 输入来源记录：{source.get('name', '已关联来源')}（许可：{source.get('license') or '未记录'}）")
    if result.get("evidence_type") == "algorithmic_result" or kind in {"sequence_stats", "vienna_mfe", "pwm_scan", "snv_analysis", "structure_mapping"}:
        lines.append("- 本报告包含算法计算结果；算法结果不等同于实验验证。")
    if isinstance(motif_analysis, dict) and motif_analysis.get("executed"):
        for motif in motif_analysis.get("motifs", []):
            metadata = motif.get("source_metadata") or {}
            if metadata:
                lines.append(
                    f"- 参考 Motif：{motif.get('name', motif.get('motif_id'))} · "
                    f"{metadata.get('database', '来源未记录')} {metadata.get('database_version', '')} · "
                    f"{metadata.get('evidence_type', '类型未记录')} · {metadata.get('source_url', metadata.get('url', '来源链接未记录'))}"
                )
            else:
                lines.append(f"- 用户提供 PWM：`{motif.get('motif_id', '未命名')}`；这是用户输入的算法扫描矩阵，不是实验结合证据。")
        lines.append("- Motif 命中表示 PWM 序列模式匹配，不代表真实实验结合。")
    elif isinstance(motif_analysis, dict) and motif_analysis.get("executed") is False:
        lines.append("- Motif 分析未执行；这不代表零命中。")
    elif not isinstance(motif_analysis, dict) and kind != "pwm_scan":
        lines.append("- 本任务结果未记录 Motif 分析。")
    pwm_specs = payload.get("pwms")
    if not isinstance(pwm_specs, list) and isinstance(payload.get("pwm"), list):
        parameters = payload.get("parameters") if isinstance(payload.get("parameters"), dict) else {}
        pwm_specs = [{"motif_id": parameters.get("motif_id", "user_pwm_1"),
                      "name": parameters.get("motif_name", "用户 PWM"), "matrix": payload["pwm"]}]
    if isinstance(pwm_specs, list):
        canonical = json.dumps(pwm_specs, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        lines += ["", "## PWM 输入", "", f"- 输入矩阵 SHA-256：`{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}`"]
        for spec in pwm_specs:
            metadata = spec.get("source_metadata") if isinstance(spec, dict) else None
            if metadata:
                lines.append(f"- 参考矩阵来源：{metadata.get('database', '未记录')} {metadata.get('database_version', '')} · {metadata.get('motif_id', spec.get('motif_id', '未命名'))} · {metadata.get('source_url', metadata.get('url', '来源链接未记录'))}")
            else:
                lines.append(f"- 用户提供矩阵：`{spec.get('motif_id', '未命名')}`；序列模式匹配结果不属于实验结合证据。")
        lines += ["- 下方保留本次任务实际收到的矩阵及来源元数据。", "", "```json",
                  json.dumps(_without_private_sequences(pwm_specs), ensure_ascii=False, indent=2, sort_keys=True), "```"]
    elif kind == "pwm_scan":
        lines.append("- 用户 PWM 输入未能从任务记录中读取；本报告不将其描述为实验数据。")
    lines += ["", "## 结果", "", "```json",
              json.dumps(_without_private_sequences(result), ensure_ascii=False, indent=2, sort_keys=True),
              "```", "", "## 解释边界", "",
              "本报告整理任务中持久化的计算结果、参数和来源信息，不增加未被数据支持的生物学结论。",
              "完整私有序列不会复制到报告；序列版本 ID、长度和关联来源用于追溯。", ""]
    return "\n".join(lines)
