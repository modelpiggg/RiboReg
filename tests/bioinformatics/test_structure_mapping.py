from __future__ import annotations

from pathlib import Path

import pytest

from riboreg_bioengine.structure_mapping import extract_rna_chains, map_rna_sequence_to_structure


def mmcif_fixture(sequence="ACGUACGUACGU", *, label="L1", auth="RNA", observed=None,
                  author_numbers=None, insertions=None, modifications=None, polymer_type="polyribonucleotide"):
    observed = set(range(1, len(sequence) + 1)) if observed is None else set(observed)
    author_numbers = author_numbers or {i: str(i) for i in range(1, len(sequence) + 1)}
    insertions = insertions or {}
    modifications = modifications or {}
    monomers = [modifications.get(i, base) for i, base in enumerate(sequence, 1)]
    poly_rows = "\n".join(f"1 {i} {monomer}" for i, monomer in enumerate(monomers, 1))
    scheme_rows = []
    for i, monomer in enumerate(monomers, 1):
        ins = insertions.get(i, "?")
        scheme_rows.append(f"{label} 1 {i} {monomer} {i} {author_numbers[i]} {auth} {ins} n")
    atom_rows = []
    for atom_id, i in enumerate(sorted(observed), 1):
        monomer = monomers[i - 1]
        ins = insertions.get(i, "?")
        auth_num = author_numbers[i]
        atom_rows.append(
            f"ATOM {atom_id} P P . {monomer} {label} 1 {i} {ins} "
            f"{atom_id}.0 0.0 0.0 1.0 20.0 ? {auth_num} {monomer} {auth} P 1"
        )
    mod_rows = []
    for i, parent in modifications.items():
        monomer = monomers[i - 1]
        ins = insertions.get(i, "?")
        mod_rows.append(f'{i} {label} {monomer} {i} {auth} {monomer} {author_numbers[i]} {ins} {sequence[i - 1]} "test modification"')
    mod_category = ""
    if mod_rows:
        mod_category = """loop_
_pdbx_struct_mod_residue.id
_pdbx_struct_mod_residue.label_asym_id
_pdbx_struct_mod_residue.label_comp_id
_pdbx_struct_mod_residue.label_seq_id
_pdbx_struct_mod_residue.auth_asym_id
_pdbx_struct_mod_residue.auth_comp_id
_pdbx_struct_mod_residue.auth_seq_id
_pdbx_struct_mod_residue.PDB_ins_code
_pdbx_struct_mod_residue.parent_comp_id
_pdbx_struct_mod_residue.details
""" + "\n".join(mod_rows) + "\n"
    return f"""data_SYNTH
_entry.id SYNTH
loop_
_entity.id
_entity.type
1 polymer
loop_
_entity_poly.entity_id
_entity_poly.type
_entity_poly.pdbx_seq_one_letter_code_can
_entity_poly.pdbx_seq_one_letter_code
_entity_poly.pdbx_strand_id
1 {polymer_type} {sequence} {sequence} {auth}
loop_
_entity_poly_seq.entity_id
_entity_poly_seq.num
_entity_poly_seq.mon_id
{poly_rows}
loop_
_struct_asym.id
_struct_asym.entity_id
{label} 1
loop_
_pdbx_poly_seq_scheme.asym_id
_pdbx_poly_seq_scheme.entity_id
_pdbx_poly_seq_scheme.seq_id
_pdbx_poly_seq_scheme.mon_id
_pdbx_poly_seq_scheme.pdb_seq_num
_pdbx_poly_seq_scheme.auth_seq_num
_pdbx_poly_seq_scheme.pdb_strand_id
_pdbx_poly_seq_scheme.pdb_ins_code
_pdbx_poly_seq_scheme.hetero
{chr(10).join(scheme_rows)}
{mod_category}loop_
_atom_site.group_PDB
_atom_site.id
_atom_site.type_symbol
_atom_site.label_atom_id
_atom_site.label_alt_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_entity_id
_atom_site.label_seq_id
_atom_site.pdbx_PDB_ins_code
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
_atom_site.occupancy
_atom_site.B_iso_or_equiv
_atom_site.pdbx_formal_charge
_atom_site.auth_seq_id
_atom_site.auth_comp_id
_atom_site.auth_asym_id
_atom_site.auth_atom_id
_atom_site.pdbx_PDB_model_num
{chr(10).join(atom_rows)}
"""


