<h1 align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/hero-still.webp">
    <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/hero.webp" alt="infra-guide" width="860">
  </picture>
</h1>

<p align="center">
  <b>A friendly command center for Terraform and OpenTofu.</b><br>
  Check your workspace, preview changes, and catch risky ones before you apply.
</p>

<p align="center">
  <a href="https://pypi.org/project/infra-guide/"><img src="https://img.shields.io/pypi/v/infra-guide?color=blue&label=PyPI" alt="PyPI version"></a>
  <a href="https://pypi.org/project/infra-guide/"><img src="https://img.shields.io/pypi/dm/infra-guide?color=blue&label=downloads" alt="PyPI downloads"></a>
  <a href="https://github.com/iamtejas23/infra-guide/actions/workflows/ci.yml"><img src="https://github.com/iamtejas23/infra-guide/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.8+-blue.svg" alt="Python 3.8+"></a>
</p>

<p align="center">
  <a href="#installation">Install</a> &nbsp;&nbsp;
  <a href="#features">Features</a> &nbsp;&nbsp;
  <a href="#commands">Commands</a> &nbsp;&nbsp;
  <a href="#usage-examples">Examples</a> &nbsp;&nbsp;
  <a href="#security-and-privacy">Security</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/demo.webp" alt="Terminal recording: infra-guide doctor passes, then infra-guide policy finds five problems in a saved plan, including a security group open to the internet" width="860">
</p>

## Installation

```bash
pipx install infra-guide
```

Or use `pip install infra-guide`. You need Python 3.8 or newer, and `tofu` or `terraform` on your `PATH`. Works on Linux, macOS, and Windows.

## Quick start

Run it inside a Terraform or OpenTofu project:

```bash
infra-guide                                  # open the command center
infra-guide doctor                           # check the workspace
infra-guide plan --out tfplan                # preview and save changes
infra-guide policy --plan-file tfplan        # look for security problems
infra-guide apply --plan-file tfplan --yes   # apply exactly what you reviewed
```

## Features

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/layout-dashboard.svg" width="28" height="28" alt=""><br>
      <b>Interactive command center</b><br>
      A themed dashboard with workspace status, every command, recent history, and favorites you can rerun.
    </td>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/stethoscope.svg" width="28" height="28" alt=""><br>
      <b>Doctor</b><br>
      Checks setup, syntax, formatting, backend, and variables, then recommends what to do next.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/shield-check.svg" width="28" height="28" alt=""><br>
      <b>Policy checks</b><br>
      Finds public S3 buckets, open security groups, unencrypted storage, and missing tags before you apply.
    </td>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/globe.svg" width="28" height="28" alt=""><br>
      <b>Web command center</b><br>
      The same tools in your browser, served locally and protected by a per-run access token.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/coins.svg" width="28" height="28" alt=""><br>
      <b>Cost hints</b><br>
      Reads a saved plan and points out AWS changes likely to affect your bill.
    </td>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/workflow.svg" width="28" height="28" alt=""><br>
      <b>CI/CD mode</b><br>
      One command for init, validate, and plan, with clear reasons and exit codes when a step fails.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/palette.svg" width="28" height="28" alt=""><br>
      <b>Six themes</b><br>
      Switch with one command. Your choice is remembered.
    </td>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/eye-off.svg" width="28" height="28" alt=""><br>
      <b>Private by design</b><br>
      No telemetry. Variable values are hidden before a command is saved to history.
    </td>
  </tr>
</table>

## See it in action

### <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/layout-dashboard.svg" width="22" height="22" align="absmiddle" alt=""> Command center

Run `infra-guide` with no arguments. Every command shows its risk level before you pick it. Shown here in the `aurora` theme.

<p align="center">
  <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/command-center.webp" alt="The infra-guide command center in the aurora theme, showing workspace status and a menu of 16 commands with risk levels" width="760">
</p>

### <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/palette.svg" width="22" height="22" align="absmiddle" alt=""> Themes

Choose from `hacker` (the default), `aurora`, `sunset`, `forest`, `neon`, and `mono`.

<p align="center">
  <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/themes.webp" alt="The command center switching through its six color themes" width="760">
</p>

```bash
infra-guide theme --list
infra-guide theme --set neon
```

### <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/globe.svg" width="22" height="22" align="absmiddle" alt=""> Web command center

