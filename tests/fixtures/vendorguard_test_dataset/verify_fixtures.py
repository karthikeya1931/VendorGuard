"""Verify V2 fixture integrity, not application processing correctness."""
from pathlib import Path
import hashlib,json,re
from datetime import date
import fitz
ROOT=Path(__file__).resolve().parent
data=json.loads((ROOT/"ground_truth.json").read_text())
alphabet="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
def valid_gstin(v):
    if not re.fullmatch(r"36[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]",v):return False
    total=0; factor=2
    for ch in reversed(v[:-1]):
        val=alphabet.index(ch)*factor
        total+=val//36+val%36;factor=3-factor
    return alphabet[(-total)%36]==v[-1]
def normal(s):return re.sub(r"\s+"," ",str(s)).strip().casefold()
def date_variants(v):
    dt=date.fromisoformat(v)
    return [v]+[dt.strftime(f) for f in ("%d/%m/%Y","%d-%b-%Y","%d.%m.%Y","%d-%m-%Y")]
assert len(data["documents"])==len(list((ROOT/"documents").rglob("*.pdf")))==13
pages=0
for key,doc in data["documents"].items():
    p=ROOT/doc["path"]
    assert hashlib.sha256(p.read_bytes()).hexdigest()==doc["sha256"],key
    with fitz.open(p) as pdf:
        assert 1<=len(pdf)<=2
        pages+=len(pdf)
        for page in pdf:
            t=normal(page.get_text())
            assert "synthetic test data" in t and "test specimen - not valid" in t,key
        text=normal(" ".join(page.get_text() for page in pdf))
    for field,v in doc["expected_extraction"].items():
        if field=="document_type" or v is None:continue
        candidates=date_variants(v) if re.fullmatch(r"\d{4}-\d{2}-\d{2}",v) else [v]
        assert any(normal(x) in text for x in candidates),(key,field,v)
    if doc["expected_extraction"]["document_type"]=="gst_certificate":
        assert valid_gstin(doc["expected_extraction"]["gstin"]),key
cases={c["case_id"]:c for c in data["cases"]}
for cid,c in cases.items():
    form=c["form_input"]
    gst,pan,bank=[data["documents"][key]["expected_extraction"] for key in c["document_ids"]]
    assert valid_gstin(form["gstin"])
    assert gst["gstin"][2:12]==form["pan"]
    assert (pan["pan"]!=form["pan"])==(cid=="C1")
    assert bank["account_number"]==form["account_number"] and bank["ifsc"]==form["ifsc"]
assert cases["C1"]["document_ids"][0]==cases["C2"]["document_ids"][0]
assert cases["C1"]["document_ids"][2]==cases["C2"]["document_ids"][2]
assert cases["C1"]["document_ids"][1]!=cases["C2"]["document_ids"][1]
assert cases["A1"]["form_input"]["pan"]!=cases["D1"]["form_input"]["pan"]
for key in ("account_number","ifsc"):assert cases["A1"]["form_input"][key]==cases["D1"]["form_input"][key]
assert [cases[k]["expected_decision"] for k in data["execution_order"]]==["APPROVED","APPROVED","PENDING","APPROVED","PENDING"]
print(f"PASS: 13 PDFs ({pages} pages), 4 GSTIN checksums, field evidence, watermarks, hashes, 5 case contracts.")
