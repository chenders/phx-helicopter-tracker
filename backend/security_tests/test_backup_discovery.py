"""Backup discovery uses deployment identity without application configuration."""

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "scenario",
    [
        "none",
        "ambiguous",
        "valid",
        "wrong-directory",
        "oneoff-only",
        "valid-and-oneoff",
        "short-id",
    ],
)
@pytest.mark.parametrize("relative", [False, True])
def test_backup_discovery_identity_and_relative_path(tmp_path, scenario, relative):
    project = tmp_path / "project"
    project.mkdir()
    binary = tmp_path / "bin"
    binary.mkdir()
    calls = tmp_path / "calls"
    docker = binary / "docker"
    docker.write_text(
        "#!/usr/bin/env python3\nimport json, os, sys\n"
        "args=sys.argv[1:]\n"
        'with open(os.environ["CALLS"], "a") as out: out.write(json.dumps(args)+"\\n")\n'
        'if args[0] != "ps": sys.exit(1)\n'
        'filters=[args[i+1][6:] for i,a in enumerate(args) if a == "--filter"]\n'
        'scenario=os.environ["SCENARIO"]\n'
        'base={"com.docker.compose.service":"db", "com.docker.compose.oneoff":"False", '
        '"com.docker.compose.project.working_dir":os.environ["EXPECTED_PROJECT"]}\n'
        "records=[]\n"
        'if scenario in ("valid","ambiguous","valid-and-oneoff"): records.append(("a"*64,base.copy()))\n'
        'if scenario == "ambiguous": records.append(("b"*64,base.copy()))\n'
        'if scenario == "wrong-directory": records.append(("b"*64,dict(base, **{"com.docker.compose.project.working_dir":"/wrong"})))\n'
        'if scenario in ("oneoff-only","valid-and-oneoff"): records.append(("b"*64,dict(base, **{"com.docker.compose.oneoff":"True"})))\n'
        'if scenario == "short-id": records.append(("abc123",base.copy()))\n'
        "for ident, labels in records:\n"
        ' if all(labels.get(f.split("=",1)[0]) == f.split("=",1)[1] for f in filters): print(ident)\n'
    )
    docker.chmod(0o700)
    env = os.environ.copy()
    for key in (
        "DOCKER_DATABASE_URL",
        "SECRET_KEY",
        "VITE_CESIUM_API_KEY",
        "COMPOSE_PROJECT_NAME",
    ):
        env.pop(key, None)
    (tmp_path / "cdpath/project").mkdir(parents=True)
    env.update(
        CDPATH=str(tmp_path / "cdpath"),
        PROJECT_DIR="project" if relative else str(project),
        PATH=str(binary) + os.pathsep + env["PATH"],
        CALLS=str(calls),
        SCENARIO=scenario,
        EXPECTED_PROJECT=str(project.resolve()),
    )
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/backup_database.sh")],
        cwd=tmp_path,
        env=env,
        capture_output=True,
    )
    assert result.returncode == 1  # mocked pg_isready never accepts a connection
    commands = [json.loads(line) for line in calls.read_text().splitlines()]
    assert "compose" not in commands[0]
    assert "--no-trunc" in commands[0]
    assert (
        "label=com.docker.compose.project.working_dir=" + str(project.resolve())
        in commands[0]
    )
    assert "label=com.docker.compose.oneoff=False" in commands[0]
    assert len(commands) == (2 if scenario in ("valid", "valid-and-oneoff") else 1)
    assert (project / "backups/backup.log").exists()
    assert not (project / "project").exists()
    assert not list((project / "backups").glob("*.partial"))
