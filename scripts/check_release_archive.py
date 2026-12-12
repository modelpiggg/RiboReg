"""Reject local runtime and sensitive files from a generated source archive."""

from __future__ import annotations

import argparse
import re
import stat
import sys
import zipfile
from pathlib import PurePosixPath


FORBIDDEN_DIRS = {
    ".venv",
    ".venv311",
    ".venv-acceptance",
    "venv",
    "venvs",
    "site-packages",
    "node_modules",
    "runtime-data",
    ".secrets",
    "__pycache__",
    ".pytest_cache",
}
FORBIDDEN_SUFFIXES = {
    ".db",
    ".sqlite",
    ".sqlite3",
    ".sqlite-wal",
    ".sqlite-shm",
    ".sqlite3-wal",
    ".sqlite3-shm",
    ".db-wal",
    ".db-shm",
    ".db-journal",
    ".sqlite-journal",
    ".log",
    ".pem",
    ".key",
    ".p12",
    ".token",
    ".secret",
}
FORBIDDEN_NAMES = {"pyvenv.cfg", "id_rsa", "id_ed25519", "credentials.json"}
SEQUENCE_SUFFIXES = {".fasta", ".fa", ".fna", ".fastq", ".fq"}
ALLOWED_BIO_FIXTURES = {
    "apps/web/public/demo/rna-hairpin-demo.pdb",
    "examples/synthetic-rna.fasta",
}
PERSONAL_PATH_PATTERNS = (
    re.compile(r"[A-Za-z]:\\Users\\(?!runner(?:\\|\b)|Public(?:\\|\b))[^\\\s\"']+", re.I),
    re.compile(r"[A-Za-z]:\\Python\\Anaconda\\", re.I),
    re.compile(r"[A-Za-z]:\\医学人工智能导论\\", re.I),
)


def inspect_archive(path: str) -> list[str]:
    errors: list[str] = []
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        return [f"cannot open ZIP: {exc}"]

    with archive:
        infos = archive.infolist()
        names = [item.filename.replace("\\", "/") for item in infos]
        if len(names) != len(set(names)):
            errors.append("archive contains duplicate paths")
        for info, normalized in zip(infos, names, strict=True):
            candidate = PurePosixPath(normalized)
            if candidate.is_absolute() or ".." in candidate.parts:
                errors.append(f"unsafe archive path: {normalized}")
                continue
            parts = {part.casefold() for part in candidate.parts}
            if parts & FORBIDDEN_DIRS or any(part.startswith(".venv-") for part in parts):
                errors.append(f"runtime directory included: {normalized}")
            basename = candidate.name.casefold()
            if basename in FORBIDDEN_NAMES:
                errors.append(f"runtime or credential file included: {normalized}")
            suffixes = {suffix.casefold() for suffix in candidate.suffixes}
            if suffixes & FORBIDDEN_SUFFIXES:
                errors.append(f"runtime, secret, or database file included: {normalized}")
            if basename == ".env" or (basename.startswith(".env.") and basename != ".env.example"):
                errors.append(f"private environment file included: {normalized}")
            if basename.endswith((".exe", ".dll", ".pyd")) and ("python" in basename or "python" in normalized.casefold()):
                errors.append(f"bundled Python runtime included: {normalized}")
            source_relative = normalized
            # git archive HEAD emits paths at repository root, whereas GitHub
            # source ZIPs or test fixtures may wrap them in one root directory.
            prefixed_root = candidate.parts[0].casefold() if candidate.parts else ""
            if prefixed_root == "repo" or prefixed_root == "riboreg" or prefixed_root.startswith(("riboreg-", "modelpiggg-riboreg-")):
                source_relative_alt = "/".join(candidate.parts[1:])
            else:
                source_relative_alt = ""
            allowed_fixture = (source_relative in ALLOWED_BIO_FIXTURES or source_relative_alt in ALLOWED_BIO_FIXTURES)
            if suffixes & SEQUENCE_SUFFIXES and not allowed_fixture:
                errors.append(f"unapproved sequence/data file included: {normalized}")
            if candidate.suffix.casefold() == ".pdb" and not allowed_fixture:
                errors.append(f"unapproved PDB/data file included: {normalized}")
            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                errors.append(f"symbolic link included: {normalized}")

            if info.file_size and info.file_size <= 2_000_000 and candidate.suffix.casefold() in {
                ".md", ".txt", ".toml", ".yaml", ".yml", ".json", ".ps1", ".py", ".ts", ".tsx", ".js", ".mjs", ".ini", ".cfg"
            }:
                try:
                    text = archive.read(info).decode("utf-8", errors="ignore")
                except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
                    errors.append(f"cannot read text file {normalized}: {exc}")
                    continue
                for pattern in PERSONAL_PATH_PATTERNS:
                    if pattern.search(text):
                        errors.append(f"maintainer-local absolute path found in {normalized}")
                        break
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", help="generated source ZIP to inspect")
    args = parser.parse_args()
    errors = inspect_archive(args.archive)
    if errors:
        print("Release archive check: FAIL")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Release archive check: PASS (no prohibited runtime, database, credential, or maintainer-path entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
