"""
Shell completion scripts for infra-guide.

Outputs a completion script for the requested shell.  Users add one line
to their shell rc file to enable tab completion for all infra-guide
subcommands, flags, and theme names.
"""

import argparse
import re
from typing import Dict, List, Tuple

from infra_guide.preferences import THEMES

_SUBCOMMANDS = [
    "interactive",
    "status",
    "doctor",
    "guide",
    "history",
    "theme",
    "web",
    "validate",
    "drift",
    "state",
    "workspace",
    "fmt",
    "cicd",
    "output",
    "policy",
    "init",
    "plan",
    "apply",
    "destroy",
    "completion",
]

_THEME_NAMES = sorted(THEMES.keys())
_GUIDE_COMMANDS = ["init", "plan", "apply", "destroy"]


def _bash_script() -> str:
    subcommands = " ".join(_SUBCOMMANDS)
    themes = " ".join(_THEME_NAMES)
    guides = " ".join(_GUIDE_COMMANDS)
    return f"""\
# infra-guide bash completion
# Add this line to ~/.bashrc or ~/.bash_profile:
#   eval "$(infra-guide completion bash)"

_infra_guide_completion() {{
    local cur prev words cword
    _init_completion 2>/dev/null || {{
        COMPREPLY=()
        cur="${{COMP_WORDS[COMP_CWORD]}}"
        prev="${{COMP_WORDS[COMP_CWORD-1]}}"
    }}

    local subcommands="{subcommands}"
    local themes="{themes}"
    local guides="{guides}"

    if [[ ${{COMP_CWORD}} -eq 1 ]]; then
        COMPREPLY=( $(compgen -W "$subcommands" -- "$cur") )
        return 0
    fi

    case "${{COMP_WORDS[1]}}" in
        theme)
            case "$prev" in
                --set) COMPREPLY=( $(compgen -W "$themes" -- "$cur") ) ;;
                *) COMPREPLY=( $(compgen -W "--list --set" -- "$cur") ) ;;
            esac
            ;;
        guide)
            COMPREPLY=( $(compgen -W "$guides" -- "$cur") ) ;;
        doctor)
            COMPREPLY=( $(compgen -W "--with-drift" -- "$cur") ) ;;
        plan)
            COMPREPLY=( $(compgen -W "--out --detailed-exitcode --destroy-mode --refresh-only --no-refresh --var --var-file --target --parallelism" -- "$cur") ) ;;
        apply)
            COMPREPLY=( $(compgen -W "--plan-file --yes --no-refresh --var --var-file --target --parallelism" -- "$cur") ) ;;
        destroy)
            COMPREPLY=( $(compgen -W "--yes --no-refresh --var --var-file --target --parallelism" -- "$cur") ) ;;
        init)
            COMPREPLY=( $(compgen -W "--upgrade --reconfigure --migrate-state --backend-config --no-get" -- "$cur") ) ;;
        web)
            COMPREPLY=( $(compgen -W "--host --port --no-browser" -- "$cur") ) ;;
        state)
            COMPREPLY=( $(compgen -W "--list --tree --detail" -- "$cur") ) ;;
        workspace)
            COMPREPLY=( $(compgen -W "--list --select --create --delete" -- "$cur") ) ;;
        fmt)
            COMPREPLY=( $(compgen -W "--check --diff --no-recursive" -- "$cur") ) ;;
        completion)
            COMPREPLY=( $(compgen -W "bash zsh fish" -- "$cur") ) ;;
        history)
            COMPREPLY=( $(compgen -W "--favorites --clear" -- "$cur") ) ;;
        policy)
            COMPREPLY=( $(compgen -W "--plan-file" -- "$cur") ) ;;
        output)
            COMPREPLY=( $(compgen -W "--json --raw" -- "$cur") ) ;;
    esac
    return 0
}}

complete -F _infra_guide_completion infra-guide
"""


def _parsers() -> (
    Tuple[argparse.ArgumentParser, Dict[str, argparse.ArgumentParser], Dict[str, str]]
):
    """Return the main parser, its subcommand parsers, and their descriptions."""
    from infra_guide.cli import build_parser

    parser = build_parser()
    action = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    # argparse offers no public way to list its commands and options.
    descriptions = {item.dest: item.help or "" for item in action._choices_actions}
    return parser, dict(action.choices), descriptions


def _options(parser: argparse.ArgumentParser) -> List[argparse.Action]:
    return [action for action in parser._actions if action.option_strings]


def _positional_choices(parser: argparse.ArgumentParser) -> List[str]:
    """Return the allowed values of the first positional argument, if it has any."""
    for action in parser._actions:
        if not action.option_strings and action.choices:
            return [] if isinstance(action.choices, dict) else [str(c) for c in action.choices]
    return []


def _help(action: argparse.Action) -> str:
    return (action.help or "").replace("%(prog)s", "infra-guide")


def _zsh_quote(text: str) -> str:
    return "'" + text.replace("'", "'\\''") + "'"


