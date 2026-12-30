"""Tests for script-friendly output and literal square brackets."""

import json

import pytest

from infra_guide import cli
from infra_guide.drift_detector import DriftDetector
from infra_guide.state_explorer import StateExplorer
from infra_guide.ui import InfraGuideUI
from infra_guide.workspace_manager import WorkspaceManager

# The first looks like a style tag, the second like an unmatched closing tag.
TEXTS = ["zones=[a,b]", "path [/tmp/x] end", "x[red]y"]


@pytest.fixture()
def ui(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")
    return InfraGuideUI("tofu", "v1", no_color=True)


class _Runner:
    def __init__(self, stdout="", stderr="", exit_code=0):
        self.result = dict(
            stdout=stdout, stderr=stderr, exit_code=exit_code, success=exit_code == 0
        )

    def execute_capture(self, command, args):
        self.args = args
        return self.result

    def format_command(self, command, args):
        return " ".join(["tofu", command, *args])


def _output(ui, runner, *argv):
    return cli.run_output_command(cli.build_parser().parse_args(["output", *argv]), ui, runner)


def test_output_json_is_printed_exactly(ui, capsys):
    text = json.dumps({"x": {"value": "[red]" + "long " * 100}}) + "\n"
    assert _output(ui, _Runner(text), "--json") == 0
    assert capsys.readouterr().out == text


def test_output_raw_is_printed_exactly_without_newline(ui, capsys):
    runner = _Runner("[/a] b")
    assert _output(ui, runner, "x", "--raw") == 0
    assert runner.args == ["-raw", "x"]
    assert capsys.readouterr().out == "[/a] b"


def test_output_raw_error_goes_to_stderr(ui, capsys):
    assert _output(ui, _Runner(stderr="no output [/x]", exit_code=1), "x", "--raw") == 1
    assert tuple(capsys.readouterr()) == ("", "no output [/x]")


def test_plain_output_keeps_its_panel(ui, capsys):
    assert _output(ui, _Runner('x = "[a]"')) == 0
    out = capsys.readouterr().out
    assert "tofu output" in out and "[a]" in out and "┌" in out


@pytest.mark.parametrize("text", TEXTS)
def test_ui_shows_brackets_literally(ui, capsys, text):
    entry = {"label": text, "exit_code": 0, "created_at": "2026-01-01T00:00"}
    violation = {"severity": "high", "policy_name": "p", "resource": text}
    renders = [
        lambda: ui.show_error(text),
        lambda: ui.show_info(text),
        lambda: ui.show_success(text),
        lambda: ui.show_project_status({"cwd": text}),
        lambda: ui.show_history_center([entry], []),
        lambda: ui.show_history_center([], [entry]),
        lambda: ui.show_output_panel("x = 1", text),
        lambda: ui.show_policy_panel(
            {
                "success": True,
                "total_checks": 1,
                "violations": 1,
                "violation_details": [violation],
            }
        ),
    ]
    for render in renders:
        render()
        assert text in capsys.readouterr().out


@pytest.mark.parametrize("text", TEXTS)
def test_confirmation_shows_the_whole_command(ui, monkeypatch, capsys, text):
    monkeypatch.setattr("builtins.input", lambda *a: "n")
    assert ui.confirm_execution(text, risk_level="high") is False
    assert f"'{text}'" in capsys.readouterr().out


@pytest.mark.parametrize("text", TEXTS)
def test_other_reports_show_brackets_literally(monkeypatch, capsys, text):
    monkeypatch.setenv("COLUMNS", "200")
    explorer = StateExplorer("tofu")
    monkeypatch.setattr(explorer, "show_resource_detail", lambda address: None)
    monkeypatch.setattr(explorer, "list_resources", lambda: [{"address": text, "type": "t"}])
    manager = WorkspaceManager("tofu")
    monkeypatch.setattr(manager, "list_workspaces", lambda: {"success": False, "error": text})
    drift = {"success": True, "drift_detected": True, "drift_count": 1}
    drift["drifted_resources"] = [{"resource": {"addr": text}, "action": "update"}]
    detector = DriftDetector("tofu")

    for render in (
        lambda: explorer.show_resource_detail_panel(text),
        explorer.show_resources_list,
        explorer.show_resource_tree,
        manager.show_workspace_overview,
        lambda: detector.show_drift_report(drift),
        lambda: detector.show_drift_report({"success": False, "error": text}),
    ):
        render()
        assert text in capsys.readouterr().out


def test_trailing_backslash_is_not_doubled(ui, monkeypatch, capsys):
    text = "ends with \\"
    entry = {"label": text, "exit_code": 0}
    monkeypatch.setattr("builtins.input", lambda *a: "n")
    for render in (
        lambda: ui.show_error(text),
        lambda: ui.show_history_center([entry], [entry]),
        lambda: ui.confirm_execution(text),
    ):
        render()
        out = capsys.readouterr().out
        assert text in out and text + "\\" not in out
