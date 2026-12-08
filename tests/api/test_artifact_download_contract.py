from urllib.parse import quote

from riboreg_api.main import _attachment_content_disposition
from riboreg_platform_core.application.artifact_service import _safe_artifact_filename


def test_artifact_filename_is_portable_across_windows_and_posix():
    assert _safe_artifact_filename("目录/验收 <样本> & 结构.txt") == "验收 _样本_ & 结构.txt"
    assert _safe_artifact_filename(r"..\..\CON.txt") == "_CON.txt"
    assert _safe_artifact_filename("   ...") == "artifact.bin"


def test_download_disposition_encodes_unicode_filename_without_exposing_path():
    filename = "结果 <样本>.md"
    header = _attachment_content_disposition(filename)

    assert header.startswith('attachment; filename="')
    assert f"filename*=UTF-8''{quote(filename.encode('utf-8'), safe='!#$&+-.^_`|~')}" in header
    assert "结果" not in header
    assert "<" not in header
    assert "\\" not in header


def test_download_disposition_sanitizes_ascii_fallback_delimiters():
    header = _attachment_content_disposition('report";secret=.md')
    assert 'filename="report__secret_.md"' in header
    assert "filename*=UTF-8''report%22%3Bsecret%3D.md" in header
