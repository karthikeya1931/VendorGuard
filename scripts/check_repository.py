"""Candidate-file secret scan; only filenames/line numbers are reported."""

import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    result = subprocess.run(
        [
            "git",
            "-c",
            "safe.directory=" + ROOT.as_posix(),
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
        ],
        cwd=ROOT,
        capture_output=True,
        check=True,
    )
    findings = []
    patterns = [
        re.compile(r"gsk_[A-Za-z0-9]{20,}"),
        re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ]
    for name in set(result.stdout.decode().split("\0")):
        path = ROOT / name
        if (
            not name
            or not path.is_file()
            or path.suffix.lower()
            not in {
                ".py",
                ".md",
                ".json",
                ".yml",
                ".yaml",
                ".txt",
                ".toml",
                ".csv",
                ".example",
            }
        ):
            continue
        if name == ".env" or name.startswith(".env.") and name != ".env.example":
            findings.append(dict(file=name, line=0, reason="environment file included"))
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeError:
            continue
        for number, line in enumerate(lines, 1):
            if any(p.search(line) for p in patterns):
                findings.append(
                    dict(file=name, line=number, reason="credential signature")
                )
    print(json.dumps(dict(candidate_secret_findings=findings), indent=2))
    if findings:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
