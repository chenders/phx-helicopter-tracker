"""Isolated security regressions: no application startup, database or network."""

import ast
import importlib.util
import logging
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def settings_class(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SECRET_KEY", "a9" * 32)
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/security_test")
    spec = importlib.util.spec_from_file_location(
        "isolated_settings", ROOT / "backend/app/core/config.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Settings


def test_secrets_required(settings_class, monkeypatch):
    monkeypatch.delenv("SECRET_KEY")
    monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(ValidationError):
        settings_class(_env_file=None)


@pytest.mark.parametrize(
    "value",
    [
        "",
        "short",
        "change_this_to_a_secure_random_string",
        "dev_secret_key_change_in_production",
    ],
)
def test_public_signing_defaults_rejected(settings_class, value):
    with pytest.raises(ValidationError) as caught:
        settings_class(SECRET_KEY=value, _env_file=None)
    assert "input_value" not in str(caught.value)


def test_optional_credentials_and_repr(settings_class):
    settings = settings_class(_env_file=None, BROADCASTIFY_PASSWORD="fixture-password")
    assert settings.BROADCASTIFY_USERNAME is None
    assert "fixture-password" not in repr(settings)
    assert settings.SECRET_KEY not in repr(settings)


def load_radio(monkeypatch, tmp_path, username=None, password=None):
    settings = SimpleNamespace(
        BROADCASTIFY_USERNAME=username, BROADCASTIFY_PASSWORD=password
    )
    fake_celery = SimpleNamespace(task=lambda **kwargs: lambda fn: fn)
    for name, values in {
        "app.workers.celery_app": {"celery_app": fake_celery},
        "app.db.database": {"SessionLocal": None},
        "app.core.config": {"settings": settings},
    }.items():
        mod = ModuleType(name)
        mod.__dict__.update(values)
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.chdir(tmp_path)
    spec = importlib.util.spec_from_file_location(
        "isolated_radio", ROOT / "backend/app/workers/radio_tasks.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "task_state", Mock())
    return module


@pytest.mark.parametrize(
    "username,password",
    [(None, None), ("fixture-user", None), (None, "fixture-password")],
)
def test_radio_missing_credentials_never_contacts_service(
    monkeypatch, tmp_path, username, password
):
    module = load_radio(monkeypatch, tmp_path, username, password)
    session = Mock()
    monkeypatch.setattr(module.requests, "Session", session)
    with pytest.raises(ValueError, match="credentials must be configured"):
        module.download_broadcastify_archives(None)
    session.assert_not_called()


def test_radio_uses_settings_without_logging_credentials(monkeypatch, tmp_path, caplog):
    module = load_radio(monkeypatch, tmp_path, "fixture-user", "fixture-password")
    session = Mock(headers={}, cookies={"session": "fixture"})
    session.post.return_value = SimpleNamespace(
        status_code=200, url="https://example.invalid/"
    )
    monkeypatch.setattr(module.requests, "Session", lambda: session)
    with caplog.at_level(logging.DEBUG):
        result = module.download_broadcastify_archives(None, max_downloads=0)
    assert result["status"] == "success"
    assert session.post.call_args.kwargs["data"]["password"] == "fixture-password"
    assert "fixture-user" not in caplog.text
    assert "fixture-password" not in caplog.text
    session.close.assert_called_once()


@pytest.mark.parametrize("dotenv_only", [False, True])
def test_alembic_offline_smoke_with_explicit_configuration(tmp_path, dotenv_only):
    environment = os.environ.copy()
    if dotenv_only:
        environment.pop("SECRET_KEY", None)
        environment.pop("DATABASE_URL", None)
        # Synthetic isolated dotenv; never read the developer's private file.
        (tmp_path / ".env").write_text(
            "SECRET_KEY="
            + "a9" * 32
            + "\nDATABASE_URL=postgresql://localhost/security_test\n"
        )
    else:
        environment.update(
            SECRET_KEY="a9" * 32, DATABASE_URL="postgresql://localhost/security_test"
        )
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from alembic.config import Config; from alembic import command; "
                f"c=Config({str(ROOT / 'backend/alembic.ini')!r}); "
                f"c.set_main_option('script_location', {str(ROOT / 'backend/alembic')!r}); "
                "command.upgrade(c, 'head', sql=True)"
            ),
        ],
        # No local dotenv access: isolate from private developer configuration.
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
    )
    assert (
        result.returncode == 0
    ), "Offline Alembic smoke failed; captured output withheld"
    assert "CREATE TABLE" in result.stdout


def test_completed_backend_template_loads(settings_class, tmp_path):
    template = (ROOT / "backend/.env.example").read_text()
    template = template.replace(
        "DATABASE_URL=", "DATABASE_URL=postgresql://localhost/security_test"
    )
    template = template.replace("SECRET_KEY=", "SECRET_KEY=" + "a9" * 32)
    path = tmp_path / "completed-template"
    path.write_text(template)
    settings = settings_class(_env_file=path)
    assert settings.PHOENIX_PD_AIRCRAFT == [
        "N621FB",
        "N622FB",
        "N623FB",
        "N624FB",
        "N625FB",
    ]


def test_analysis_rejects_blank_database_before_connection(monkeypatch):
    monkeypatch.setenv("TARGET_LAT", "0")
    monkeypatch.setenv("TARGET_LON", "0")
    monkeypatch.setenv("DATABASE_URL", " ")
    fake_db = ModuleType("psycopg2")
    connect = Mock(side_effect=AssertionError("must not connect"))
    fake_db.__dict__["connect"] = connect
    monkeypatch.setitem(sys.modules, "psycopg2", fake_db)
    spec = importlib.util.spec_from_file_location(
        "isolated_analysis", ROOT / "analyze_pre_entry_behavior.py"
    )
    assert spec is not None and spec.loader is not None
    with pytest.raises(ValueError, match="configured explicitly"):
        spec.loader.exec_module(importlib.util.module_from_spec(spec))
    connect.assert_not_called()


def test_no_literal_worker_password_or_login_payload_logging():
    tree = ast.parse((ROOT / "backend/app/workers/radio_tasks.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            assert not any(
                isinstance(t, ast.Name) and t.id == "BROADCASTIFY_PASSWORD"
                for t in node.targets
            )
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "logger"
        ):
            assert not any(
                isinstance(n, ast.Name) and n.id == "login_data" for n in ast.walk(node)
            )