<p align="center">
  <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/web.webp" alt="The infra-guide web command center in a browser, with a workspace snapshot, quick actions, and recent commands" width="860">
</p>

```bash
infra-guide web               # opens your browser with a one-run token
infra-guide web --port 9000
infra-guide web --no-browser  # server only; open the printed URL yourself
```

Each run prints a URL containing a new access token, and the API rejects requests without it. Keep that URL private: anyone who has it can run commands in your workspace. Traffic is plain HTTP, so avoid `--host 0.0.0.0` on networks you do not trust.

### <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/icons/list-tree.svg" width="22" height="22" align="absmiddle" alt=""> State explorer

<p align="center">
  <img src="https://raw.githubusercontent.com/iamtejas23/infra-guide/main/img/state-tree.webp" alt="infra-guide state --tree listing six resources, including resources inside a module" width="700">
</p>

```bash
infra-guide state                  # overview
infra-guide state --list           # flat list
infra-guide state --tree           # grouped tree view
infra-guide state --detail aws_instance.web
```

## Commands

| Command | Description | Risk |
| --- | --- | --- |
| `status` | Fast workspace summary | Low |
| `doctor [--with-drift]` | Health diagnostics and recommendations | Low |
| `guide <command>` | Best practices for init, plan, apply, destroy | Low |
| `history [--favorites] [--clear]` | Recent commands and favorites | Low |
| `theme [--list] [--set NAME]` | Show or change the active theme | Low |
| `web [--port N] [--no-browser]` | Launch local browser command center | Low |
| `validate` | Pre-flight validation checks | Low |
| `drift` | Detect infrastructure drift | Low |
| `state [--list\|--tree\|--detail ADDR]` | Explore state resources | Low |
| `output [NAME] [--json\|--raw]` | Show infrastructure output values | Low |
| `policy [--plan-file PATH]` | Check plan against built-in security policies | Low |
| `init [--upgrade] [--reconfigure]` | Initialize providers, modules, backend | Low |
| `plan [--out PATH] [--detailed-exitcode]` | Preview changes | Low |
| `apply [--plan-file PATH] [--yes]` | Apply changes with cost insight | Medium |
| `destroy [--yes]` | Delete managed infrastructure | High |
| `workspace [--list\|--select\|--create\|--delete]` | Manage workspaces | Medium |
| `fmt [--check] [--diff]` | Format HCL files | Low |
| `cicd [--skip-init] [--skip-validation]` | Pipeline-friendly init/validate/plan flow | Medium |
| `completion <bash\|zsh\|fish>` | Output shell completion script | Low |

## Usage examples

### Doctor and status

```bash
infra-guide status                # fast workspace panel
infra-guide doctor                # full health check
infra-guide doctor --with-drift   # health check + drift detection
```

### Plan, apply, and destroy

```bash
infra-guide plan --out tfplan
infra-guide apply --plan-file tfplan --yes
infra-guide destroy --yes

# pass raw flags through to the IaC tool after --
infra-guide plan -- --target=module.network
infra-guide init -- --backend-config=env/dev.backend.hcl
```

### Policy as code

```bash
# check the resources already in the current state
infra-guide policy

# check pending changes in a saved plan
infra-guide plan --out tfplan
infra-guide policy --plan-file tfplan
```

Policies included out of the box:

| ID | Description | Severity |
| --- | --- | --- |
| `no-public-s3` | S3 buckets must not have a public ACL | High |
| `no-public-ingress` | Security groups must not allow ingress from 0.0.0.0/0 or ::/0 | Critical |
| `require-tags` | Taggable resources must have `Environment` and `Owner` tags | Medium |
| `require-encryption` | AWS storage resources (EBS, instance disks, RDS, EFS, and similar) should have encryption enabled | High |
| `require-versioning` | S3 buckets should have versioning enabled | Medium |
| `no-default-vpc` | Resources should not reference the default VPC | Low |

### Output values

```bash
infra-guide output                 # all outputs
infra-guide output bucket_name     # single output
infra-guide output --json          # plain JSON for scripts
infra-guide output NAME --raw      # exact value, no formatting
```

### Workspace management

```bash
infra-guide workspace --list
infra-guide workspace --create dev
infra-guide workspace --select prod
infra-guide workspace --delete staging
```

### CI/CD mode