def pdb_atom(serial: int, residue: str, auth_seq: int, *, chain="A", insertion=" ") -> str:
    comp_id = {"A": "ADE", "C": "CYT", "G": "GUA", "U": "URA"}.get(residue, residue)
    return (f"ATOM  {serial:5d} {' P  ':4s}{' ':1s}{comp_id:>3s} {chain}{auth_seq:4d}{insertion}   "
            f"{float(serial):8.3f}{0.0:8.3f}{0.0:8.3f}{1.0:6.2f}{20.0:6.2f}          {'P':>2s}\n")


def pdb_fixture() -> bytes:
    return ("HEADER    SYNTHETIC RNA TEST\n"
            "SEQRES   1 A    4  ADE CYT GUA URA\n"
            + pdb_atom(1, "A", 10)
            + pdb_atom(2, "C", 10, insertion="A")
            + pdb_atom(3, "U", 13)
            + "TER\nEND\n").encode()


def test_mmcif_preserves_label_auth_ids_insertions_and_unobserved_residues():
    content = mmcif_fixture(
        sequence="ACGU", label="label_R", auth="authRNA", observed={1, 2, 4},
        author_numbers={1: "9", 2: "10", 3: "12", 4: "13"},
        insertions={2: "A"}, modifications={2: "5MC"},
    ).encode()
    chains, _ = extract_rna_chains(content, "mmcif")
    assert len(chains) == 1
    chain = chains[0]
    assert chain.sequence == "ACGU"
    assert (chain.label_asym_id, chain.auth_asym_id) == ("label_R", "authRNA")
    assert chain.residues[1].non_standard
    assert chain.residues[1].monomer_id == "5MC"
    assert chain.residues[1].base == "C"
    assert (chain.residues[1].auth_seq_id, chain.residues[1].insertion_code) == ("10", "A")
    assert not chain.residues[2].observed
    assert chain.residues[2].auth_seq_id == "12"


def test_pdb_seqres_maps_observed_residues_and_insertion_code_without_fake_label_id():
    chains, _ = extract_rna_chains(pdb_fixture(), "pdb")
    assert len(chains) == 1
    chain = chains[0]
    assert chain.sequence == "ACGU"
    assert chain.label_asym_id is None
    assert chain.residues[1].label_seq_id is None  # PDB has no label_seq_id namespace.
    assert (chain.residues[1].auth_seq_id, chain.residues[1].insertion_code) == ("10", "A")
    assert not chain.residues[2].observed
    assert chain.residues[2].auth_seq_id is None


def test_mapping_returns_identity_coverage_mismatches_gaps_and_unobserved_status():
    sequence = "ACGUACGUACGU"
    content = mmcif_fixture(sequence, observed=set(range(1, 6)) | set(range(7, 13))).encode()
    exact = map_rna_sequence_to_structure(sequence, content, "cif")
    candidate = exact["candidates"][0]
    assert candidate["match_type"] == "exact"
    assert candidate["sequence_identity"] == 1.0
    assert candidate["query_coverage"] == candidate["target_coverage"] == 1.0
    assert candidate["alignment_length"] == len(sequence)
    assert candidate["mapping"][5]["observed"] is False
    assert exact["automatic_selection_candidate_key"] == candidate["candidate_key"]

    mismatch = map_rna_sequence_to_structure("ACGUACGAACGU", content, "mmcif")["candidates"][0]
    assert mismatch["match_type"] == "approximate"
    assert mismatch["mismatch_positions"]

    indel = map_rna_sequence_to_structure("ACGUACGACGU", content, "mmcif")["candidates"][0]
    assert indel["match_type"] == "approximate"
    assert indel["gap_positions"]


def test_exact_subsequence_partial_query_and_multichain_candidates_are_not_auto_selected():
    pdb = ("HEADER    SYNTHETIC MULTICHAIN RNA TEST\n"
           "SEQRES   1 A   12  GUA GUA GUA GUA ADE CYT GUA URA ADE CYT CYT CYT\n"
           "SEQRES   1 B   12  GUA GUA GUA GUA ADE CYT GUA URA ADE CYT CYT CYT\n")
    for chain in ("A", "B"):
        for index, base in enumerate("GGGGACGUACCC", 1):
            pdb += pdb_atom(index + (0 if chain == "A" else 20), base, index, chain=chain)
    pdb += "END\n"
    result = map_rna_sequence_to_structure("ACGUAC", pdb.encode(), "pdb")
    assert result["status"] == "matched"
    assert {item["auth_asym_id"] for item in result["candidates"]} == {"A", "B"}
    assert result["automatic_selection_candidate_key"] is None
    assert all(item["match_type"] == "exact" for item in result["candidates"])


