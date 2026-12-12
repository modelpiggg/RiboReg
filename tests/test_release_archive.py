from zipfile import ZipFile

from scripts.check_release_archive import inspect_archive


def test_release_archive_rejects_virtual_environment_and_private_paths(tmp_path):
    archive_path = tmp_path / "bad-source.zip"
    separator = chr(92)
    local_python_path = f"D:{separator}Python{separator}Anaconda{separator}envs{separator}riboreg"
    maintainer_path = f"D:{separator}医学人工智能导论{separator}RiboReg"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("repo/.venv/pyvenv.cfg", f"home = {local_python_path}")
        archive.writestr("repo/README.md", f"Maintainer path: {maintainer_path}")
        archive.writestr("repo/runtime-data/local/test.sqlite3", "not a database")
        archive.writestr("repo/uploads/private-sample.fasta", ">private\nACGU\n")

    errors = inspect_archive(str(archive_path))
    assert any("runtime directory included" in error for error in errors)
    assert any("runtime or credential file included" in error for error in errors)
    assert any("database file included" in error for error in errors)
    assert any("unapproved sequence/data file included" in error for error in errors)
    assert any("maintainer-local absolute path" in error for error in errors)


def test_release_archive_allows_explicit_synthetic_bio_fixtures(tmp_path):
    archive_path = tmp_path / "clean-source.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("repo/apps/web/public/demo/rna-hairpin-demo.pdb", "ATOM demo\n")
        archive.writestr("repo/examples/synthetic-rna.fasta", ">synthetic\nACGU\n")
        archive.writestr("repo/.env.example", "RIBOREG_DATABASE_PATH=runtime-data/local/riboreg.sqlite3\n")

    assert inspect_archive(str(archive_path)) == []


def test_release_archive_allows_unprefixed_git_archive_root(tmp_path):
    # git archive --format=zip HEAD uses repository-root paths, not repo/...
    archive_path = tmp_path / "git-archive.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("apps/web/public/demo/rna-hairpin-demo.pdb", "ATOM demo\n")
        archive.writestr("examples/synthetic-rna.fasta", ">synthetic\nACGU\n")
    assert inspect_archive(str(archive_path)) == []
