"""Workflow, git-ignore and state-branch checks (local git remote, not GitHub)."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
git = shutil.which("git")


def run(*args, cwd):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout


def test_workflow():
    yaml = pytest.importorskip("yaml")
    wf = yaml.safe_load((ROOT / ".github/workflows/monitor.yml").read_text(encoding="utf-8"))
    assert wf["concurrency"]["cancel-in-progress"] is False
    assert wf[True]["schedule"][0]["cron"]
    steps = " ".join(str(s.get("run", "")) for s in wf["jobs"]["monitor"]["steps"])
    assert "state.sh restore" in steps and "state.sh save" in steps


@pytest.mark.skipif(not git, reason="git not installed")
def test_sensitive_files_ignored(tmp_path):
    shutil.copy(ROOT / ".gitignore", tmp_path)
    run("git", "init", "-q", cwd=tmp_path)
    bad = [".env", ".env.local", "SETUP.md", "SETUP_PRIVATE.md", "data/state.db", "x.log", "key.pem"]
    good = [".env.example", "storage/database.py", "notifications/telegram_bot.py"]
    for name in bad + good:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text("x")
    listed = run("git", "status", "--porcelain", "-uall", cwd=tmp_path)
    assert all(name in listed for name in good)
    assert not any(line[3:] in bad for line in listed.splitlines())


@pytest.mark.skipif(not git or not shutil.which("bash") or __import__("os").name == "nt",
                    reason="needs git and a Unix shell")
def test_state_branch_roundtrip(tmp_path):
    remote, work = tmp_path / "remote.git", tmp_path / "work"
    run("git", "init", "-q", "--bare", str(remote), cwd=tmp_path)
    run("git", "clone", "-q", str(remote), str(work), cwd=tmp_path)
    script, db = str(ROOT / "scripts/state.sh"), work / "data/state.db"
    assert "first run" in run("bash", script, "restore", cwd=work)
    for content in (b"one", b"two"):
        db.write_bytes(content)
        run("bash", script, "save", cwd=work)
    db.unlink()
    run("bash", script, "restore", cwd=work)
    assert db.read_bytes() == b"two"
    assert run("git", "--git-dir", str(remote), "rev-list", "--count", "monitor-state", cwd=work).strip() == "1"