```bash
infra-guide cicd
infra-guide cicd --skip-init
infra-guide cicd --skip-validation
```

## Shell completion

```bash
# bash — add to ~/.bashrc
eval "$(infra-guide completion bash)"

# zsh — add to ~/.zshrc
eval "$(infra-guide completion zsh)"

# fish — add to ~/.config/fish/config.fish
infra-guide completion fish | source
```

## Security and privacy

- No telemetry
- No credential handling inside infra-guide
- Command history and favorites hide every `--var` value and `--backend-config` key/value pair; rerunning a saved command asks for them again
- Network calls: only the background PyPI version check (cached 24 h; skipped with `--no-color` or `--json`, for `completion`, and when stderr is not a terminal)
- Open source and auditable

## Development

```bash
git clone https://github.com/iamtejas23/infra-guide.git
cd infra-guide
python3 -m venv venv && source venv/bin/activate
pip install -e ".[dev]"
pytest
black infra_guide/
flake8 infra_guide/ --max-line-length=100
```

<details>
<summary><b>Release to PyPI</b></summary>

See the [publishing guide](https://github.com/iamtejas23/infra-guide/blob/main/PUBLISH_GUIDE.md) for the full process.

Version lives in **two files that must stay identical**: `pyproject.toml` and `infra_guide/__init__.py`. After your feature work is committed and the tree is clean, bump with npm-style commands. Each command takes the current version, adds **exactly one** patch/minor/major step, refuses if that number already exists on PyPI or as a git tag, then commits, tags `vX.Y.Z`, and pushes. GitHub Actions publishes https://pypi.org/project/infra-guide/.

```bash
# see local vs git tag vs PyPI
npm run version

# preview the next number (no commit, no tag, no push)
npm run patch -- --dry-run
npm run minor -- --dry-run
npm run major -- --dry-run

# 0.9.0 -> 0.9.1   (bugfix)
npm run patch

# 0.9.1 -> 0.10.0  (feature)
npm run minor

# 0.10.0 -> 1.0.0  (breaking)
npm run major
```

Same commands without npm:

```bash
python3 scripts/release.py --show
python3 scripts/release.py patch --dry-run
python3 scripts/release.py patch
python3 scripts/release.py minor
python3 scripts/release.py major
```

Rules the script enforces:

- working tree must be clean (commit first)
- `pyproject.toml` version must match `infra_guide/__init__.py`
- next version must be current+1 for that part (no skipped numbers)
- next version must not already exist on PyPI or as `vX.Y.Z`
- if local is behind PyPI, it stops (sync first)
- if local is already ahead of PyPI, it stops (do not bump twice)

`--no-push` creates the commit and tag locally only. `--offline` skips the PyPI check.

</details>

<details>
<summary><b>Project structure</b></summary>

```text
infra-guide/
├── infra_guide/
│   ├── cli.py               # entry point and argument parser
│   ├── ui.py                # Rich-based TUI
│   ├── runner.py            # subprocess wrapper
│   ├── detector.py          # tool detection (tofu / terraform)
│   ├── project_inspector.py # workspace metadata
│   ├── validators.py        # pre-flight checks
│   ├── hcl.py               # finds blocks and attributes in .tf files
│   ├── drift_detector.py    # drift detection
│   ├── state_explorer.py    # state file browser
│   ├── workspace_manager.py # workspace CRUD
│   ├── policy_checker.py    # built-in policy engine
│   ├── cost_estimator.py    # plan cost analysis
│   ├── cicd.py              # CI/CD pipeline runner
│   ├── completion.py        # shell completion scripts
│   ├── update_checker.py    # background PyPI version check
│   ├── preferences.py       # theme and history persistence
│   ├── redaction.py         # hides variable values in saved commands
│   ├── web.py               # browser command center
│   └── guides/              # command guide modules
├── scripts/
│   └── release.py           # npm-style patch/minor/major PyPI release
├── package.json             # npm run patch | minor | major
├── tests/
├── pyproject.toml
└── README.md
```

</details>

## License

MIT. See [LICENSE](https://github.com/iamtejas23/infra-guide/blob/main/LICENSE). Icons are from [Lucide](https://lucide.dev) (ISC license).

Terraform is a trademark of HashiCorp. infra-guide is an independent project, not affiliated with HashiCorp or OpenTofu.
