#!/usr/bin/env python3
"""Bump, tag, and push a PyPI release for infra-guide.

Source of truth is the current local version in pyproject.toml. The same
value must already match infra_guide/__init__.py. The next version is
always current+1 for the chosen part (patch/minor/major) and is rejected
if that number already exists on PyPI or as a git tag.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PYPROJECT = os.path.join(ROOT, "pyproject.toml")
INIT_FILE = os.path.join(ROOT, "infra_guide", "__init__.py")
CHANGELOG = os.path.join(ROOT, "CHANGELOG.md")
PYPI_JSON = "https://pypi.org/pypi/infra-guide/json"
PACKAGE_NAME = "infra-guide"

PYPROJECT_VERSION_RE = re.compile(
    r'^(version\s*=\s*")(\d+\.\d+\.\d+)(")\s*$', re.MULTILINE
)
INIT_VERSION_RE = re.compile(
    r'^(__version__\s*=\s*")(\d+\.\d+\.\d+)(")\s*$', re.MULTILINE
)
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
TAG_RE = re.compile(r"^v(\d+\.\d+\.\d+)$")


class ReleaseError(Exception):
    """Abort the release with a clear message."""

    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


def parse_semver(version: str) -> Tuple[int, int, int]:
    match = SEMVER_RE.fullmatch(version)
    if not match:
        raise ReleaseError(
            "Version {0!r} is not X.Y.Z. Pre-releases are not supported.".format(version)
        )
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def bump_version(version: str, part: str) -> str:
    major, minor, patch = parse_semver(version)
    if part == "major":
        return "{0}.0.0".format(major + 1)
    if part == "minor":
        return "{0}.{1}.0".format(major, minor + 1)
    if part == "patch":
        return "{0}.{1}.{2}".format(major, minor, patch + 1)
    raise ReleaseError("Unknown bump part: {0}".format(part))


def version_tuple(version: str) -> Tuple[int, int, int]:
    return parse_semver(version)


def is_greater(left: str, right: str) -> bool:
    return version_tuple(left) > version_tuple(right)


def read_file(path: str) -> str:
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def write_file(path: str, contents: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(contents)


def extract_one(pattern: re.Pattern, text: str, path: str) -> str:
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise ReleaseError(
            "{0} must contain exactly one X.Y.Z version assignment, found {1}.".format(
                path, len(matches)
            )
        )
    return matches[0].group(2)


def replace_one(pattern: re.Pattern, text: str, new_version: str, path: str) -> str:
    extract_one(pattern, text, path)

    def _sub(match: re.Match) -> str:
        return "{0}{1}{2}".format(match.group(1), new_version, match.group(3))

    updated, count = pattern.subn(_sub, text, count=1)
    if count != 1:
        raise ReleaseError("Failed to update version in {0}.".format(path))
    return updated


def read_local_versions() -> Tuple[str, str]:
    pyproject_version = extract_one(PYPROJECT_VERSION_RE, read_file(PYPROJECT), PYPROJECT)
    init_version = extract_one(INIT_VERSION_RE, read_file(INIT_FILE), INIT_FILE)
    return pyproject_version, init_version


def require_local_sync() -> str:
    pyproject_version, init_version = read_local_versions()
    if pyproject_version != init_version:
        raise ReleaseError(
            "Version mismatch: pyproject.toml has {0} but infra_guide/__init__.py has {1}.".format(
                pyproject_version, init_version
            )
        )
    parse_semver(pyproject_version)
    return pyproject_version


def stamp_changelog(text: str, version: str, today: str) -> Tuple[str, bool]:
    marker = "## [Unreleased]"
    if marker not in text:
        return text, False

    pattern = re.compile(
        r"(## \[Unreleased\][^\n]*\n)(.*?)(\n---\s*\n)",
        re.DOTALL,
    )
    match = pattern.search(text)
    if not match:
        return text, False

    notes = match.group(2).strip("\n")
    if notes.strip():
        body = "\n{0}\n".format(notes)
    else:
        body = "\n"
    replacement = (
        "{unreleased}\n"
        "---\n\n"
        "## [{version}] — {today}\n"
        "{body}"
        "---\n"
    ).format(unreleased=match.group(1), version=version, today=today, body=body)
    return text[: match.start()] + replacement + text[match.end():], True


def git(args: Sequence[str], check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout).strip() or "git {0} failed".format(
            " ".join(args)
        )
        raise ReleaseError(detail)
    return result


def require_git_repo() -> None:
    result = git(["rev-parse", "--is-inside-work-tree"], check=False)
    if result.returncode != 0 or result.stdout.strip() != "true":
        raise ReleaseError("Not inside a git repository.")


def require_clean_worktree() -> None:
    status = git(["status", "--porcelain"]).stdout
    if status.strip():
        raise ReleaseError(
            "Working tree is dirty. Commit (or stash) your work first, then bump:\n{0}".format(
                status.rstrip()
            )
        )


def current_branch() -> str:
    branch = git(["branch", "--show-current"]).stdout.strip()
    if not branch:
        raise ReleaseError("Detached HEAD is not allowed for releases.")
    return branch


def local_tags() -> List[str]:
    output = git(["tag", "--list", "v*.*.*"]).stdout.splitlines()
    versions = []
    for tag in output:
        match = TAG_RE.fullmatch(tag.strip())
        if match:
            versions.append(match.group(1))
    return versions


def fetch_remote_tags() -> None:
    git(["fetch", "--tags", "--prune", "origin"])


def pypi_versions() -> Dict[str, object]:
    request = Request(PYPI_JSON, headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code == 404:
            return {"latest": None, "releases": []}
        raise ReleaseError("PyPI returned HTTP {0}.".format(error.code))
    except URLError as error:
        raise ReleaseError("Could not reach PyPI: {0}".format(error.reason))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ReleaseError("Could not parse PyPI JSON: {0}".format(error))

    releases = sorted(
        (name for name in payload.get("releases", {}) if SEMVER_RE.fullmatch(name)),
        key=version_tuple,
    )
    latest = payload.get("info", {}).get("version")
    if latest and not SEMVER_RE.fullmatch(str(latest)):
        latest = releases[-1] if releases else None
    return {"latest": latest, "releases": releases}


def require_next_available(
    current: str,
    nxt: str,
    tags: Iterable[str],
    pypi: Dict[str, object],
) -> None:
    if nxt == current:
        raise ReleaseError("Refusing to re-publish {0}.".format(current))
    if not is_greater(nxt, current):
        raise ReleaseError("Next version {0} is not greater than {1}.".format(nxt, current))

    tag_set = set(tags)
    if nxt in tag_set:
        raise ReleaseError(
            "Git tag v{0} already exists. That version was already cut.".format(nxt)
        )

    releases = set(pypi.get("releases") or [])
    latest = pypi.get("latest")
    if nxt in releases or nxt == latest:
        raise ReleaseError(
            "PyPI already has {0}. Refusing to skip or overwrite a published version.".format(
                nxt
            )
        )

    if latest and is_greater(str(latest), current):
        raise ReleaseError(
            "Local version {0} is behind PyPI {1}. Pull/sync before releasing.".format(
                current, latest
            )
        )

    if latest and is_greater(current, str(latest)):
        raise ReleaseError(
            "Local version {0} is already ahead of PyPI {1}. "
            "Tag and push this version instead of bumping again "
            "(that would skip numbers).".format(current, latest)
        )

    expected = bump_version(current, _part_from_delta(current, nxt))
    if expected != nxt:
        raise ReleaseError(
            "Internal error: computed {0} but expected sequential {1}.".format(nxt, expected)
        )


def _part_from_delta(current: str, nxt: str) -> str:
    cmaj, cmin, cpatch = version_tuple(current)
    nmaj, nmin, npatch = version_tuple(nxt)
    if nmaj == cmaj + 1 and nmin == 0 and npatch == 0:
        return "major"
    if nmaj == cmaj and nmin == cmin + 1 and npatch == 0:
        return "minor"
    if nmaj == cmaj and nmin == cmin and npatch == cpatch + 1:
        return "patch"
    raise ReleaseError(
        "Refusing non-sequential bump {0} -> {1}. Use patch, minor, or major.".format(
            current, nxt
        )
    )


def apply_version(new_version: str) -> List[str]:
    pyproject_text = replace_one(PYPROJECT_VERSION_RE, read_file(PYPROJECT), new_version, PYPROJECT)
    init_text = replace_one(INIT_VERSION_RE, read_file(INIT_FILE), new_version, INIT_FILE)
    write_file(PYPROJECT, pyproject_text)
    write_file(INIT_FILE, init_text)

    changed = [PYPROJECT, INIT_FILE]
    if os.path.exists(CHANGELOG):
        stamped, ok = stamp_changelog(read_file(CHANGELOG), new_version, date.today().isoformat())
        if ok:
            write_file(CHANGELOG, stamped)
            changed.append(CHANGELOG)

    written_py, written_init = read_local_versions()
    if written_py != new_version or written_init != new_version:
        raise ReleaseError("Post-write version verification failed.")
    return changed


def commit_and_tag(version: str, files: Sequence[str]) -> None:
    rel_files = [os.path.relpath(path, ROOT) for path in files]
    git(["add", "--", *rel_files])
    staged = git(["diff", "--cached", "--name-only"]).stdout.splitlines()
    if not staged:
        raise ReleaseError("Nothing staged for the release commit.")

    message = "chore: release v{0}".format(version)
    git(["commit", "-m", message])
    git(["tag", "-a", "v{0}".format(version), "-m", "v{0}".format(version)])

    tagged = git(["describe", "--exact-match", "--tags", "HEAD"]).stdout.strip()
    if tagged != "v{0}".format(version):
        raise ReleaseError("HEAD is tagged {0!r}, expected v{1}.".format(tagged, version))

    pyproject_version, init_version = read_local_versions()
    if pyproject_version != version or init_version != version:
        raise ReleaseError("Committed files do not match release version {0}.".format(version))


def show_status(current: str, pypi: Optional[Dict[str, object]], tags: Sequence[str]) -> None:
    latest_tag = max(tags, key=version_tuple) if tags else None
    latest_pypi = None if not pypi else pypi.get("latest")
    print("package:     {0}".format(PACKAGE_NAME))
    print("local:       {0}".format(current))
    print("git tags:    {0}".format(latest_tag or "(none)"))
    print("pypi:        {0}".format(latest_pypi or "(none)"))
    print("next patch:  {0}".format(bump_version(current, "patch")))
    print("next minor:  {0}".format(bump_version(current, "minor")))
    print("next major:  {0}".format(bump_version(current, "major")))


def run_check(expected_tag: Optional[str]) -> None:
    current = require_local_sync()
    if expected_tag:
        match = TAG_RE.fullmatch(expected_tag)
        if not match:
            raise ReleaseError("Tag {0!r} is not vX.Y.Z.".format(expected_tag))
        if match.group(1) != current:
            raise ReleaseError(
                "Tag {0} does not match package version {1}.".format(expected_tag, current)
            )
    print("ok: pyproject.toml and infra_guide/__init__.py both are {0}".format(current))
    if expected_tag:
        print("ok: git tag {0} matches".format(expected_tag))


def run_release(part: str, dry_run: bool, push: bool, skip_pypi: bool) -> None:
    require_git_repo()
    if not dry_run:
        require_clean_worktree()
    branch = current_branch()
    current = require_local_sync()
    nxt = bump_version(current, part)

    fetch_remote_tags()
    tags = local_tags()
    pypi = {"latest": None, "releases": []}
    if not skip_pypi:
        pypi = pypi_versions()
    require_next_available(current, nxt, tags, pypi)

    print("branch:  {0}".format(branch))
    print("current: {0}".format(current))
    print("next:    {0} ({1})".format(nxt, part))
    if pypi.get("latest"):
        print("pypi:    {0}".format(pypi["latest"]))
    if dry_run:
        print("dry-run: no files changed, no tag, no push")
        return

    sha_before = git(["rev-parse", "HEAD"]).stdout.strip()
    rel_files = [os.path.relpath(path, ROOT) for path in (PYPROJECT, INIT_FILE, CHANGELOG)]
    pushed = False
    try:
        changed = apply_version(nxt)
        commit_and_tag(nxt, changed)
        if push:
            git(["push", "origin", "HEAD"])
            pushed = True
            git(["push", "origin", "v{0}".format(nxt)])
    except Exception as error:
        if pushed:
            raise ReleaseError(
                "Commit was pushed but tagging/push of v{0} failed: {1}. "
                "Fix with: git push origin v{0}".format(nxt, error)
            )
        git(["tag", "-d", "v{0}".format(nxt)], check=False)
        head = git(["rev-parse", "HEAD"], check=False).stdout.strip()
        if head and head != sha_before:
            git(["reset", "--soft", sha_before], check=False)
        existing = [path for path in rel_files if os.path.exists(os.path.join(ROOT, path))]
        if existing:
            git(["restore", "--staged", "--worktree", "--"] + existing, check=False)
        if isinstance(error, ReleaseError):
            raise
        raise ReleaseError("Release failed: {0}".format(error))

    print("released v{0}".format(nxt))
    if push:
        print("pushed commit and tag v{0}; GitHub Actions will publish to PyPI".format(nxt))
    else:
        print(
            "tag is local only. Push with: git push origin HEAD && git push origin v{0}".format(
                nxt
            )
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Release infra-guide to PyPI via git tags")
    parser.add_argument(
        "part",
        nargs="?",
        choices=["patch", "minor", "major"],
        help="semver part to increment",
    )
    parser.add_argument("--show", action="store_true", help="print local / tag / PyPI versions")
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify version files (and optional tag)",
    )
    parser.add_argument("--tag", help="expected vX.Y.Z tag to verify with --check")
    parser.add_argument("--dry-run", action="store_true", help="compute the next version only")
    parser.add_argument("--no-push", action="store_true", help="commit and tag without pushing")
    parser.add_argument("--offline", action="store_true", help="skip the PyPI availability check")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.check:
            run_check(args.tag)
            return 0

        if args.show or args.part is None:
            current = require_local_sync()
            tags = local_tags()
            pypi = None if args.offline else pypi_versions()
            show_status(current, pypi, tags)
            if args.part is None:
                return 0

        run_release(
            part=args.part,
            dry_run=args.dry_run,
            push=not args.no_push,
            skip_pypi=args.offline,
        )
        return 0
    except ReleaseError as error:
        print("ERROR: {0}".format(error), file=sys.stderr)
        return getattr(error, "code", 2)


if __name__ == "__main__":
    sys.exit(main())
