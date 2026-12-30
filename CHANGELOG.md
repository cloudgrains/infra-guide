# Changelog

All notable changes to infra-guide are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
Versions follow [Semantic Versioning](https://semver.org/).

---

## [Unreleased]

---

## [0.9.11] — 2026-12-30

### Fixed
- The default `hacker` theme shows secondary text and borders in a readable green instead of a very dark one
- `infra-guide web` no longer cuts off its right column in narrower windows, and fits phone screens
---
## [0.9.10] — 2026-12-30

### Fixed
- Ctrl+D and Ctrl+C at a prompt exit cleanly instead of showing a Python traceback
- `infra-guide web` explains when its port is in use or cannot be opened, instead of showing a traceback
- `infra-guide web` on Windows no longer shares a port that another program is using
---
## [0.9.9] — 2026-12-30

### Removed
- Pillow is no longer installed; only an unused terminal logo renderer needed it
---
## [0.9.8] — 2026-12-30

### Fixed
- `doctor` on Windows no longer reports variables set with `TF_VAR_name` as missing
---
## [0.9.7] — 2026-12-30

### Fixed
- zsh completion now registers when loaded with `eval`; it previously failed with an error and never worked
- fish completion no longer replaces fish's own `__fish_use_subcommand` helper, which other commands' completions rely on, and it works after global options such as `--theme neon`
- `completion` works without `tofu` or `terraform` installed
- `state --detail` exits 1 when the resource cannot be read

### Changed
- zsh and fish completion are generated from the CLI definition, so they cover every command and option
---
## [0.9.6] — 2026-12-30

### Fixed
- `doctor` and `validate` name required variables that are not set, instead of always reporting them as set
- Backends and modules mentioned only in comments or strings are no longer counted, and `cloud` blocks count as a backend
- `cicd` prints the reason when init, validation, or plan fails
- `state` overview counts resources inside modules
- The cost preview no longer warns about AWS costs when a plan changes nothing
---
## [0.9.5] — 2026-12-30

### Fixed
- `output --json` and `output --raw` print the exact value instead of drawing a box around it, and send errors to stderr
- Text in square brackets no longer disappears from messages, prompts, and tables, or crashes them
---
## [0.9.4] — 2026-12-30

### Security
- Values passed with `--var`, or as `--backend-config` key/value pairs, are no longer saved in command history and favorites. Existing entries are cleaned the next time infra-guide runs
- The preferences file is readable only by its owner

### Changed
- Rerunning a saved command that used such values asks for them again
---
## [0.9.3] — 2026-12-30

### Fixed
- The update notice goes to stderr instead of stdout, so it no longer corrupts `--json` output or `eval "$(infra-guide completion bash)"`
- The update check, including its network call, is skipped with `--no-color` or `--json`, for `completion`, and when stderr is not a terminal
---
## [0.9.2] — 2026-12-30

### Security
- `infra-guide web` now requires a per-run access token on every API call and rejects cross-origin requests and unexpected Host headers. Previously any website open in your browser could run commands, including `destroy`

### Fixed
- `policy` no longer reports "all passed" when nothing was checked. Without `--plan-file` it checks the resources in the current state
- `policy` now checks replaced resources, null tags, S3 versioning blocks, `aws_s3_bucket_acl`, standalone security group rules, IPv6, and rules with several CIDRs
- `require-versioning` recognises versioning set in a separate `aws_s3_bucket_versioning` resource
- `policy` exits 1 when the plan or state cannot be read or evaluated

### Changed
- `require-encryption` covers only storage resources, and `require-tags` only resources that support tags
---
## [0.9.1] — 2026-09-12

### Added
- `npm run patch|minor|major` release flow (`scripts/release.py`) keeps pyproject, `__init__.py`, git tags, and PyPI on the same sequential version

### Changed
- Terminal UI restyled as a CRT ops shell: square frames, ASCII mark, compact status grid, `ig>` prompts, `[+]`/`[-]`/`[*]` status tags
- New default theme `hacker` (phosphor green). Existing saved themes are unchanged until you run `infra-guide theme --set hacker`
- Web UI uses a scanline/monospace skin when the `hacker` theme is active
---
## [0.9.0] — 2026-07-02

### Added
- `completion` subcommand — outputs shell completion scripts for bash, zsh, and fish
- Background PyPI update checker with 24-hour XDG-cache TTL; shows upgrade banner after each CLI command when a newer version is available
- Policy-as-code engine (`infra_guide/policy_checker.py`) with six built-in rules: `no-public-s3`, `no-public-ingress`, `require-tags`, `require-encryption`, `require-versioning`, `no-default-vpc`
- `policy` CLI subcommand and TUI menu entry (item 16) — check current directory or a saved plan JSON
- `output` CLI subcommand and TUI menu entry (item 15) — display infrastructure output values with `--json` and `--raw` options
- `neon` theme — electric purple and hot-pink accents for a retro-futuristic vibe
- Rotating tips in the dashboard bottom panel cycling by minute
- Relative timestamps and colour-coded exit codes in the history panel
- Improved goodbye screen using `box.DOUBLE` with brand colour, version, and GitHub link
- Comprehensive test suite: 73 tests across validators, project inspector, tool detector, policy checker, command runner, state explorer, preferences, cost estimator, web backend, and CLI

### Fixed
- `state_explorer.py` — resource type extraction now uses `split('.')[-2]` so module paths like `module.network.aws_vpc.main` return `aws_vpc` instead of `module`
- `cost_estimator.py` — removed duplicate `aws_eks_` entry from `HIGH_IMPACT_PREFIXES`
- `validators.py` — file opened with `encoding="utf-8", errors="ignore"` to avoid crashes on non-UTF-8 HCL; removed unused `List` import
- `cicd.py` — added `timeout=30` to subprocess call in `validate_pipeline()`; removed unused `json` import; removed f-prefix from Rich markup strings with no interpolation (`F541`)
- `cli.py` — removed dead-code fallback branch in `main()` that was always shadowed by the command list

### Changed
- Dashboard bottom panel shows rotating tips instead of static placeholder text
- History panel uses relative time strings ("5m ago", "2h ago") and green/red exit code chips

---

## [0.8.0] — 2026-06-30

### Added
- OIDC Trusted Publishing on PyPI — `publish.yml` now uses `pypa/gh-action-pypi-publish` with `id-token: write` permission; no API token required
- Lint gate in CI — `black --check` and `flake8` must pass before the build-and-publish job runs
- Tag-to-version verification step in `publish.yml` — pipeline aborts if the git tag does not match `pyproject.toml` version
- `packaging` dependency added to dev extras for the version verification script

### Changed
- `publish.yml` — `on: push: tags` pattern updated to `v*.*.*`
- Python version pinned to 3.12 in CI

---

## [0.7.0] — 2026-06-28

### Added
- Web command center (`infra-guide web`) — local browser UI with workspace dashboard, command execution, history, favorites, and state explorer data
- `CostEstimator` — analyzes saved plan JSON for AWS cost-impact hints before `apply`
- `workspace` subcommand — list, create, select, and delete Terraform/OpenTofu workspaces
- `cicd` subcommand — pipeline-friendly init → validate → plan flow
- `fmt` subcommand — format HCL files with `--check` and `--diff` options
- `state` subcommand — state overview, flat list, tree view, and per-resource detail
- `drift` subcommand — infrastructure drift detection
- `validate` subcommand — pre-flight validation checks
- `output` subcommand — show infrastructure output values
- Passthrough args (`--`) forwarding to the IaC tool

### Changed
- `doctor` health check expanded to 7 checks covering configuration files, initialization, syntax, formatting, backend config, provider versions, and state presence

---

## [0.6.0] — 2026-06-15

### Added
- Initial public release
- Interactive TUI dashboard with project readiness panel, backend and lock-file status, workspace indicator, recent commands, and favorites
- `doctor` subcommand with health checks and actionable recommendations
- `guide` subcommand for `init`, `plan`, `apply`, and `destroy`
- `history` subcommand with `--favorites` and `--clear` flags
- `theme` subcommand with `aurora`, `sunset`, `forest`, and `mono` themes
- `status` subcommand — fast workspace summary without running the IaC tool
- Direct `init`, `plan`, `apply`, and `destroy` subcommands with full flag support
- XDG Base Directory spec compliance for preferences and cache files
- `PreferencesStore` — persists theme, history, and favorites to `~/.config/infra-guide/preferences.json`
- `ProjectInspector` — collects workspace metadata (tf files, modules, backend, lock, state)
- `ToolDetector` — auto-detects tofu or terraform; prefers OpenTofu when both are installed
