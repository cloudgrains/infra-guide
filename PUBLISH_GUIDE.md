# Publishing infra-guide to PyPI

Releases are published by GitHub Actions. You do not need `twine`, a `~/.pypirc` file, or a PyPI token.

## Release a new version

1. Merge your changes into `main` and check that CI passes there.
2. Add your changes under `## [Unreleased]` in `CHANGELOG.md`.
3. From a clean, up-to-date `main`, preview the release and then run it:

   ```bash
   npm run version               # show the local, tag, and PyPI versions
   npm run patch -- --dry-run    # preview; changes nothing
   npm run patch                 # or: npm run minor / npm run major
   ```

   Without npm, use `python3 scripts/release.py patch` (or `minor` / `major`).

The script updates the version in `pyproject.toml` and `infra_guide/__init__.py`, dates the changelog entry, commits, tags `vX.Y.Z`, and pushes. The tag starts the [publish workflow](.github/workflows/publish.yml), which runs the checks, builds the package, and uploads it.

This is the only supported way to release. Do not edit the version by hand, create the tag yourself, or upload with `twine`: the workflow stops if the tag and the package version differ.

## Check the release

```bash
gh run list --workflow publish.yml --limit 1
pipx run --no-cache --spec "infra-guide==X.Y.Z" infra-guide --version
```

PyPI's "latest version" can lag for a few minutes, so ask for the exact version at first.

## Build locally

To inspect the package without publishing it:

```bash
pipx run build
pipx run twine check dist/*
```

## How publishing is authorized

The workflow uses [Trusted Publishing](https://docs.pypi.org/trusted-publishers/): PyPI accepts uploads from this repository's `publish.yml` running in the `infra-guide` environment. If you rename the repository, the workflow file, or the environment, update the publisher in the project's PyPI settings too.

## If something goes wrong

- **The workflow failed before uploading:** fix the problem on `main` and release the next patch version.
- **PyPI rejects the upload because the file already exists:** a version can only be uploaded once. Release the next one.
- **A bad version was published:** yank it in the project's PyPI settings, then release a fix. Yanked versions stay available to anyone who pins them.
