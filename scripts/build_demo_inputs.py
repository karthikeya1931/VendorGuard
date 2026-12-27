"""Generate input-only demo convenience data. Never include expected answers."""

import json
from pathlib import Path


def build():
    root = Path(__file__).resolve().parents[1]
    source = root / "tests/fixtures/vendorguard_test_dataset"
    data = json.loads((source / "ground_truth.json").read_text())
    examples = []
    for case in data["cases"]:
        if case.get("previous_case_id"):
            continue
        form = case["form_input"]
        examples.append(
            {
                "label": form["legal_name"],
                "contact": {
                    k: form.get(k)
                    for k in (
                        "contact_person",
                        "email",
                        "phone_number",
                        "product_category",
                    )
                },
                "documents": [
                    data["documents"][key]["path"] for key in case["document_ids"]
                ],
            }
        )
    (root / "demo_inputs.json").write_text(json.dumps(examples, indent=2))
    print(
        f"Generated {len(examples)} input-only synthetic examples; no decision labels."
    )


if __name__ == "__main__":
    build()
