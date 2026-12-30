"""Tests for keeping variable values out of saved commands."""

import json
import os

import pytest

from infra_guide import cli
from infra_guide.preferences import PreferencesStore
from infra_guide.redaction import fill_hidden_values, has_hidden_values, redact_args
from infra_guide.runner import CommandRunner
from infra_guide.ui import InfraGuideUI

SECRET = "hunter2=x y"


@pytest.mark.parametrize(
    "args, expected",
    [
        (["-var", "pw=" + SECRET], ["-var", "pw=<hidden>"]),
        (["--var", "pw=" + SECRET], ["--var", "pw=<hidden>"]),
        (["-var=pw=" + SECRET], ["-var=pw=<hidden>"]),
        (["--var=pw=" + SECRET], ["--var=pw=<hidden>"]),
        (["-var", SECRET.replace("=", "")], ["-var", "<hidden>"]),
        (["-backend-config=secret_key=" + SECRET], ["-backend-config=secret_key=<hidden>"]),
        (["--backend-config", "secret_key=" + SECRET], ["--backend-config", "secret_key=<hidden>"]),
        (["-backend-config=env/dev.hcl"], ["-backend-config=env/dev.hcl"]),
        (["-var-file", "a.tfvars", "-out=p"], ["-var-file", "a.tfvars", "-out=p"]),
        (["-target", "a.b", "tfplan"], ["-target", "a.b", "tfplan"]),
    ],
)
def test_redact_args(args, expected):
    assert redact_args(args) == expected
    assert redact_args(expected) == expected


def test_fill_hidden_values_restores_every_form():
    args = ["-var", "a=1", "-var=b=2", "-backend-config=c=3", "-out=p"]
    values = {"a": "1", "b": "2", "c": "3"}
    assert has_hidden_values(redact_args(args))
    assert fill_hidden_values(redact_args(args), values.__getitem__) == args


@pytest.fixture()
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return PreferencesStore()


def test_saved_commands_never_contain_values(store):
    args = ["-var", "pw=" + SECRET, "-out=p"]
    label = CommandRunner("tofu").format_command("plan", args)
    store.record_execution("plan", args, label, "/tmp", 0)
    assert store.toggle_favorite("plan", args, label) is True

    text = store.path.read_text()
    assert "hunter2" not in text
    assert store.get_history()[0]["label"] == "tofu plan -var 'pw=<hidden>' -out=p"
    assert store.is_favorite("plan", args)
    assert store.toggle_favorite("plan", args, label) is False


def test_existing_file_is_cleaned_on_load(store):
    entry = {
        "key": "plan|-var|pw=hunter2",
        "command_name": "plan",
        "args": ["-var", "pw=hunter2"],
        "label": "tofu plan -var pw=hunter2",
        "exit_code": 0,
    }
    store.path.parent.mkdir(parents=True)
    store.path.write_text(
        json.dumps({"theme": "neon", "history": [entry], "favorites": [entry]})
    )

    reloaded = PreferencesStore()

    assert "hunter2" not in store.path.read_text()
    assert reloaded.get_theme_name() == "neon"
    assert reloaded.get_history()[0]["exit_code"] == 0
    assert reloaded.is_favorite("plan", ["-var", "pw=anything"])


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_preferences_file_is_private(store):
    store.path.parent.mkdir(parents=True)
    store.path.write_text("{}")
    store.path.chmod(0o664)
    store.clear_history()
    assert store.path.stat().st_mode & 0o777 == 0o600


class _Runner(CommandRunner):
    def __init__(self):
        super().__init__("tofu")
        self.calls = []

    def execute(self, command, additional_args=None):
        self.calls.append((command, additional_args))
        return 0


class _Inspector:
    def inspect(self, include_state=False):
        return {"cwd": "."}


def test_rerun_asks_for_values_and_keeps_them_off_screen(store, monkeypatch, capsys):
    store.record_execution("plan", ["-var", "pw=old"], "tofu plan -var pw=old", ".", 0)
    asked = []

    def _ask(prompt, **kwargs):
        asked.append((prompt, kwargs["password"]))
        return "hunter2"

    monkeypatch.setattr(cli.Prompt, "ask", _ask)
    runner = _Runner()
    ui = InfraGuideUI("tofu", "v1", no_color=True)
    cli.rerun_saved_entry(store.get_history()[0], ui, runner, _Inspector(), store, None)

    assert asked == [("[cyan]pw[/cyan]", True)]
    assert runner.calls == [("plan", ["-var", "pw=hunter2"])]
    assert "hunter2" not in capsys.readouterr().out
    assert "hunter2" not in store.path.read_text()


def test_placeholder_is_never_passed_to_the_tool(store):
    runner = _Runner()
    ui = InfraGuideUI("tofu", "v1", no_color=True)
    code = cli.execute_direct_command(
        "apply", ["-var", "pw=<hidden>"], ui, runner, _Inspector(), store, None
    )
    assert code == 2
    assert runner.calls == []
