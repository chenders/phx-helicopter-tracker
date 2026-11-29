"""Credential preparation/gate tests use only temporary synthetic fixtures."""

import importlib.util
import os
import stat
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_tool(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_bootstrap_dry_run_generates_nothing(tmp_path, monkeypatch):
    module = load_tool("security_bootstrap")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(
        module.secrets,
        "token_urlsafe",
        Mock(side_effect=AssertionError("must not generate")),
    )
    output = tmp_path / ".security-private/new"
    module.prepare(output)
    assert not output.exists()


def test_bootstrap_private_and_refuses_overwrite(tmp_path, monkeypatch, capsys):
    module = load_tool("security_bootstrap")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module.secrets, "token_urlsafe", lambda size: "synthetic-value")
    runner = Mock(return_value=SimpleNamespace(stdout="helos:$2y$synthetic-hash\n"))
    monkeypatch.setattr(module.subprocess, "run", runner)
    output = tmp_path / ".security-private/new"
    module.prepare(output, True)
    assert stat.S_IMODE(output.stat().st_mode) == 0o700
    assert all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in output.iterdir())
    assert "synthetic-value" not in capsys.readouterr().out
    assert "synthetic-value" not in str(runner.call_args.args)
    with pytest.raises(ValueError, match="overwrite"):
        module.prepare(output, True)


def test_bootstrap_rejects_mounted_backup_tree(tmp_path, monkeypatch):
    module = load_tool("security_bootstrap")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="security-private"):
        module.prepare(tmp_path / "backups/new", True)


def test_bootstrap_failed_helper_can_retry(tmp_path, monkeypatch):
    module = load_tool("security_bootstrap")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    runner = Mock(side_effect=FileNotFoundError)
    monkeypatch.setattr(module.subprocess, "run", runner)
    output = tmp_path / ".security-private/new"
    with pytest.raises(FileNotFoundError):
        module.prepare(output, True)
    assert not output.exists()
    assert list(output.parent.iterdir()) == []
    runner.side_effect = None
    runner.return_value = SimpleNamespace(stdout="helos:$2y$synthetic-hash\n")
    module.prepare(output, True)
    assert output.exists()


def test_bootstrap_rejects_in_tree_symlink(tmp_path, monkeypatch):
    module = load_tool("security_bootstrap")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    private = tmp_path / ".security-private"
    (private / "real").mkdir(parents=True)
    (private / "link").symlink_to(private / "real", target_is_directory=True)
    with pytest.raises(ValueError, match="Symlinked"):
        module.prepare(private / "link/new", True)


def test_gate_requires_detector(tmp_path, monkeypatch):
    module = load_tool("check_secrets")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module.shutil, "which", lambda name: None)
    assert module.main() == 2


def mock_snapshot(module, monkeypatch, rel, data):
    monkeypatch.setattr(module.shutil, "which", lambda name: "/synthetic/gitleaks")
    monkeypatch.setattr(
        module, "collect_blobs", lambda source: [(rel, "100644", "synthetic-oid")]
    )
    monkeypatch.setattr(module.subprocess, "check_output", lambda *a, **kw: data)
    runner = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(module.subprocess, "run", runner)
    return runner


def test_gate_redacts_custom_findings(monkeypatch, capsys):
    module = load_tool("check_secrets")
    runner = mock_snapshot(
        module,
        monkeypatch,
        "README.md",
        ("https://" + "fixture:" + "fixture-password@" + "example.invalid").encode(),
    )
    assert module.main() == 1
    output = capsys.readouterr().out
    assert "password-bearing HTTP URL" in output
    assert "fixture-password" not in output
    assert "--redact" in runner.call_args.args[0]


def test_gate_redacts_malformed_python(monkeypatch, capsys):
    module = load_tool("check_secrets")
    mock_snapshot(
        module,
        monkeypatch,
        "backend/app/broken.py",
        b'PASSWORD = "sensitive-output" +\n',
    )
    assert module.main() == 1
    output = capsys.readouterr().out
    assert "Python parse failed" in output
    assert "sensitive-output" not in output


def test_gate_never_dumps_detector_output(monkeypatch, capsys):
    module = load_tool("check_secrets")
    monkeypatch.setattr(module.shutil, "which", lambda name: "/synthetic/gitleaks")
    monkeypatch.setattr(module, "collect_blobs", lambda source: [])
    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(
            returncode=1, stdout="sensitive-output", stderr="sensitive-output"
        ),
    )
    assert module.main() == 1
    assert "sensitive-output" not in capsys.readouterr().out


