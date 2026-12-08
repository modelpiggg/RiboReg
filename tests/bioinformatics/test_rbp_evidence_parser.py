import gzip

import pytest

from riboreg_bioengine.rbp_evidence import parse_narrowpeak


def test_narrowpeak_parser_preserves_source_fields_and_bed_coordinates():
    data = ("chr1\t10\t25\tpeak-a\t500\t.\t3.2\t-1\t-1\t7\n"
            "chr2\t30\t45\tpeak-b\t1000\t-\t8.5\t10.1\t9.9\t0\n").encode()
    parsed = parse_narrowpeak(gzip.compress(data), accession="TEST")
    assert parsed[0].record_id == "TEST:1"
    assert (parsed[0].start, parsed[0].end, parsed[0].strand) == (10, 25, None)
    assert parsed[0].raw_fields[6:] == ("3.2", "-1", "-1", "7")
    assert parsed[1].strand == "-"


@pytest.mark.parametrize("line", [
    "chr1\t0\t0\tbad\t1\t+\t0\t0\t0\t0",
    "chr1\t-1\t10\tbad\t1\t+\t0\t0\t0\t0",
    "chr1\t1\t10\textra\t1\t+\t0\t0\t0\t0\textra",
    "chr1\t1\t10\tbad\t1\t?\t0\t0\t0\t0",
    "chr1\t1\t10\ttoo-few\t1",
])
def test_narrowpeak_rejects_invalid_records(line):
    with pytest.raises(ValueError):
        parse_narrowpeak((line + "\n").encode(), accession="TEST")


def test_narrowpeak_requires_records_and_enforces_limit():
    with pytest.raises(ValueError, match="没有可导入记录"):
        parse_narrowpeak(b"# empty\n", accession="TEST")
    data = b"chr1\t1\t2\tp\t1\t+\t0\t0\t0\t0\n"
    with pytest.raises(ValueError, match="超过上限"):
        parse_narrowpeak(data, accession="TEST", max_records=0)
