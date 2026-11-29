"""Validate completed deployment templates without secrets or a Docker daemon."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_worker_completed_template(tmp_path):
    compose = "docker-compose.yml"
    if not shutil.which("docker"):
        pytest.skip("Docker CLI required; daemon is not needed")
    template = (ROOT / "transcription-worker/.env.example").read_text()
    values = dict(
        POSTGRES_PASSWORD="synthetic-password",
        DOCKER_DATABASE_URL="postgresql://postgres:synthetic-password@db:5432/phoenix_helicopters",
        DATABASE_URL="postgresql://postgres:synthetic-password@remote.invalid:5433/phoenix_helicopters",
        REDIS_URL="redis://remote.invalid:6380",
        SECRET_KEY="a9" * 32,
    )
    for key, value in values.items():
        template = template.replace(key + "=\n", key + "=" + value + "\n")
    env_file = tmp_path / "completed-template"
    env_file.write_text(template)
    environment = {
        key: value
        for key, value in os.environ.items()
        if key not in values and not key.startswith("COMPOSE_")
    }
    result = subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            str(env_file),
            "-f",
            str(ROOT / "transcription-worker" / compose),
            "config",
            "--quiet",
        ],
        env=environment,
        capture_output=True,
    )
    assert result.returncode == 0, "Completed Compose template failed; output withheld"


@pytest.mark.parametrize("supplied", [False, True])
def test_production_build_does_not_mask_dotenv(tmp_path, supplied):
    dockerfile = (ROOT / "frontend/Dockerfile.prod").read_text()
    command = dockerfile.split("RUN if ", 1)[1].split("\n\n", 1)[0]
    command = "if " + command.replace("\\\n", "\n")
    command = command.replace(
        "npm run build",
        'python3 -c \'import os; assert (os.getenv("VITE_GOOGLE_MAPS_API_KEY") == "synthetic" if os.getenv("EXPECTED") == "yes" else "VITE_GOOGLE_MAPS_API_KEY" not in os.environ)\'',
    )
    env = os.environ.copy()
    for key in (
        "VITE_GOOGLE_MAPS_API_KEY",
        "VITE_GOOGLE_TILES_API_KEY",
        "VITE_CESIUM_API_KEY",
    ):
        env[key] = "synthetic" if supplied else ""
    env["EXPECTED"] = "yes" if supplied else "no"
    subprocess.run(
        ["sh", "-c", command], cwd=tmp_path, env=env, check=True, capture_output=True
    )
