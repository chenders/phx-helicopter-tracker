#!/usr/bin/env python3
"""Redacted local secret gate. Default scans exact index blobs, not worktree bytes.

Stage deliverables by name before running. --source checkout scans HEAD for CI
or pre-push commit verification. No repository contents are uploaded. Historical
revocation remains a separate task.
"""
from __future__ import annotations

import argparse
import ast
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def collect_blobs(source: str) -> list[tuple[str, str, str]]:
    if source == "index":
        command = ["git", "--no-replace-objects", "ls-files", "--stage", "-z"]
    else:
        command = ["git", "--no-replace-objects", "ls-tree", "-r", "-z", "HEAD"]
    entries = []
    for entry in subprocess.check_output(command, cwd=ROOT).split(b"\0"):
        if not entry:
            continue
        header, raw_path = entry.split(b"\t", 1)
        parts = header.decode("ascii").split()
        mode, oid = (parts[0], parts[1] if source == "index" else parts[2])
        if source == "index" and parts[2] != "0":
            raise ValueError("Unmerged index")
        entries.append((raw_path.decode("utf-8"), mode, oid))
    return entries


def main(source: str = "index") -> int:
    if not shutil.which("gitleaks"):
        print("Secret gate requires gitleaks; scan not performed.")
        return 2
    findings: list[str] = []
    try:
        files = collect_blobs(source)
        with tempfile.TemporaryDirectory(prefix="phx-secret-gate-") as temp:
            snapshot = Path(temp)
            for rel, mode, oid in files:
                # Escape paths in diagnostics so newlines cannot impersonate output.
                label = repr(rel)
                path = Path(rel)
                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or mode not in ("100644", "100755")
                ):
                    findings.append(f"{label}: unsupported entry; inspect explicitly")
                    continue
                data = subprocess.check_output(
                    ["git", "--no-replace-objects", "cat-file", "blob", oid], cwd=ROOT
                )
                target = snapshot / path
                target.parent.mkdir(parents=True, exist_ok=True)
                # Exclusive creation prevents case-folding/normalization collisions
                # from silently replacing a previously materialized Git blob.
                with target.open("xb") as output:
                    output.write(data)
                for line_no, line in enumerate(data.splitlines(), 1):
                    if re.search(rb"https?://[^\s/:]+:[^\s/@]+@", line):
                        findings.append(f"{label}:{line_no}: password-bearing HTTP URL")
                if rel.startswith("backend/app/") and rel.endswith(".py"):
                    try:
                        # Python honors PEP 263 encoding declarations in byte source.
                        tree = ast.parse(data)
                    except SyntaxError as exc:
                        findings.append(
                            f"{label}:{exc.lineno}: Python parse failed; scan incomplete"
                        )
                        continue
                    for node in ast.walk(tree):
                        if isinstance(node, ast.Assign):
                            names = [
                                t.id for t in node.targets if isinstance(t, ast.Name)
                            ]
                        elif isinstance(node, ast.AnnAssign) and isinstance(
                            node.target, ast.Name
                        ):
                            names = [node.target.id]
                        else:
                            continue
                        if (
                            isinstance(node.value, ast.Constant)
                            and isinstance(node.value.value, str)
                            and node.value.value
                            and any("PASSWORD" in n or "SECRET_KEY" in n for n in names)
                        ):
                            findings.append(
                                f"{label}:{node.lineno}: literal credential assignment"
                            )
            result = subprocess.run(
                ["gitleaks", "dir", "--redact", "--no-banner", str(snapshot)],
                capture_output=True,
                text=True,
            )
            if result.returncode:
                print(
                    f"Gitleaks failed or found matches (exit {result.returncode}); values withheld."
                )
            for item in findings:
                print(item)
            if result.returncode or findings:
                return 1
    except (OSError, ValueError, subprocess.CalledProcessError):
        # No traceback: parser/subprocess errors may contain sensitive source text.
        print("Secret gate failed to read complete Git snapshot; details withheld.")
        return 2
    print(f"Secret gate passed ({source}); history/provider revocation not verified.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("index", "checkout"), default="index")
    raise SystemExit(main(parser.parse_args().source))
