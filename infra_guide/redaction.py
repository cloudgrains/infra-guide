"""
Hide values that may be secret before commands are saved to disk.
"""

from typing import Callable, List

HIDDEN = "<hidden>"
VALUE_FLAGS = ("-var", "-backend-config")


def redact_args(args: List[str]) -> List[str]:
    """
    Replace variable and backend values with a placeholder, keeping their names.

    Every value is hidden, because infra-guide cannot tell which are secret.
    """
    redacted = []
    expect_value = ""
    for arg in args:
        if expect_value:
            redacted.append(_redact_pair(expect_value, arg))
            expect_value = ""
            continue

        name, separator, value = arg.partition("=")
        # Terraform and OpenTofu accept both -flag and --flag.
        flag = "-" + name.lstrip("-") if name.startswith("-") else name
        if flag not in VALUE_FLAGS:
            redacted.append(arg)
        elif separator:
            redacted.append(f"{name}={_redact_pair(flag, value)}")
        else:
            redacted.append(arg)
            expect_value = flag
    return redacted


def _redact_pair(flag: str, pair: str) -> str:
    name, separator, _ = pair.partition("=")
    if separator:
        return f"{name}={HIDDEN}"
    # Without "=", -backend-config is a file path and -var is malformed.
    return pair if flag == "-backend-config" else HIDDEN


def has_hidden_values(args: List[str]) -> bool:
    """Return True when saved arguments need their hidden values entered again."""
    return any(arg == HIDDEN or arg.endswith(f"={HIDDEN}") for arg in args)


def fill_hidden_values(args: List[str], ask: Callable[[str], str]) -> List[str]:
    """Replace each placeholder with the value returned by ask(name)."""
    filled = []
    for arg in args:
        if has_hidden_values([arg]):
            prefix = arg[: -len(HIDDEN)]
            name = prefix.rstrip("=").split("=")[-1] or "value"
            arg = prefix + ask(name)
        filled.append(arg)
    return filled
