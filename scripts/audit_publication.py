"""Local publication audit. Reports locations/categories, never matched secrets.

Checks are heuristic, not a guarantee of absence. No network requests are made.
"""

import argparse
import json
from pathlib import Path
import re
import subprocess
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(
        ["git", "-c", "safe.directory=" + ROOT.as_posix(), *args], cwd=ROOT
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image")
    args = parser.parse_args()
    config = dotenv_values(ROOT / ".env", encoding="utf-8-sig", interpolate=False)
    secrets = [
        v
        for k, v in config.items()
        if v
        and len(v) >= 8
        and k
        in {"GROQ_API_KEY", "LLM_API_KEY", "SMTP_PASSWORD", "PROCUREMENT_ACCESS_CODE"}
    ]
    patterns = [
        rb"gsk_[A-Za-z0-9]{20,}",
        rb"gh[pousr]_[A-Za-z0-9]{20,}",
        rb"github_pat_[A-Za-z0-9_]{30,}",
        rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        rb'"resume_token"\s*:\s*"[A-Za-z0-9_-]{25,}"',
    ]
    findings = []

    def inspect(data, location):
        if any(re.search(p, data) for p in patterns):
            findings.append(
                {"location": location, "category": "credential/token signature"}
            )
        if any(v.encode() in data or v.encode("utf-16-le") in data for v in secrets):
            findings.append(
                {"location": location, "category": "configured private value"}
            )

    candidates = set(
        git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
        .decode()
        .split("\0")
    ) - {""}
    for name in candidates:
        path = ROOT / name
        if path.is_file():
            inspect(path.read_bytes(), "worktree:" + name)
            if (
                path.suffix.lower() in {".db", ".sqlite", ".sqlite3"}
                or path.name == ".env"
            ):
                findings.append(
                    {"location": name, "category": "private/runtime file included"}
                )
    objects = git("rev-list", "--objects", "--all").decode().splitlines()
    blobs = 0
    for entry in objects:
        oid, _, name = entry.partition(" ")
        if git("cat-file", "-t", oid).strip() == b"blob":
            blobs += 1
            inspect(git("cat-file", "blob", oid), "history:" + oid[:12] + ":" + name)
            if Path(name).name == ".env":
                findings.append(
                    {"location": "history:" + oid[:12], "category": "environment file"}
                )
    image_result = "not requested"
    if args.image:
        inspect(
            subprocess.check_output(["docker", "image", "inspect", args.image]),
            "image configuration",
        )
        inspect(
            subprocess.check_output(["docker", "history", "--no-trunc", args.image]),
            "image history",
        )
        code = """import json,sys,pathlib,os
values=json.load(sys.stdin)
bad=[]
for p in pathlib.Path('/app').rglob('*'):
 if p.is_file():
  if p.name in {'.env','secrets.toml'}: bad.append(str(p))
  data=p.read_bytes()
  if any(v.encode() in data for v in values): bad.append(str(p))
print(json.dumps({'unexpected_private_files_or_values':bad,'runtime_uid':os.getuid()}))
"""
        result = subprocess.check_output(
            [
                "docker",
                "run",
                "--rm",
                "-i",
                "--network",
                "none",
                args.image,
                "python",
                "-c",
                code,
            ],
            input=json.dumps(secrets).encode(),
        )
        image_result = json.loads(result)
        if image_result["unexpected_private_files_or_values"]:
            findings.append(
                {"location": "image filesystem", "category": "private file/value"}
            )
    print(
        json.dumps(
            {
                "candidate_files": len(candidates),
                "historical_blobs": blobs,
                "image": image_result,
                "findings": findings,
            },
            indent=2,
        )
    )
    if findings:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
