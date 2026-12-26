import json
from pathlib import Path
import pymupdf
import pytest
from vendorguard.parser import extract, iso_date, parse

ROOT = Path(__file__).parent / "fixtures/vendorguard_test_dataset"
DATA = json.loads((ROOT / "ground_truth.json").read_text())


@pytest.mark.parametrize("key", DATA["documents"])
def test_layout(key):
    spec = DATA["documents"][key]
    data = (ROOT / spec["path"]).read_bytes()
    doc = extract(data)
    assert doc.digest == spec["sha256"]
    if key == "VG-B-BANK":
        assert doc.error and not doc.fields.get("account_number")
        return
    assert not doc.error
    assert doc.fields == spec["expected_extraction"]
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        for field, value in doc.fields.items():
            if field == "document_type" or value is None:
                continue
            source = " ".join(pdf[doc.pages[field] - 1].get_text().split())
            assert doc.raw_values[field] in source
            assert doc.raw_values[field] in doc.quotes[field]


@pytest.mark.parametrize(
    "raw",
    [
        "2024-02-03",
        "03/02/2024",
        "03-02-2024",
        "03.feb.2024",
        "03.02.2024",
        "03-fEb-2024",
        "31/02/2024",
        "03/02/24",
    ],
)
def test_dates(raw):
    if raw in {"03.feb.2024", "31/02/2024", "03/02/24"}:
        with pytest.raises(ValueError):
            iso_date(raw)
    else:
        assert iso_date(raw) == "2024-02-03"


def test_annexure_conflict():
    data = (ROOT / DATA["documents"]["VG-B-GST"]["path"]).read_bytes()
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        assert len(pdf) == 2
        pdf[1].insert_text((40, 650), "Legal Name: Another Company")
        changed = extract(pdf.tobytes())
    assert changed.digest != extract(data).digest
    assert changed.error and changed.fields["legal_name"] is None


def test_simple_pan_layout():
    doc = parse(
        [
            "Name of Company\nExample Private Limited\nPAN: ABCCT1234A\nDate of Incorporation: 2019-10-12"
        ],
        "",
    )
    assert not doc.error and doc.fields["pan"] == "ABCCT1234A"
