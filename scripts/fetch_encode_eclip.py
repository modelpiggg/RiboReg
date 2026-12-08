"""Fetch or validate/stage the released ENCODE eCLIP peak file."""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from riboreg_bioengine.rbp_evidence import parse_narrowpeak
from riboreg_platform_core.infrastructure.models import LocalFilesystemStorage

ACCESSION = "ENCFF613UUR"
URL = f"https://www.encodeproject.org/files/{ACCESSION}/@@download/{ACCESSION}.bed.gz"
EXPECTED_MD5 = "287106917170417a4ec373fd68daac02"
MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024
DEFAULT_LOCAL_FILE = Path("runtime-data/incoming/ENCFF613UUR.bed.gz")


def validate_and_stage(data: bytes, *, filename: str, downloaded_at: datetime) -> dict[str, object]:
    if not data or len(data) > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"拒绝空文件或超过 {MAX_DOWNLOAD_BYTES} bytes 的响应。")
    md5 = hashlib.md5(data, usedforsecurity=False).hexdigest()
    if md5 != EXPECTED_MD5:
        raise ValueError(f"ENCODE MD5 校验不匹配：期望 {EXPECTED_MD5}，实际 {md5}。")
    records = parse_narrowpeak(data, accession=ACCESSION)
    sha256 = hashlib.sha256(data).hexdigest()
    storage = LocalFilesystemStorage()
    storage.put(f"public-rbp/{ACCESSION}.bed.gz", data)
    manifest = {
        "accession": ACCESSION,
        "experiment_accession": "ENCSR381VNR",
        "source_url": f"https://www.encodeproject.org/files/{ACCESSION}/",
        "original_filename": filename,
        "source_md5": md5,
        "sha256": sha256,
        "bytes": len(data),
        "record_count_validated": len(records),
        "downloaded_at": downloaded_at.isoformat(),
        "validated_at": datetime.now(timezone.utc).isoformat(),
        "status": "released",
        "format": "bed narrowPeak (10 columns)",
        "assembly": "GRCh38",
        "coordinate_system": "BED 0-based half-open",
    }
    storage.put(f"public-rbp/{ACCESSION}.manifest.json", json.dumps(manifest, ensure_ascii=False).encode("utf-8"))
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--local-file", type=Path, default=None,
        help=f"校验并暂存本地官方文件；默认约定路径为 {DEFAULT_LOCAL_FILE.as_posix()}。",
    )
    args = parser.parse_args()
    local_path = args.local_file or (DEFAULT_LOCAL_FILE if DEFAULT_LOCAL_FILE.is_file() else None)
    if local_path is not None:
        if not local_path.is_file():
            raise SystemExit(f"本地文件不存在：{local_path}")
        stat = local_path.stat()
        downloaded_at = datetime.fromtimestamp(stat.st_mtime, timezone.utc)
        try:
            manifest = validate_and_stage(local_path.read_bytes(), filename=local_path.name, downloaded_at=downloaded_at)
        except (OSError, ValueError) as exc:
            raise SystemExit(f"本地 ENCODE 文件校验失败；未登记供导入：{exc}") from exc
        print("官方 MD5、narrowPeak 格式及记录解析校验通过；已复制到本地 Storage Adapter。")
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
        print("下一步：在 RBP 实验证据页提交导入任务，或调用 POST /api/v1/rbp/datasets/ENCFF613UUR/import。")
        return

    request = urllib.request.Request(URL, headers={"Accept": "application/octet-stream", "User-Agent": "RiboReg/0.1 public-data-import"})
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            data = response.read(MAX_DOWNLOAD_BYTES + 1)
    except Exception as exc:
        raise SystemExit(f"获取 ENCODE 文件失败；未写入数据：{type(exc).__name__}: {exc}。可从官方页面下载后使用 --local-file 校验。") from exc
    try:
        manifest = validate_and_stage(data, filename=f"{ACCESSION}.bed.gz", downloaded_at=datetime.now(timezone.utc))
    except ValueError as exc:
        raise SystemExit(f"下载文件校验失败；未登记供导入：{exc}") from exc
    print("官方 MD5、narrowPeak 格式及记录解析校验通过；已复制到本地 Storage Adapter。")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    print("来源：https://www.encodeproject.org/files/ENCFF613UUR/；实验：ENCSR381VNR。")


if __name__ == "__main__":
    main()
