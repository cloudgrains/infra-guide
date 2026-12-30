# Packaging overview

How `infra-guide` is packaged. For installation, see the [README](README.md); for releases, see the [publishing guide](PUBLISH_GUIDE.md).

| What | Where |
|------|-------|
| Name, dependencies, and supported Python versions | `pyproject.toml` |
| Version | `pyproject.toml` and `infra_guide/__init__.py`, both updated by `scripts/release.py` |
| `infra-guide` command | `[project.scripts]` in `pyproject.toml`, which runs `infra_guide.cli:main` |
| Extra files in the source distribution | `MANIFEST.in` |
| Tests on every pull request | `.github/workflows/ci.yml` |
| Publishing to PyPI | `.github/workflows/publish.yml` |

## Try your local copy

From the repository folder:

```bash
pipx install --force .
infra-guide --version
```

`--force` replaces any version already installed with pipx. To go back to the published version:

```bash
pipx install --force infra-guide
```
