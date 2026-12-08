def predict_mfe(sequence: str, *, temperature_c: float = 37.0) -> dict[str, object]:
    try:
        import RNA
    except ImportError as exc:
        raise RuntimeError("ViennaRNA Python bindings are unavailable in this environment.") from exc
    normalized = "".join(sequence.split()).upper()
    if not normalized or any(base not in "ACGU" for base in normalized):
        raise ValueError("ViennaRNA P0 预测仅接受非空 A/C/G/U 序列。")
    md = RNA.md()
    md.temperature = temperature_c
    fold_compound = RNA.fold_compound(normalized, md)
    structure, energy = fold_compound.mfe()
    return {
        "sequence": normalized,
        "dot_bracket": structure,
        "mfe_kcal_mol": float(energy),
        "temperature_c": temperature_c,
        "engine": "ViennaRNA",
        "version": RNA.__version__,
    }
