import json

from infra_guide.cicd import CICDRunner


class CompletedProcessStub:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_run_command_accepts_detailed_exit_code_two(monkeypatch):
    def fake_run(*args, **kwargs):
        return CompletedProcessStub(returncode=2, stdout="changes", stderr="")

    monkeypatch.setattr("infra_guide.cicd.subprocess.run", fake_run)

    runner = CICDRunner("tofu")
    result = runner.run_command("plan", detailed_exitcode=True)

    assert result["success"] is True
    assert result["has_changes"] is True
    assert result["exit_code"] == 2


def _pipeline(monkeypatch, capsys, failing, **stub):
    def fake_run(cmd, **kwargs):
        return CompletedProcessStub(**stub) if cmd[1] == failing else CompletedProcessStub()

    monkeypatch.setattr("infra_guide.cicd.subprocess.run", fake_run)
    assert CICDRunner("tofu").run_full_pipeline() is False
    return capsys.readouterr().out


def test_pipeline_prints_why_init_or_plan_failed(monkeypatch, capsys):
    reason = "Error: no [/such] provider " + "x" * 200
    for step in ("init", "plan"):
        assert reason in _pipeline(monkeypatch, capsys, step, returncode=1, stderr=reason)


def test_pipeline_prints_validation_errors_and_unformatted_files(monkeypatch, capsys):
    location = {"filename": "main.tf", "start": {"line": 3}}
    diagnostics = [
        {"severity": "warning", "summary": "Ignored"},
        {"severity": "error", "summary": "Bad arg", "detail": "Not expected.", "range": location},
        {"severity": "error", "summary": "No location"},
    ]
    stdout = json.dumps({"diagnostics": diagnostics})
    out = _pipeline(monkeypatch, capsys, "validate", returncode=1, stdout=stdout)
    assert "main.tf:3: Bad arg\nNot expected.\nNo location" in out
    assert "Ignored" not in out

    out = _pipeline(monkeypatch, capsys, "validate", returncode=1, stderr="not json")
    assert "not json" in out
    assert "ugly.tf" in _pipeline(monkeypatch, capsys, "fmt", returncode=3, stdout="ugly.tf\n")
