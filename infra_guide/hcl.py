"""
Minimal HCL scanning, enough to find blocks and attributes reliably.

Comments, string contents, and heredocs are ignored, so text that only looks
like configuration is never mistaken for it.
"""

import re
from typing import List, Set, Tuple

_HEREDOC_RE = re.compile(r"<<-?([\w-]+)[ \t]*\r?\n")
_ATTRIBUTE_RE = re.compile(r"^[ \t]*([\w-]+)[ \t]*=(?![=>])", re.MULTILINE)


def find_blocks(text: str, block_type: str) -> List[Tuple[str, str]]:
    """Return (first label, body) for each top-level block of one type."""
    masked = _mask(text)
    depths = _depths(masked)
    pattern = re.compile(
        rf'^[ \t]*{re.escape(block_type)}\b((?:[ \t]*(?:"[^"\n]*"|[\w-]+))*)[ \t]*\{{',
        re.MULTILINE,
    )
    blocks = []
    for match in pattern.finditer(masked):
        if depths[match.start()] != 0:
            continue
        start = match.end()
        end = next((i for i in range(start, len(masked)) if depths[i + 1] == 0), len(masked))
        # Labels are blank in the masked text, so read them from the original.
        label_start, label_end = match.span(1)
        labels = re.findall(r'"([^"]*)"|([\w-]+)', text[label_start:label_end])
        label = next((quoted or bare for quoted, bare in labels), "")
        blocks.append((label, text[start:end]))
    return blocks


def attribute_names(text: str) -> Set[str]:
    """Return the names of attributes set at the top level of a body or file."""
    masked = _mask(text)
    depths = _depths(masked)
    return {
        match.group(1) for match in _ATTRIBUTE_RE.finditer(masked) if depths[match.start(1)] == 0
    }


def has_remote_backend(text: str) -> bool:
    """Return True when a terraform block configures a backend or cloud block."""
    return any(
        find_blocks(body, "backend") or find_blocks(body, "cloud")
        for _, body in find_blocks(text, "terraform")
    )


def _depths(masked: str) -> List[int]:
    """Return the bracket nesting depth before each character, and at the end."""
    depths = [0]
    for char in masked:
        change = 1 if char in "{[(" else -1 if char in "}])" else 0
        depths.append(max(0, depths[-1] + change))
    return depths


def _mask(text: str) -> str:
    """Blank out comments and string contents without moving anything."""
    output = list(text)
    position = 0
    while position < len(text):
        end = position
        if text[position] == "#" or text.startswith("//", position):
            end = _find(text, "\n", position)
        elif text.startswith("/*", position):
            end = _find(text, "*/", position + 2) + 2
        elif text[position] == '"':
            # Keep the quotes so labels can still be recognised.
            end = _string_end(text, position + 1)
            _blank(output, position + 1, end)
            position = end + 1
            continue
        else:
            heredoc = _HEREDOC_RE.match(text, position)
            if heredoc:
                closing = re.compile(rf"^[ \t]*{re.escape(heredoc.group(1))}[ \t]*\r?$", re.M)
                found = closing.search(text, heredoc.end())
                end = found.end() if found else len(text)
        if end > position:
            _blank(output, position, end)
            position = end
        else:
            position += 1
    return "".join(output)


def _string_end(text: str, position: int) -> int:
    """Return the index of the closing quote, skipping ${...} and %{...} parts."""
    while position < len(text):
        if text[position] == "\\":
            position += 2
        elif text.startswith(("$${", "%%{"), position):
            position += 3
        elif text.startswith(("${", "%{"), position):
            position = _template_end(text, position + 2)
        elif text[position] == '"':
            return position
        else:
            position += 1
    return len(text)


def _template_end(text: str, position: int) -> int:
    depth = 1
    while position < len(text) and depth:
        if text[position] == '"':
            position = _string_end(text, position + 1)
        elif text[position] == "{":
            depth += 1
        elif text[position] == "}":
            depth -= 1
        position += 1
    return position


def _find(text: str, needle: str, start: int) -> int:
    found = text.find(needle, start)
    return len(text) if found < 0 else found


def _blank(output: List[str], start: int, end: int) -> None:
    for index in range(start, min(end, len(output))):
        if output[index] != "\n":
            output[index] = " "
