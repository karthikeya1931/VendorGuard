"""Oracle-field business-rule evaluation ONLY. Never calls PDF/AI extraction."""

from contextlib import closing
from datetime import date
import json
from pathlib import Path
import runpy
from vendorguard import validators as current
from vendorguard.database import initialize, connect, now
from vendorguard.schemas import Document, Form
from vendorguard.parser import TYPES, required
from vendorguard.review import prefill, source_basis, adapt, cross_checks
from vendorguard.screening import screen
from vendorguard.reviewer import apply
from vendorguard.issues import derive, summary
from vendorguard.workflow import POLICY_VERSION
from evaluation.holdout import FIELD_MAP

REFERENCE_DATE = date(2026, 12, 28)


def ideal_documents(vendor):
    documents = []
    for spec in sorted(
        vendor["documents"], key=lambda d: TYPES.index(d["document_type"])
    ):
        kind = spec["document_type"]
        fields = {"document_type": kind}
        ambiguity = {}
        for key, truth in spec["fields"].items():
            mapped = (
                "account_holder_name"
                if key == "legal_name" and kind == TYPES[2]
                else FIELD_MAP.get(key, key)
            )
            value = truth.get("canonical_value")
            if (
                mapped
                in {"constitution_of_business", "registration_type", "account_type"}
                and value
            ):
                value = value.replace("_", " ")
            fields[mapped] = value
            if truth["status"] == "ambiguous":
                ambiguity[mapped] = "conflicting candidates"
        missing = [key for key in required(kind) if not fields.get(key)]
        for key in missing:
            ambiguity.setdefault(key, "missing")
        documents.append(
            Document(
                fields=fields,
                error="; ".join(f"{k}: {v}" for k, v in ambiguity.items()),
                ambiguity=ambiguity,
                failure_type="CONFLICT"
                if any(v == "conflicting candidates" for v in ambiguity.values())
                else "",
                classification=dict(zip(TYPES, ("GST", "PAN", "BANK")))[kind],
            )
        )
    return documents


def evaluate(vendors, path, policy, version):
    if path.exists():
        raise ValueError("Refuse existing policy-only database")
    initialize(path)
    results = []
    for vendor in vendors:
        docs = ideal_documents(vendor)
        wire = [d.model_dump() for d in docs]
        values, _ = prefill(wire)
        contact = vendor["contact"]
        raw = Form.model_validate(
            values
            | dict(
                contact_person=contact["contact_person"],
                email=contact["email"],
                phone_number=contact["mobile"].replace(" ", ""),
                product_category=contact["business_category"],
                correspondence_address=contact["correspondence_address"],
            )
        ).model_dump()
        normalize = policy["normalize"]
        rule = policy["rule"]
        form = {k: normalize(k, v) for k, v in raw.items()}
        normalized = [
            {k: normalize(k, v) for k, v in doc.fields.items()} for doc in docs
        ]
        checks = [policy["intake"](form)] + [
            policy["document_rule"](k, d) for k, d in zip(TYPES, docs)
        ]
        checks += (
            policy["structure"](form, normalized, REFERENCE_DATE)
            + policy["reconcile"](form, normalized)
            + cross_checks(normalized)
        )
        checks = adapt(checks, source_basis(raw, wire))
        checks.append(
            rule(
                "VENDOR_CONFIRMATION",
                "Confirmation",
                True,
                "Assumed confirmation for isolated policy-only evaluation",
            )
        )
        app = vendor["vendor_id"]
        snapshot = dict(
            form=raw, normalized=form, documents=wire, normalized_documents=normalized
        )
        with closing(connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            checks += screen(db, form, app, checks)
            checks, _, _, _ = apply(db, app, checks, snapshot, None)
            status = policy["decide"](checks)
            issues = derive(app, checks, snapshot)
            run_id = version + "-" + app
            stamp = now()
            db.execute(
                "INSERT INTO applications VALUES(?,?,?,?)", (app, stamp, 1, status)
            )
            db.execute(
                "INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    app,
                    1,
                    stamp,
                    stamp,
                    version,
                    "completed",
                    status,
                    json.dumps(snapshot),
                    json.dumps([r.model_dump() for r in checks]),
                    "POLICY ONLY: ideal oracle fields; no extraction run",
                ),
            )
            if status == "APPROVED":
                db.execute(
                    "INSERT INTO vendor_master VALUES(?,?,?,?,?,?,?)",
                    (
                        app,
                        run_id,
                        raw["legal_name"],
                        form["pan"],
                        form["gstin"],
                        form["account_number"],
                        form["ifsc"],
                    ),
                )
        results.append(
            dict(
                vendor_id=app,
                policy_version=version,
                actual_policy_only=status,
                failed_rules=[
                    r.model_dump()
                    for r in checks
                    if r.result not in {"PASS", "NOT_APPLICABLE"}
                ],
                issues=[i.model_dump() for i in issues],
                actions=summary(issues, status),
            )
        )
    with closing(connect(path)) as db:
        count = db.execute("SELECT count(*) FROM vendor_master").fetchone()[0]
    return dict(
        mode="POLICY_ONLY_ORACLE_FIELDS_NO_EXTRACTION",
        reference_date=str(REFERENCE_DATE),
        policy_version=version,
        approved_master_count=count,
        results=results,
    )


def main():
    output = Path("benchmark_results/policy-5-0-only")
    if output.exists():
        raise ValueError("Use a fresh output directory")
    output.mkdir(parents=True)
    ground = json.loads(
        Path("benchmarks/vendorguard_holdout_dataset/ground_truth.json").read_text()
    )
    vendors = sorted(ground["vendors"], key=lambda v: v["processing_order"])
    old = runpy.run_path(
        "docs/policy_archive/validators_decision_4_2.py.txt",
        run_name="vendorguard._archived_policy",
    )
    old_result = evaluate(vendors, output / "original.db", old, "decision-4.2")
    revised = evaluate(vendors, output / "revised.db", vars(current), POLICY_VERSION)
    (output / "original_policy_only.json").write_text(json.dumps(old_result, indent=2))
    (output / "revised_policy_only.json").write_text(json.dumps(revised, indent=2))
    print(
        "Original ideal-policy outcomes",
        [(r["vendor_id"], r["actual_policy_only"]) for r in old_result["results"]],
    )
    print(
        "Revised ideal-policy outcomes",
        [(r["vendor_id"], r["actual_policy_only"]) for r in revised["results"]],
    )
    print("Revised approved master count", revised["approved_master_count"])


if __name__ == "__main__":
    main()
