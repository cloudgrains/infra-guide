"""Tests for the PyPI release bumper."""

import importlib.util
import os

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(ROOT, "scripts", "release.py")


def load_release():
    spec = importlib.util.spec_from_file_location("infra_guide_release", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


release = load_release()


def test_bump_patch_minor_major_are_sequential():
    assert release.bump_version("0.9.0", "patch") == "0.9.1"
    assert release.bump_version("0.9.9", "patch") == "0.9.10"
    assert release.bump_version("0.9.1", "minor") == "0.10.0"
    assert release.bump_version("0.9.1", "major") == "1.0.0"


def test_rejects_non_semver():
    with pytest.raises(release.ReleaseError):
        release.parse_semver("0.9")
    with pytest.raises(release.ReleaseError):
        release.parse_semver("0.9.0rc1")


def test_real_package_files_are_in_sync():
    pyproject, init = release.read_local_versions()
    assert pyproject == init
    release.parse_semver(pyproject)


def test_check_passes_on_repo():
    assert release.main(["--check"]) == 0


def test_next_version_rejected_if_already_on_pypi():
    with pytest.raises(release.ReleaseError, match="already has"):
        release.require_next_available(
            current="0.9.0",
            nxt="0.9.1",
            tags=["0.9.0"],
            pypi={"latest": "0.9.1", "releases": ["0.9.0", "0.9.1"]},
        )


def test_next_version_rejected_if_tag_exists():
    with pytest.raises(release.ReleaseError, match="already exists"):
        release.require_next_available(
            current="0.9.0",
            nxt="0.9.1",
            tags=["0.9.0", "0.9.1"],
            pypi={"latest": "0.9.0", "releases": ["0.9.0"]},
        )


def test_local_behind_pypi_is_rejected():
    with pytest.raises(release.ReleaseError, match="behind PyPI"):
        release.require_next_available(
            current="0.8.0",
            nxt="0.8.1",
            tags=["0.8.0"],
            pypi={"latest": "0.9.0", "releases": ["0.8.0", "0.9.0"]},
        )


def test_local_ahead_of_pypi_refuses_second_bump():
    with pytest.raises(release.ReleaseError, match="already ahead"):
        release.require_next_available(
            current="0.9.1",
            nxt="0.9.2",
            tags=["0.9.0"],
            pypi={"latest": "0.9.0", "releases": ["0.9.0"]},
        )


def test_sequential_patch_from_matching_pypi_is_allowed():
    release.require_next_available(
        current="0.9.0",
        nxt="0.9.1",
        tags=["0.9.0"],
        pypi={"latest": "0.9.0", "releases": ["0.9.0"]},
    )


def test_stamp_changelog_moves_unreleased_notes():
    original = (
        "## [Unreleased]\n"
        "\n"
        "### Changed\n"
        "- something\n"
        "\n"
        "---\n"
        "\n"
        "## [0.9.0] — 2026-07-02\n"
    )
    updated, ok = release.stamp_changelog(original, "0.9.1", "2026-09-12")
    assert ok is True
    assert "## [0.9.1] — 2026-09-12" in updated
    assert "### Changed\n- something" in updated
    assert updated.index("## [Unreleased]") < updated.index("## [0.9.1]")
    assert updated.index("## [0.9.1]") < updated.index("## [0.9.0]")


def test_replace_version_updates_exactly_one_assignment(tmp_path):
    text = 'name = "infra-guide"\nversion = "0.9.0"\n'
    updated = release.replace_one(release.PYPROJECT_VERSION_RE, text, "0.9.1", "pyproject.toml")
    assert 'version = "0.9.1"' in updated
    assert 'version = "0.9.0"' not in updated