def _zsh_specs(parser: argparse.ArgumentParser) -> List[str]:
    """Build _arguments specs for the options and choices of one parser."""
    specs = []
    for action in _options(parser):
        description = re.sub(r"([\\\[\]:])", r"\\\1", _help(action))
        repeat = "*" if isinstance(action, argparse._AppendAction) else ""
        for option in action.option_strings:
            if action.nargs == 0:
                specs.append(f"{repeat}{option}[{description}]")
                continue
            if action.choices:
                values = f"({' '.join(action.choices)})"
            elif action.dest == "cwd":
                values = "_files -/"
            elif action.metavar == "PATH":
                values = "_files"
            else:
                values = " "
            specs.append(
                f"{repeat}{option}=[{description}]:{action.metavar or action.dest}:{values}"
            )
    choices = _positional_choices(parser)
    if choices:
        specs.append(f"1:value:({' '.join(choices)})")
    return [_zsh_quote(spec) for spec in specs]


def _zsh_script() -> str:
    parser, commands, descriptions = _parsers()
    separator = " \\\n        "
    command_list = "\n        ".join(
        _zsh_quote(f"{name}:{descriptions.get(name, '')}") for name in commands
    )
    cases = "\n".join(
        f"        {name})\n            _arguments {separator.join(_zsh_specs(command))}\n            ;;"
        for name, command in commands.items()
    )
    return f"""\
#compdef infra-guide
# infra-guide zsh completion
# Add this line to ~/.zshrc:
#   eval "$(infra-guide completion zsh)"

_infra_guide() {{
    local curcontext="$curcontext" state line
    typeset -A opt_args
    local -a commands
    commands=(
        {command_list}
    )

    _arguments -C{separator}{separator.join(_zsh_specs(parser))}{separator}'1:command:->command'{separator}'*::argument:->arguments' && return 0

    if [[ $state == command ]]; then
        _describe -t commands 'infra-guide command' commands
        return
    fi

    case $words[1] in
{cases}
    esac
}}

if [[ $zsh_eval_context[-1] == loadautofunc ]]; then
    # Installed as a file in $fpath.
    _infra_guide "$@"
else
    # Loaded with eval or source.
    (( $+functions[compdef] )) || {{ autoload -Uz compinit && compinit }}
    compdef _infra_guide infra-guide
fi
"""


def _fish_quote(text: str) -> str:
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _fish_lines(parser: argparse.ArgumentParser, condition: str) -> List[str]:
    """Build complete commands for the options and choices of one parser."""
    prefix = f"complete -c infra-guide -n {_fish_quote(condition)}"
    lines = []
    for action in _options(parser):
        parts = [prefix]
        for option in action.option_strings:
            parts.append(f"-l {option[2:]}" if option.startswith("--") else f"-s {option[1:]}")
        if action.choices:
            parts.append(f"-x -a {_fish_quote(' '.join(action.choices))}")
        elif action.dest == "cwd":
            parts.append("-x -a '(__fish_complete_directories)'")
        elif action.metavar == "PATH":
            parts.append("-r -F")
        elif action.nargs != 0:
            parts.append("-x")
        parts.append(f"-d {_fish_quote(_help(action))}")
        lines.append(" ".join(parts))
    choices = _positional_choices(parser)
    if choices:
        lines.append(f"{prefix} -a {_fish_quote(' '.join(choices))}")
    return lines


def _fish_script() -> str:
    parser, commands, descriptions = _parsers()
    takes_value = " ".join(
        option
        for action in _options(parser)
        if action.nargs != 0
        for option in action.option_strings
    )
    needs_command = "not __infra_guide_command >/dev/null"
    lines = _fish_lines(parser, needs_command)
    for name in commands:
        lines.append(
            f"complete -c infra-guide -n {_fish_quote(needs_command)} "
            f"-a {name} -d {_fish_quote(descriptions.get(name, ''))}"
        )
    for name, command in commands.items():
        lines.extend(_fish_lines(command, f"contains -- {name} (__infra_guide_command)"))
    completions = "\n".join(lines)
    return f"""\
# infra-guide fish completion
# Add this line to ~/.config/fish/config.fish:
#   infra-guide completion fish | source

# Print the subcommand typed so far, skipping global options and their values.
function __infra_guide_command
    set -l tokens (commandline -opc)
    set -l skip 0
    for token in $tokens[2..-1]
        if test $skip -eq 1
            set skip 0
            continue
        end
        switch $token
            case {takes_value}
                set skip 1
            case '-*'
            case '*'
                echo $token
                return 0
        end
    end
    return 1
end

complete -c infra-guide -f
{completions}
"""


_SCRIPTS = {
    "bash": _bash_script,
    "zsh": _zsh_script,
    "fish": _fish_script,
}


def get_completion_script(shell: str) -> str:
    """Return the completion script for the requested shell."""
    fn = _SCRIPTS.get(shell)
    if fn is None:
        raise ValueError(f"Unsupported shell: {shell!r}. Choose from: bash, zsh, fish")
    return fn()
