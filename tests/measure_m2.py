"""Local whole-workflow timing. Isolate cold starts and replay the same inputs."""

import json
import os
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from vendorguard.workflow import run


def measure():
    root = Path(__file__).parent / "fixtures/vendorguard_test_dataset"
    data = json.loads((root / "ground_truth.json").read_text())
    case = data["cases"][0]
    files = [
        (root / data["documents"][key]["path"]).read_bytes()
        for key in case["document_ids"]
    ]
    os.environ["LLM_ENABLED"] = "false"
    timings = {"cold": [], "warm": []}
    with TemporaryDirectory() as folder:
        for i in range(20):
            path = Path(folder) / f"{i}.db"
            os.environ["DB_PATH"] = str(path)
            for label in timings:
                start = perf_counter()
                result = run(case["form_input"], files, today=date(2026, 12, 26))
                timings[label].append((perf_counter() - start) * 1000)
                assert result.status == ("APPROVED" if label == "cold" else "PENDING")
            with closing(sqlite3.connect(path)) as db:
                rows = db.execute("select snapshot from runs order by rowid")
                docs = [json.loads(row[0])["documents"] for row in rows]
                assert [sum(d["cache_hit"] for d in batch) for batch in docs] == [0, 3]
                assert not any(d["llm_calls"] for batch in docs for d in batch)
                assert db.execute("select count(*) from vendor_master").fetchone() == (
                    1,
                )
    for label, samples in timings.items():
        print(
            f"{label} n=20 median={median(samples):.2f} ms nearest-rank P95={sorted(samples)[18]:.2f} ms"
        )


if __name__ == "__main__":
    measure()
