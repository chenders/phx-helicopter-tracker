#!/usr/bin/env python3
"""Prepare private credentials outside container-mounted backups; never deploy.

Dry run by default. --write creates a NEW bundle and refuses overwrite. Existing
PostgreSQL roles are unchanged. Private files stay under ignored .security-private/.
"""
from __future__ import annotations

import argparse
import os
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent


def prepare(output: Path, write: bool = False) -> None:
    # Inspect lexical path BEFORE resolve() removes symlink components.
    output = Path(os.path.abspath(output))
    private_root = ROOT / ".security-private"
    if output == private_root or not output.is_relative_to(private_root):
        raise ValueError(
            "Output must be inside the ignored .security-private directory"
        )
    for path in (output, *output.parents):
        if path.is_symlink():
            raise ValueError("Symlinked output paths are not allowed")
        if path == ROOT:
            break
    if output.exists():
        raise ValueError("Refusing to overwrite an existing credentials directory")
    if not write:
        print(
            "Dry run: would create a private credentials bundle. No values generated or written."
        )
        return
    old_umask = os.umask(0o077)
    staging = None
    try:
        output.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".preparing-", dir=output.parent))
        password = secrets.token_urlsafe(32)
        signing_key = secrets.token_urlsafe(48)
        basic_password = secrets.token_urlsafe(32)
        encoded = quote(password, safe="")
        hashed = subprocess.run(
            ["htpasswd", "-niB", "helos"],
            input=basic_password + "\n",
            text=True,
            capture_output=True,
            check=True,
        ).stdout
        if not hashed.startswith("helos:$2"):
            raise ValueError("Password hash helper returned unexpected format")
        (staging / "replacement-config.txt").write_text(
            "# NEW credentials: not deployed; existing DB roles unchanged.\n"
            f"POSTGRES_PASSWORD={password}\n"
            f"DOCKER_DATABASE_URL=postgresql://postgres:{encoded}@db:5432/phoenix_helicopters\n"
            f"DATABASE_URL=postgresql://postgres:{encoded}@localhost:5433/phoenix_helicopters\n"
            f"SECRET_KEY={signing_key}\n"
            f"BASIC_AUTH_PASSWORD={basic_password}\n"
        )
        (staging / "replacement.htpasswd").write_text(hashed)
        # mkdir provides an exclusive no-overwrite publication gate, including races.
        output.mkdir(mode=0o700)
        try:
            for item in staging.iterdir():
                item.chmod(0o600)
                item.rename(output / item.name)
        except BaseException:
            # Include KeyboardInterrupt/SystemExit during multi-file publication.
            # Only remove the destination this invocation exclusively created.
            shutil.rmtree(output)
            raise
        print(
            "Prepared private replacement credentials; no accounts, DB roles or services changed."
        )
    finally:
        if staging is not None:
            shutil.rmtree(staging)
        os.umask(old_umask)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / ".security-private/replacements"
    )
    parser.add_argument(
        "--write", action="store_true", help="Create a new private credential bundle"
    )
    args = parser.parse_args()
    try:
        prepare(args.output, args.write)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(
            1, f"Preparation failed ({type(exc).__name__}); nothing was deployed.\n"
        )


if __name__ == "__main__":
    main()
