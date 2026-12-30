"""Tests for shell completion scripts."""

import shutil
import subprocess

import pytest

from infra_guide import cli
from infra_guide.completion import _parsers, get_completion_script


def test_bash_script_contains_complete_command():
    script = get_completion_script("bash")
    assert "complete -F _infra_guide_completion infra-guide" in script


def test_bash_script_contains_all_subcommands():
    script = get_completion_script("bash")
    for cmd in ("init", "plan", "apply", "destroy", "doctor", "completion"):
        assert cmd in script


def test_zsh_script_has_compdef():
    script = get_completion_script("zsh")
    assert "#compdef infra-guide" in script


def test_fish_script_has_complete_commands():
    script = get_completion_script("fish")
    assert "complete -c infra-guide" in script


def test_fish_script_lists_completion_shells():
    script = get_completion_script("fish")
    assert "bash zsh fish" in script


def test_all_shells_return_strings():
    for shell in ("bash", "zsh", "fish"):
        result = get_completion_script(shell)
        assert isinstance(result, str)
        assert len(result) > 100


def test_unsupported_shell_raises_value_error():
    with pytest.raises(ValueError, match="Unsupported shell"):
        get_completion_script("powershell")


def test_bash_includes_theme_names():
    from infra_guide.preferences import THEMES

    script = get_completion_script("bash")
    for theme in THEMES:
        assert theme in script


@pytest.mark.parametrize("shell", ["zsh", "fish"])
def test_generated_scripts_cover_every_command_and_option(shell):
    script = get_completion_script(shell)
    parser, commands, _ = _parsers()
    for name, command in commands.items():
        assert f"contains -- {name} (" in script if shell == "fish" else f"        {name})" in script
        for action in command._actions + parser._actions:
            for option in action.option_strings:
                if option.startswith("--"):
                    assert (f"-l {option[2:]} " if shell == "fish" else option) in script


def test_zsh_script_registers_when_evaluated():
    script = get_completion_script("zsh")
    assert "compdef _infra_guide infra-guide" in script
    assert script.startswith("#compdef infra-guide\n")


def test_fish_script_does_not_replace_builtin_helpers():
    script = get_completion_script("fish")
    functions = [line.split()[1] for line in script.splitlines() if line.startswith("function ")]
    assert functions == ["__infra_guide_command"]


@pytest.mark.parametrize("shell", ["bash", "zsh", "fish"])
def test_scripts_have_valid_syntax(shell, tmp_path):
    # Run the resolved path: on Windows a bare "bash" can start the WSL launcher.
    executable = shutil.which(shell)
    if executable is None:
        pytest.skip(f"{shell} is not installed")
    path = tmp_path / "script"
    path.write_bytes(get_completion_script(shell).encode("utf-8"))
    result = subprocess.run([executable, "-n", str(path)], capture_output=True, text=True)
    assert (result.returncode, result.stderr) == (0, "")


def test_completion_works_without_an_iac_tool(monkeypatch, capsys):
    monkeypatch.setattr(cli.ToolDetector, "detect", staticmethod(lambda: None))
    assert cli.main(["completion", "zsh"]) == 0
    assert capsys.readouterr().out == get_completion_script("zsh")
