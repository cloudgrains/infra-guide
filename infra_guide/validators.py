"""
Pre-flight validators - comprehensive checks before executing commands.
"""

import json
import os
import subprocess
from typing import Any, Dict, Set
from rich.console import Console
from rich.markup import escape
from rich.table import Table
from rich.panel import Panel
from rich import box

from infra_guide.hcl import attribute_names, find_blocks, has_remote_backend


def _read(filename: str) -> str:
    with open(filename, "r", encoding="utf-8", errors="ignore") as handle:
        return handle.read()


class PreFlightValidator:
    """Runs comprehensive pre-flight checks before infrastructure operations."""

    def __init__(self, tool_name: str):
        """
        Initialize validator.

        Args:
            tool_name: The IaC tool name ('terraform' or 'tofu')
        """
        self.tool_name = tool_name
        self.console = Console()

    def _has_tf_files(self) -> bool:
        """Return True when the current directory contains Terraform/OpenTofu files."""
        return any(filename.endswith(".tf") for filename in os.listdir("."))

    def run_all_checks(self) -> Dict[str, Any]:
        """
        Run all pre-flight checks.

        Returns:
            Dict with check results
        """
        checks = [
            self._check_configuration_files(),
            self._check_initialization(),
            self._check_syntax(),
            self._check_formatting(),
            self._check_backend_config(),
            self._check_provider_versions(),
            self._check_required_variables(),
        ]

        passed = sum(1 for check in checks if check["status"] == "pass")
        warnings = sum(1 for check in checks if check["status"] == "warning")
        failed = sum(1 for check in checks if check["status"] == "fail")

        return {
            "checks": checks,
            "total": len(checks),
            "passed": passed,
            "warnings": warnings,
            "failed": failed,
            "all_passed": failed == 0,
        }

    def _check_configuration_files(self) -> Dict[str, Any]:
        """Check if configuration files exist."""
        tf_files = [f for f in os.listdir(".") if f.endswith(".tf")]

        if tf_files:
            return {
                "name": "Configuration Files",
                "status": "pass",
                "message": f"Found {len(tf_files)} .tf file(s)",
            }
        else:
            return {
                "name": "Configuration Files",
                "status": "fail",
                "message": "No .tf files found in current directory",
            }

    def _check_initialization(self) -> Dict[str, Any]:
        """Check if directory is initialized."""
        if os.path.exists(".terraform"):
            return {
                "name": "Initialization",
                "status": "pass",
                "message": "Directory is initialized",
            }
        else:
            return {
                "name": "Initialization",
                "status": "warning",
                "message": "Directory not initialized - run 'init' first",
            }

    def _check_syntax(self) -> Dict[str, Any]:
        """Validate configuration syntax."""
        if not self._has_tf_files():
            return {
                "name": "Syntax Validation",
                "status": "warning",
                "message": "Skipped - no .tf files found",
            }

        try:
            result = subprocess.run(
                [self.tool_name, "validate", "-json"], capture_output=True, text=True, timeout=30
            )

            if result.returncode == 0:
                return {
                    "name": "Syntax Validation",
                    "status": "pass",
                    "message": "Configuration is valid",
                }
            else:
                return {
                    "name": "Syntax Validation",
                    "status": "fail",
                    "message": "Configuration has syntax errors",
                }

        except subprocess.TimeoutExpired:
            return {
                "name": "Syntax Validation",
                "status": "warning",
                "message": "Validation timed out",
            }
        except Exception as e:
            return {
                "name": "Syntax Validation",
                "status": "warning",
                "message": f"Could not validate: {str(e)}",
            }

    def _check_formatting(self) -> Dict[str, Any]:
        """Check if files are properly formatted."""
        if not self._has_tf_files():
            return {
                "name": "Code Formatting",
                "status": "warning",
                "message": "Skipped - no .tf files found",
            }

        try:
            result = subprocess.run(
                [self.tool_name, "fmt", "-check", "-recursive"],
                capture_output=True,
                text=True,
                timeout=10,
            )

            if result.returncode == 0:
                return {
                    "name": "Code Formatting",
                    "status": "pass",
                    "message": "All files are properly formatted",
                }
            else:
                return {
                    "name": "Code Formatting",
                    "status": "warning",
                    "message": "Some files need formatting (run 'fmt')",
                }

        except Exception:
            return {
                "name": "Code Formatting",
                "status": "warning",
                "message": "Could not check formatting",
            }

    def _check_backend_config(self) -> Dict[str, Any]:
        """Check backend configuration."""
        if not self._has_tf_files():
            return {
                "name": "Backend Configuration",
                "status": "warning",
                "message": "Skipped - no .tf files found",
            }

        # Check for backend configuration in .tf files
        has_backend = False
        try:
            for filename in os.listdir("."):
                if filename.endswith(".tf"):
                    if has_remote_backend(_read(filename)):
                        has_backend = True
                        break

            if has_backend:
                return {
                    "name": "Backend Configuration",
                    "status": "pass",
                    "message": "Backend configured",
                }
            else:
                return {
                    "name": "Backend Configuration",
                    "status": "warning",
                    "message": "No backend configured (using local state)",
                }

        except Exception:
            return {
                "name": "Backend Configuration",
                "status": "warning",
                "message": "Could not check backend configuration",
            }

    def _check_provider_versions(self) -> Dict[str, Any]:
        """Check if provider versions are locked."""
        if not self._has_tf_files():
            return {
                "name": "Provider Versions",
                "status": "warning",
                "message": "Skipped - no .tf files found",
            }

        if os.path.exists(".terraform.lock.hcl"):
            return {
                "name": "Provider Versions",
                "status": "pass",
                "message": "Provider versions are locked",
            }
        else:
            return {
                "name": "Provider Versions",
                "status": "warning",
                "message": "No lock file found - run 'init' to lock versions",
            }

    def _check_required_variables(self) -> Dict[str, Any]:
        """Check for required variables without defaults."""
        if not self._has_tf_files():
            return {
                "name": "Required Variables",
                "status": "warning",
                "message": "Skipped - no .tf files found",
            }

        try:
            # Look names up in os.environ rather than listing it: Windows ignores
            # case, and Python lists the names there in upper case.
            missing = sorted(
                name
                for name in self._required_variables() - self._variables_from_files()
                if f"TF_VAR_{name}" not in os.environ
            )
        except Exception as e:
            return {
                "name": "Required Variables",
                "status": "warning",
                "message": f"Could not check variables: {str(e)}",
            }

        if missing:
            return {
                "name": "Required Variables",
                "status": "warning",
                "message": f"Not set: {', '.join(missing)} (use --var, --var-file, or TF_VAR_name)",
            }
        return {
            "name": "Required Variables",
            "status": "pass",
            "message": "All required variables are set",
        }

    def _required_variables(self) -> Set[str]:
        """Return root module variables that have no default."""
        return {
            name
            for filename in os.listdir(".")
            if filename.endswith(".tf")
            for name, body in find_blocks(_read(filename), "variable")
            if "default" not in attribute_names(body)
        }

    def _variables_from_files(self) -> Set[str]:
        """Return variables set by automatically loaded files."""
        provided: Set[str] = set()
        for filename in os.listdir("."):
            if filename == "terraform.tfvars" or filename.endswith(".auto.tfvars"):
                provided |= attribute_names(_read(filename))
            elif filename == "terraform.tfvars.json" or filename.endswith(".auto.tfvars.json"):
                provided |= set(json.loads(_read(filename)))
        return provided

    def show_validation_report(self, results: Dict[str, Any]):
        """
        Display validation results.

        Args:
            results: Validation results
        """
        self.console.print()

        # Summary
        total = results["total"]
        passed = results["passed"]
        warnings = results["warnings"]
        failed = results["failed"]

        if results["all_passed"]:
            summary_color = "green"
            summary_icon = "✅"
            summary_text = "All Checks Passed"
        elif failed > 0:
            summary_color = "red"
            summary_icon = "❌"
            summary_text = "Some Checks Failed"
        else:
            summary_color = "yellow"
            summary_icon = "⚠️"
            summary_text = "Passed with Warnings"

        summary = Panel(
            f"[bold {summary_color}]{summary_icon} {summary_text}[/bold {summary_color}]\n\n"
            f"[white]Passed: {passed}/{total}\n"
            f"Warnings: {warnings}/{total}\n"
            f"Failed: {failed}/{total}[/white]",
            title="Pre-Flight Validation Report",
            border_style=summary_color,
            box=box.ROUNDED,
        )

        self.console.print(summary)
        self.console.print()

        # Detailed results
        table = Table(
            title="Check Details", show_header=True, header_style="bold magenta", box=box.ROUNDED
        )
        table.add_column("Check", width=25)
        table.add_column("Status", width=12)
        table.add_column("Message", width=50)

        status_styles = {"pass": ("✓", "green"), "warning": ("⚠", "yellow"), "fail": ("✗", "red")}

        for check in results["checks"]:
            icon, color = status_styles.get(check["status"], ("?", "white"))
            table.add_row(
                check["name"],
                f"[{color}]{icon} {check['status'].upper()}[/{color}]",
                escape(check["message"]),
            )

        self.console.print(table)
        self.console.print()

        if not results["all_passed"]:
            recommendation = Panel(
                "[yellow]💡 Recommendation: Address warnings and errors before proceeding with infrastructure changes.[/yellow]",
                border_style="yellow",
                box=box.ROUNDED,
            )
            self.console.print(recommendation)
            self.console.print()
