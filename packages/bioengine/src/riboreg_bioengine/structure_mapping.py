"""Conservative RNA sequence to coordinate mapping using Gemmi and Biopython.

Gemmi provides the PDB/mmCIF model and identifier parsing. Biopython's C-backed
PairwiseAligner performs local alignment; all coordinate semantics are handled
here so API, Worker, and UI share one mapping contract.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from itertools import islice
from typing import Any, Literal

import gemmi
import Bio
from Bio.Align import PairwiseAligner


PARSER_VERSION = f"Gemmi {gemmi.__version__}"
ALIGNER_VERSION = f"Biopython PairwiseAligner {Bio.__version__}"
MAX_QUERY_LENGTH = 10_000
MAX_ALIGNMENTS_PER_CHAIN = 20
_CANONICAL = frozenset("ACGU")
_RNA_COMPONENT_BASES = {"ADE": "A", "CYT": "C", "GUA": "G", "URA": "U"}
_STANDARD_RNA_COMPONENTS = _CANONICAL | frozenset(_RNA_COMPONENT_BASES)


@dataclass(frozen=True)
class PolymerResidue:
    label_seq_id: int | None
    monomer_id: str
    base: str
    non_standard: bool
    observed: bool
    label_asym_id: str | None
    auth_asym_id: str
    auth_seq_id: str | None
    insertion_code: str | None


@dataclass(frozen=True)
class RnaChain:
    entity_id: str
    label_asym_id: str | None
    auth_asym_id: str
    residues: tuple[PolymerResidue, ...]

    @property
    def sequence(self) -> str:
        return "".join(residue.base for residue in self.residues)


def _clean_cif_value(value: str | None) -> str | None:
    if value is None or value in {".", "?", ""}:
        return None
    return value


def _format_from_name(format: str) -> Literal["pdb", "mmcif"]:
    normalized = format.lower().lstrip(".")
    if normalized in {"pdb", "ent"}:
        return "pdb"
    if normalized in {"cif", "mmcif"}:
        return "mmcif"
    raise ValueError("结构文件仅支持 PDB、CIF 或 mmCIF。")


def _read_structure(content: bytes, format: str) -> tuple[
    gemmi.Structure,
    dict[tuple[str, int, str], str],
    dict[tuple[str, int], dict[str, str | None]],
    dict[tuple[str, int], str],
]:
    file_format = _format_from_name(format)
    try:
        coordinate_format = gemmi.CoorFormat.Pdb if file_format == "pdb" else gemmi.CoorFormat.Mmcif
        structure = gemmi.read_structure_string(content, format=coordinate_format)
        structure.setup_entities()
        if file_format == "pdb":
            structure.assign_label_seq_id()
            # PDB has no label identifiers. MODRES still supplies a parent base
            # for modified residues when it is present in the legacy file.
            parent_by_author: dict[tuple[str, int, str], str] = {}
            for item in structure.mod_residues:
                parent = _clean_cif_value(item.parent_comp_id)
                if parent:
                    parent_by_author[(item.chain_name, item.res_id.seqid.num,
                                      item.res_id.seqid.icode.strip())] = parent
            return structure, parent_by_author, {}, {}

        text = content.decode("utf-8-sig")
        document = gemmi.cif.read_string(text)
        block = document.sole_block()
        parents: dict[tuple[str, int, str], str] = {}
        scheme: dict[tuple[str, int], dict[str, str | None]] = {}
        entity_monomers: dict[tuple[str, int], str] = {}
        polymer_seq_table = block.find_mmcif_category("_entity_poly_seq.")
        for row in polymer_seq_table:
            entity_id = _clean_cif_value(row["entity_id"])
            seq_num = _clean_cif_value(row["num"])
            monomer = _clean_cif_value(row["mon_id"])
            if entity_id and seq_num and monomer:
                entity_monomers[(entity_id, int(seq_num))] = monomer
        scheme_table = block.find_mmcif_category("_pdbx_poly_seq_scheme.")
        for row in scheme_table:
            label_asym = _clean_cif_value(row["asym_id"])
            label_seq = _clean_cif_value(row["seq_id"])
            if label_asym and label_seq:
                scheme[(label_asym, int(label_seq))] = {
                    "auth_asym_id": _clean_cif_value(row["pdb_strand_id"]),
                    "auth_seq_id": _clean_cif_value(row["auth_seq_num"]),
                    "insertion_code": _clean_cif_value(row["pdb_ins_code"]),
                }
        table = block.find_mmcif_category("_pdbx_struct_mod_residue.")
        for row in table:
            label_asym = _clean_cif_value(row["label_asym_id"])
            label_seq = _clean_cif_value(row["label_seq_id"])
            parent = _clean_cif_value(row["parent_comp_id"])
            insertion = _clean_cif_value(row["PDB_ins_code"]) or ""
            if label_asym and label_seq and parent:
                parents[(label_asym, int(label_seq), insertion)] = parent
        return structure, parents, scheme, entity_monomers
    except (RuntimeError, ValueError, UnicodeDecodeError, IndexError) as exc:
        raise ValueError(f"结构文件无法解析：{exc}") from exc


def _base_from_component(component: str, parent: str | None = None) -> str:
    component = gemmi.Entity.first_mon(component.strip().upper())
    parent = gemmi.Entity.first_mon(parent.upper()) if parent else None
    candidate = parent or component
    if candidate in _CANONICAL:
        return candidate
    if candidate in _RNA_COMPONENT_BASES:
        return _RNA_COMPONENT_BASES[candidate]
    try:
        residue = gemmi.find_tabulated_residue(candidate)
        letter = residue.one_letter_code.strip().upper()
        if residue.kind == gemmi.ResidueKind.RNA and letter in _CANONICAL:
            return letter
    except (RuntimeError, ValueError):
        pass
    return "N"


def extract_rna_chains(content: bytes, format: str) -> tuple[list[RnaChain], str]:
    """Extract polymer sequence and actual first-model coordinate records.

    label_seq_id is the polymer coordinate; for legacy PDB, Gemmi assigns a
    derived label sequence position from SEQRES/model alignment. Missing
    coordinates remain explicit polymer rows with observed=False.
    """
    file_format = _format_from_name(format)
    structure, mod_parents, scheme, entity_monomers = _read_structure(content, file_format)
    if len(structure) == 0:
        return [], sha256(content).hexdigest()
    model = structure[0]
    auth_by_subchain: dict[str, str] = {}
    observed_by_subchain: dict[str, dict[int, tuple[gemmi.Residue, str]]] = {}
    for chain in model:
        for residue in chain:
            subchain = residue.subchain or chain.name
            auth_by_subchain.setdefault(subchain, chain.name)
            if residue.label_seq is not None:
                observed_by_subchain.setdefault(subchain, {})[int(residue.label_seq)] = (residue, chain.name)

    output: list[RnaChain] = []
    for entity in structure.entities:
        if entity.entity_type != gemmi.EntityType.Polymer or entity.polymer_type not in {
            gemmi.PolymerType.Rna, gemmi.PolymerType.DnaRnaHybrid,
        }:
            continue
        for subchain in entity.subchains:
            polymer_sequence = list(entity.full_sequence)
            if not polymer_sequence:
                continue
            auth_chain = auth_by_subchain.get(subchain, entity.name)
            observed = observed_by_subchain.get(subchain, {})
            # A PDB MODRES parent is keyed by author coordinates. Build a
            # component-level fallback only when a component has one parent.
            pdb_parent_by_component: dict[str, str] = {}
            if file_format == "pdb":
                possible: dict[str, set[str]] = {}
                for residue, chain_name in observed.values():
                    parent = mod_parents.get((chain_name, residue.seqid.num, residue.seqid.icode.strip()))
                    if parent:
                        possible.setdefault(residue.name.upper(), set()).add(parent)
                pdb_parent_by_component = {key: next(iter(values)) for key, values in possible.items() if len(values) == 1}

            residues: list[PolymerResidue] = []
            for position, sequence_component in enumerate(polymer_sequence, start=1):
                raw_component = (entity_monomers.get((entity.name, position), sequence_component)
                                 if file_format == "mmcif" else sequence_component)
                component = gemmi.Entity.first_mon(raw_component.strip().upper())
                observed_item = observed.get(position)
                observed_residue = observed_item[0] if observed_item else None
                scheme_item = scheme.get((subchain, position), {})
                author_id = (str(observed_residue.seqid.num) if observed_residue else
                             scheme_item.get("auth_seq_id"))
                insertion = ((observed_residue.seqid.icode.strip() if observed_residue else
                              scheme_item.get("insertion_code")) or "")
                author_chain = (observed_item[1] if observed_item else
                                scheme_item.get("auth_asym_id") or auth_chain)
                if file_format == "mmcif":
                    parent = mod_parents.get((subchain, position, insertion))
                else:
                    parent = (mod_parents.get((auth_chain, author_id, insertion))
                              or pdb_parent_by_component.get(component))
                base = _base_from_component(component, parent)
                residues.append(PolymerResidue(
                    label_seq_id=position if file_format == "mmcif" else None,
                    monomer_id=component,
                    base=base,
                    non_standard=component not in _STANDARD_RNA_COMPONENTS,
                    observed=bool(observed_residue and len(observed_residue)) ,
                    label_asym_id=subchain if file_format == "mmcif" else None,
                    auth_asym_id=author_chain,
                    auth_seq_id=author_id,
                    insertion_code=insertion or None,
                ))
            if residues:
                output.append(RnaChain(entity.name, subchain if file_format == "mmcif" else None,
                                       auth_chain, tuple(residues)))
    return output, sha256(content).hexdigest()


def _alignment_to_candidate(query: str, chain: RnaChain, alignment: Any, alignment_index: int) -> dict[str, Any]:
    coordinates = alignment.coordinates.tolist()
    query_start, target_start = int(coordinates[0][0]), int(coordinates[1][0])
    query_end, target_end = int(coordinates[0][-1]), int(coordinates[1][-1])
    paired = matches = columns = 0
    mismatch_positions: list[dict[str, int]] = []
    gap_positions: list[dict[str, int | str | None]] = []
    mapping: list[dict[str, Any]] = []
    unobserved_positions: list[int] = []
    for index in range(len(coordinates[0]) - 1):
        q0, q1 = int(coordinates[0][index]), int(coordinates[0][index + 1])
        t0, t1 = int(coordinates[1][index]), int(coordinates[1][index + 1])
        dq, dt = q1 - q0, t1 - t0
        if dq and dt:
            if dq != dt:
                raise ValueError("比对器返回了非线性区段，无法安全映射残基。")
            for offset in range(dq):
                qpos, tpos = q0 + offset, t0 + offset
                residue = chain.residues[tpos]
                matched = query[qpos] == residue.base and query[qpos] in _CANONICAL
                columns += 1
                paired += 1
                matches += int(matched)
                if not matched:
                    mismatch_positions.append({"query_position_0based": qpos, "polymer_position_1based": tpos + 1})
                if not residue.observed:
                    unobserved_positions.append(qpos + 1)
                mapping.append({
                    "query_position_0based": qpos,
                    "query_position_1based": qpos + 1,
                    "polymer_position_1based": tpos + 1,
                    "observed": residue.observed,
                    "monomer_id": residue.monomer_id,
                    "base": residue.base,
                    "non_standard": residue.non_standard,
                    "label_asym_id": residue.label_asym_id,
                    "auth_asym_id": residue.auth_asym_id,
                    "label_seq_id": residue.label_seq_id,
                    "auth_seq_id": residue.auth_seq_id,
                    "insertion_code": residue.insertion_code,
                })
        elif dq:
            columns += dq
            for qpos in range(q0, q1):
                gap_positions.append({"type": "query_insertion", "query_position_0based": qpos,
                                      "polymer_position_1based": None})
        elif dt:
            columns += dt
            for tpos in range(t0, t1):
                gap_positions.append({"type": "target_insertion", "query_position_0based": None,
                                      "polymer_position_1based": tpos + 1})

    query_coverage = (query_end - query_start) / len(query) if query else 0.0
    target_coverage = (target_end - target_start) / len(chain.residues) if chain.residues else 0.0
    identity = matches / columns if columns else 0.0
    has_gaps = bool(gap_positions)
    exact = not mismatch_positions and not has_gaps and query_coverage == 1.0
    perfect_fragment = not mismatch_positions and not has_gaps
    match_type = "exact" if exact else "exact_fragment" if perfect_fragment else "approximate"
    requires_confirmation = match_type != "exact" or len(query) < 6
    key_source = f"{chain.entity_id}|{chain.label_asym_id or ''}|{chain.auth_asym_id}|{alignment_index}"
    key = sha256(key_source.encode("utf-8")).hexdigest()[:20]
    return {
        "candidate_key": key,
        "alignment_index": alignment_index,
        "entity_id": chain.entity_id,
        "label_asym_id": chain.label_asym_id,
        "auth_asym_id": chain.auth_asym_id,
        "match_type": match_type,
        "requires_confirmation": requires_confirmation,
        "score": float(alignment.score),
        "sequence_identity": identity,
        "query_coverage": query_coverage,
        "target_coverage": target_coverage,
        "alignment_length": columns,
        "mismatch_positions": mismatch_positions,
        "gap_positions": gap_positions,
        "mapping": mapping,
        "unmapped_query_positions_1based": [position for position in range(1, len(query) + 1)
                                             if position not in {row["query_position_1based"] for row in mapping}],
        "unobserved_query_positions": unobserved_positions,
        "alignment_query_start_0based": query_start,
        "alignment_query_end_0based": query_end,
        "alignment_target_start_0based": target_start,
        "alignment_target_end_0based": target_end,
        "paired_residue_count": paired,
        "match_count": matches,
    }


def map_rna_sequence_to_structure(sequence: str, content: bytes, format: str) -> dict[str, Any]:
    """Return all usable RNA-chain alignment candidates; never picks a chain by rank."""
    query = "".join(sequence.split()).upper()
    if not query:
        raise ValueError("RNA 序列不能为空。")
    if len(query) > MAX_QUERY_LENGTH:
        raise ValueError(f"结构映射目前最多支持 {MAX_QUERY_LENGTH:,} nt。")
    invalid = sorted(set(query) - set("ACGURYSWKMBDHVN"))
    if invalid:
        raise ValueError(f"RNA 序列包含无效字符：{', '.join(invalid)}。")
    chains, digest = extract_rna_chains(content, format)
    aligner = PairwiseAligner()
    aligner.mode = "local"
    aligner.match_score = 2.0
    aligner.mismatch_score = -2.0
    aligner.open_gap_score = -6.0
    aligner.extend_gap_score = -1.0
    aligner.epsilon = 1e-9
    candidates: list[dict[str, Any]] = []
    chain_summaries: list[dict[str, Any]] = []
    for chain in chains:
        target = "".join(base if base in _CANONICAL else "?" for base in chain.sequence)
        alignments = aligner.align(query, target)
        emitted = list(islice(iter(alignments), MAX_ALIGNMENTS_PER_CHAIN + 1))
        truncated = len(emitted) > MAX_ALIGNMENTS_PER_CHAIN
        for alignment_index, alignment in enumerate(emitted[:MAX_ALIGNMENTS_PER_CHAIN]):
            candidate = _alignment_to_candidate(query, chain, alignment, alignment_index)
            minimum_pairs = min(6, len(query))
            if candidate["paired_residue_count"] >= minimum_pairs and candidate["sequence_identity"] >= 0.5:
                candidate["alignment_ambiguity_truncated"] = truncated
                candidates.append(candidate)
        chain_summaries.append({
            "entity_id": chain.entity_id,
            "label_asym_id": chain.label_asym_id,
            "auth_asym_id": chain.auth_asym_id,
            "polymer_sequence": chain.sequence,
            "polymer_length": len(chain.residues),
            "observed_residue_count": sum(residue.observed for residue in chain.residues),
            "unobserved_polymer_positions": [index for index, r in enumerate(chain.residues, 1) if not r.observed],
            "non_standard_residues": [
                {"polymer_position_1based": index, "label_seq_id": r.label_seq_id,
                 "monomer_id": r.monomer_id, "base": r.base,
                 "observed": r.observed}
                for index, r in enumerate(chain.residues, 1) if r.non_standard
            ],
        })
    candidates.sort(key=lambda item: (-item["query_coverage"], -item["sequence_identity"],
                                      -item["score"], item["auth_asym_id"],
                                      item["label_asym_id"] or "", item["alignment_index"]))
    automatic = None
    if (len(query) >= 6 and len(candidates) == 1 and candidates[0]["match_type"] == "exact"
            and not candidates[0]["alignment_ambiguity_truncated"]):
        automatic = candidates[0]["candidate_key"]
    return {
        "status": "matched" if candidates else "unmatched" if chains else "no_rna_chains",
        "query_length": len(query),
        "structure_format": _format_from_name(format),
        "structure_sha256": digest,
        "parser": PARSER_VERSION,
        "aligner": ALIGNER_VERSION,
        "alignment_parameters": {"mode": "local", "match": 2, "mismatch": -2,
                                 "gap_open": -6, "gap_extend": -1,
                                 "minimum_aligned_pairs": min(6, len(query)),
                                 "minimum_sequence_identity": 0.5},
        "chains": chain_summaries,
        "candidates": candidates,
        "automatic_selection_candidate_key": automatic,
        "selection_policy": "只有唯一的完整精确匹配会自动建立映射；近似匹配或多候选必须由用户确认。",
    }