def test_unique_exact_subsequence_is_reported_as_exact_with_partial_target_coverage():
    sequence = "GGGGACGUACCC"
    pdb = ("HEADER    SYNTHETIC SUBSEQUENCE TEST\n"
           "SEQRES   1 A   12  GUA GUA GUA GUA ADE CYT GUA URA ADE CYT CYT CYT\n")
    for index, base in enumerate(sequence, 1):
        pdb += pdb_atom(index, base, index)
    pdb += "END\n"
    result = map_rna_sequence_to_structure("ACGUAC", pdb.encode(), "pdb")
    candidate = result["candidates"][0]
    assert candidate["match_type"] == "exact"
    assert candidate["query_coverage"] == 1.0
    assert candidate["target_coverage"] < 1.0
    assert result["automatic_selection_candidate_key"] == candidate["candidate_key"]


def test_short_exact_sequence_requires_explicit_confirmation():
    content = mmcif_fixture("ACGUACGUACGU").encode()
    result = map_rna_sequence_to_structure("ACGU", content, "mmcif")
    candidate = result["candidates"][0]
    assert candidate["match_type"] == "exact"
    assert candidate["requires_confirmation"] is True
    assert result["automatic_selection_candidate_key"] is None


def test_no_rna_chain_and_unmatchable_sequence_are_explicit():
    protein = mmcif_fixture("ACGU", polymer_type="polypeptide(L)").encode()
    no_rna = map_rna_sequence_to_structure("ACGUACGU", protein, "mmcif")
    assert no_rna["status"] == "no_rna_chains"
    assert no_rna["chains"] == []

    rna = mmcif_fixture("ACGUACGUACGU").encode()
    no_match = map_rna_sequence_to_structure("UUUUUUUUUUUU", rna, "mmcif")
    assert no_match["status"] == "unmatched"
    assert no_match["candidates"] == []


def test_parser_rejects_invalid_or_over_limit_query_and_bad_format():
    content = mmcif_fixture().encode()
    with pytest.raises(ValueError, match="无效字符"):
        map_rna_sequence_to_structure("ACGT", content, "mmcif")
    with pytest.raises(ValueError, match="10,000"):
        map_rna_sequence_to_structure("A" * 10_001, content, "mmcif")
    with pytest.raises(ValueError, match="仅支持"):
        extract_rna_chains(content, "xyz")


def test_real_1ehz_and_5det_mapping_when_local_validation_samples_are_available():
    root = Path("runtime-data/validation")
    paths = [root / "1EHZ.pdb", root / "1EHZ.cif", root / "5DET.pdb", root / "5DET.cif"]
    if not all(path.is_file() for path in paths):
        pytest.skip("本机阶段验证的 RCSB 样例位于 gitignored runtime-data/validation")
    pdb_chains, _ = extract_rna_chains(paths[0].read_bytes(), "pdb")
    cif_chains, _ = extract_rna_chains(paths[1].read_bytes(), "mmcif")
    assert pdb_chains[0].sequence == cif_chains[0].sequence
    assert len(pdb_chains[0].sequence) == 76
    assert any(residue.non_standard for residue in cif_chains[0].residues)
    for path, fmt in ((paths[0], "pdb"), (paths[1], "mmcif")):
        result = map_rna_sequence_to_structure(pdb_chains[0].sequence, path.read_bytes(), fmt)
        assert result["candidates"][0]["match_type"] == "exact"
        assert result["candidates"][0]["mapping"][0]["label_seq_id"] == (None if fmt == "pdb" else 1)
        assert result["candidates"][0]["mapping"][39]["auth_seq_id"] == "40"
        assert result["candidates"][0]["mapping"][39]["base"] == "C"
    pdb_real_map = map_rna_sequence_to_structure(pdb_chains[0].sequence, paths[0].read_bytes(), "pdb")["candidates"][0]
    cif_real_map = map_rna_sequence_to_structure(pdb_chains[0].sequence, paths[1].read_bytes(), "mmcif")["candidates"][0]
    assert [r["auth_seq_id"] for r in pdb_real_map["mapping"]] == [r["auth_seq_id"] for r in cif_real_map["mapping"]]
    assert [r["base"] for r in pdb_real_map["mapping"]] == [r["base"] for r in cif_real_map["mapping"]]
    p_chains, _ = extract_rna_chains(paths[2].read_bytes(), "pdb")
    c_chains, _ = extract_rna_chains(paths[3].read_bytes(), "mmcif")
    assert [chain.sequence for chain in p_chains] == [chain.sequence for chain in c_chains]
    assert [(chain.auth_asym_id, chain.sequence) for chain in p_chains] == [(chain.auth_asym_id, chain.sequence) for chain in c_chains]
    assert [(chain.auth_asym_id, chain.label_asym_id) for chain in c_chains] == [("Q", "C"), ("P", "D")]
