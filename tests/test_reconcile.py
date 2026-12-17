import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reconcile import reconcile  # noqa: E402


def make_repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.email", "t@t.t"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.name", "t"], check=True)
    (tmp_path / "app.py").write_text("print('hi')\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qm", "init"], check=True)
    return tmp_path


def test_clean_change_within_budget(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "app.py").write_text("print('hello')\n")
    (repo / "test_app.py").write_text("def test_ok():\n    assert True\n")
    report = reconcile(repo, None, max_files=20, max_lines=800)
    assert report.verdict == "WITHIN-BUDGET"
    assert report.files_changed == 2


def test_secret_and_risky_path_need_eyes(tmp_path):
    repo = make_repo(tmp_path)
    (repo / ".env").write_text("KEY=1\n")
    (repo / "app.py").write_text("password = 'hunter2secret'\n")
    report = reconcile(repo, None, max_files=20, max_lines=800)
    assert report.verdict == "NEEDS-EYES"
    messages = " ".join(f.message for f in report.findings)
    assert "Risky path" in messages
    assert "Possible secret" in messages


def test_budget_exceeded(tmp_path):
    repo = make_repo(tmp_path)
    for i in range(5):
        (repo / f"f{i}.txt").write_text("x\n" * 50)
    report = reconcile(repo, None, max_files=3, max_lines=100)
    assert report.verdict == "NEEDS-EYES"
    assert any("budget exceeded" in f.message for f in report.findings)
