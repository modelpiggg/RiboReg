from datetime import datetime, timezone

import pytest

from scripts.fetch_encode_eclip import EXPECTED_MD5, validate_and_stage


def test_encode_staging_rejects_non_official_content_before_storage(monkeypatch):
    writes = []

    class Storage:
        def put(self, key, data):
            writes.append((key, data))

    monkeypatch.setattr("scripts.fetch_encode_eclip.LocalFilesystemStorage", Storage)
    with pytest.raises(ValueError, match="MD5 校验不匹配"):
        validate_and_stage(b"not the official ENCODE file", filename="ENCFF613UUR.bed.gz",
                           downloaded_at=datetime.now(timezone.utc))
    assert EXPECTED_MD5 == "287106917170417a4ec373fd68daac02"
    assert writes == []