@pytest.mark.parametrize("source", ["index", "checkout"])
def test_gate_fails_closed_on_snapshot_collision(monkeypatch, capsys, source):
    module = load_tool("check_secrets")
    mock_snapshot(module, monkeypatch, "case.py", b"synthetic")
    monkeypatch.setattr(
        module,
        "collect_blobs",
        lambda selected: [("Case.py", "100644", "one"), ("case.py", "100644", "two")],
    )
    original_open = Path.open
    seen = set()

    def case_insensitive_open(path, mode="r", *args, **kwargs):
        if mode == "xb":
            key = str(path).casefold()
            if key in seen:
                raise FileExistsError("synthetic collision")
            seen.add(key)
        return original_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", case_insensitive_open)
    assert module.main(source) == 2
    assert "failed to read complete Git snapshot" in capsys.readouterr().out


def test_gate_checks_python_encoding_declarations(monkeypatch, capsys):
    module = load_tool("check_secrets")
    data = b'# coding: latin-1\nPASSWORD = "synthetic-' + bytes([233]) + b'"\n'
    with pytest.raises(UnicodeDecodeError):
        data.decode("utf-8")
    mock_snapshot(module, monkeypatch, "backend/app/encoded.py", data)
    assert module.main() == 1
    assert "literal credential assignment" in capsys.readouterr().out


def test_bootstrap_interrupt_rolls_back_destination(tmp_path, monkeypatch):
    module = load_tool("security_bootstrap")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(stdout="helos:$2y$synthetic-hash\n"),
    )
    original_rename = Path.rename
    calls = []

    def interrupted_rename(path, destination):
        calls.append(path)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return original_rename(path, destination)

    monkeypatch.setattr(Path, "rename", interrupted_rename)
    output = tmp_path / ".security-private/new"
    with pytest.raises(KeyboardInterrupt):
        module.prepare(output, True)
    assert not output.exists()
    assert list(output.parent.iterdir()) == []


@pytest.fixture
def isolated_git(tmp_path, monkeypatch):
    # Shared by EVERY real-Git test, including scanner child processes.
    # Exclude developer Git config, signing, hooks and inherited repository routing.
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    hooks = tmp_path / "empty-hooks"
    hooks.mkdir()

    def git(*args, **kwargs):
        return (
            subprocess.check_output(
                [
                    "git",
                    "-c",
                    "commit.gpgsign=false",
                    "-c",
                    f"core.hooksPath={hooks}",
                    *args,
                ],
                cwd=tmp_path,
                **kwargs,
            )
            .decode()
            .strip()
        )

    git("init", "-q")
    return git


@pytest.mark.parametrize("source_mode", ["index", "checkout"])
def test_gate_ignores_git_replacement_refs(
    tmp_path, monkeypatch, source_mode, isolated_git
):
    module = load_tool("check_secrets")
    git = isolated_git
    source = tmp_path / "example.md"
    source.write_text("https://" + "fixture:" + "fixture-password@" + "example.invalid")
    git("add", "example.md")
    git(
        "-c",
        "user.name=Synthetic",
        "-c",
        "user.email=synthetic@example.invalid",
        "commit",
        "-qm",
        "synthetic",
    )
    original_blob = git("rev-parse", "HEAD:example.md")
    clean_blob = git("hash-object", "-w", "--stdin", input=b"clean replacement")
    git("replace", original_blob, clean_blob)
    assert git("cat-file", "blob", original_blob) == "clean replacement"
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module.shutil, "which", lambda name: "/synthetic/gitleaks")
    original_run = module.subprocess.run
    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda cmd, **kwargs: SimpleNamespace(returncode=0)
        if cmd[0] == "gitleaks"
        else original_run(cmd, **kwargs),
    )
    assert module.main(source_mode) == 1


@pytest.mark.parametrize("delete", [False, True])
def test_gate_checks_index_not_unstaged_worktree(
    tmp_path, monkeypatch, delete, isolated_git
):
    module = load_tool("check_secrets")
    source = tmp_path / "example.md"
    source.write_text("https://" + "fixture:" + "fixture-password@" + "example.invalid")
    isolated_git("add", "example.md")
    if delete:
        source.unlink()
    else:
        source.write_text("clean unstaged replacement")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module.shutil, "which", lambda name: "/synthetic/gitleaks")
    original_run = module.subprocess.run
    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda cmd, **kwargs: SimpleNamespace(returncode=0)
        if cmd[0] == "gitleaks"
        else original_run(cmd, **kwargs),
    )
    assert module.main() == 1
