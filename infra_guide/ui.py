"""
UI components for the infra-guide terminal experience.
"""

import shlex
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from rich import box
from rich.align import Align
from rich.columns import Columns
from rich.console import Console, Group
from rich.markup import escape
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from infra_guide import __version__
from infra_guide.preferences import DEFAULT_THEME, THEMES, get_theme_palette

RISK_STYLE = {
    "low": ("LOW", "success"),
    "medium": ("MEDIUM", "warning"),
    "high": ("HIGH", "danger"),
}

READINESS_STYLE = {
    "ready": ("READY", "success"),
    "partial": ("PARTIAL", "warning"),
    "needs_init": ("NEEDS INIT", "warning"),
    "empty": ("EMPTY", "danger"),
}

STATUS_STYLE = {
    "info": "info",
    "success": "success",
    "warning": "warning",
    "danger": "danger",
}


class InfraGuideUI:
    """Handles all UI rendering using Rich."""

    def __init__(
        self,
        tool_name: str,
        tool_version: str,
        no_color: bool = False,
        theme_name: str = DEFAULT_THEME,
    ):
        self.console = Console(no_color=no_color, highlight=False)
        self.no_color = no_color
        self.tool_name = tool_name
        self.tool_version = tool_version
        self.theme_name = DEFAULT_THEME
        self.palette = get_theme_palette(DEFAULT_THEME)
        self.show_logo = False
        self.set_theme(theme_name)

    def set_theme(self, theme_name: str):
        """Apply a different palette for the current session."""
        self.theme_name = theme_name if theme_name in THEMES else DEFAULT_THEME
        self.palette = get_theme_palette(self.theme_name)

    def set_logo_visibility(self, enabled: bool):
        """Enable or disable the interactive logo."""
        self.show_logo = enabled

    def clear_screen(self):
        """Clear the terminal screen."""
        self.console.clear()

    def show_banner(self, snapshot: Optional[Dict[str, Any]] = None, title: str = "Command Center"):
        """Display the application banner."""
        cwd = snapshot.get("cwd", ".") if snapshot else "."
        workspace = snapshot.get("workspace", "unknown") if snapshot else "unknown"

        ident = Table.grid(padding=(0, 1))
        ident.add_column()
        ident.add_row(self._ascii_mark())
        ident.add_row(Text(""))
        ident.add_row(
            Text.from_markup(
                f"[bold {self._color('brand')}]INFRA-GUIDE[/]  "
                f"[{self._muted_style()}]//[/]  "
                f"[bold {self._color('text')}]{title.upper()}[/]  "
                f"[{self._muted_style()}]v{__version__}[/]"
            )
        )
        ident.add_row(Text(f"cwd {cwd}", style=self._muted_style()))
        ident.add_row(Text(""))

        meta = Table.grid(expand=True, padding=(0, 2, 0, 0))
        meta.add_column()
        meta.add_column()
        meta.add_column()
        meta.add_column()
        meta.add_row(
            self._chip("tool", self.tool_name),
            self._chip("ver", self.tool_version),
            self._chip("theme", self.theme_name),
            self._chip("ws", workspace),
        )
        ident.add_row(meta)

        self.console.print(
            Panel(
                ident,
                border_style=self._color("surface"),
                box=self._frame_box(),
                padding=(0, 1),
                subtitle=f"[{self._muted_style()}]session live · no telemetry[/]",
                subtitle_align="right",
            )
        )

    def show_dashboard(
        self,
        snapshot: Dict[str, Any],
        history_entries: Optional[List[Dict[str, Any]]] = None,
        favorites: Optional[List[Dict[str, Any]]] = None,
    ):
        """Display a modern dashboard for the interactive home screen."""
        history_entries = history_entries or []
        favorites = favorites or []

        self.show_banner(snapshot=snapshot)

        readiness_label, readiness_token = READINESS_STYLE.get(
            snapshot.get("readiness", "partial"),
            ("UNKNOWN", "info"),
        )

        status = Table(
            show_header=True,
            header_style=f"bold {self._color('muted')}",
            box=None,
            style=self._base_style(),
            expand=True,
            pad_edge=False,
        )
        status.add_column("readiness")
        status.add_column("config")
        status.add_column("state")
        status.add_column("guardrails")
        status.add_row(
            Text(readiness_label, style=f"bold {self._color(readiness_token)}"),
            Text(
                f"{snapshot.get('tf_file_count', 0)} tf · "
                f"{snapshot.get('module_block_count', 0)} mod · "
                f"{snapshot.get('tfvars_file_count', 0)} vars",
                style=self._color("accent"),
            ),
            Text(
                self._plain_state(
                    snapshot.get("state_present"), snapshot.get("state_resource_count")
                ),
                style=self._color("surface_alt"),
            ),
            Text(self._plain_guardrail(snapshot), style=self._color("brand")),
        )
        self.console.print(
            Panel(
                Group(
                    status,
                    Text(""),
                    Text(
                        f"> NEXT  {snapshot.get('readiness_label', 'Workspace status')}",
                        style=f"bold {self._color('brand')}",
                    ),
                    Text(
                        snapshot.get("recommendation", ""),
                        style=self._base_style(),
                    ),
                    Text(
                        "flow: doctor -> plan --out tfplan -> apply --plan-file tfplan",
                        style=self._muted_style(),
                    ),
                ),
                title=self._title("sys.status"),
                border_style=self._color("surface"),
                box=self._frame_box(),
                padding=(0, 1),
            )
        )

        recent_panel = self._history_panel(history_entries[:6], "hist")
        favorites_panel = self._favorites_panel(favorites[:6])
        self.console.print(Columns([recent_panel, favorites_panel], expand=True, equal=True))

        tips = [
            "doctor --with-drift before every production deploy",
            "plan --out tfplan then apply --plan-file tfplan for a replayable apply",
            "workspace isolates dev / staging / prod state",
            "fmt --diff shows the exact HCL rewrite before it lands",
            "cicd runs init -> validate -> plan with -input=false",
            "web launches the same command center on localhost",
            "favorite a command from its preview for one-key reuse",
            "policy scans the plan against built-in security rules",
        ]
        tip = tips[datetime.now().minute % len(tips)]
        self.console.print(
            Text.from_markup(
                f"[{self._muted_style()}]hint[/] [{self._color('accent')}]{tip}[/]  "
                f"[{self._muted_style()}]· infra-guide --help[/]"
            )
        )
        self.console.print()

    def show_menu(self) -> str:
        """
        Display the main command palette and get user choice.

        Returns:
            str: User's menu choice
        """
        table = Table(
            show_header=True,
            header_style=f"bold {self._color('muted')}",
            box=box.SIMPLE_HEAD,
            style=self._base_style(),
            pad_edge=False,
            expand=True,
        )
        table.add_column("key", style=f"bold {self._color('brand')}", width=4)
        table.add_column("cmd", style=f"bold {self._color('accent_alt')}", width=12)
        table.add_column("purpose", style=self._base_style())
        table.add_column("risk", justify="right", width=8)

        menu_items = [
            ("1", "doctor", "Workspace health checks and recommendations", "low"),
            ("2", "init", "Initialize providers, modules, and backend", "low"),
            ("3", "plan", "Preview changes and save plans", "low"),
            ("4", "apply", "Apply changes with preflight cost insight", "medium"),
            ("5", "destroy", "Remove managed infrastructure", "high"),
            ("6", "validate", "Run pre-flight validations", "low"),
            ("7", "drift", "Detect drift from real infrastructure", "low"),
            ("8", "state", "Explore live state overview and resources", "low"),
            ("9", "workspace", "Manage environments and workspaces", "medium"),
            ("10", "history", "View history, favorites, and rerun commands", "low"),
            ("11", "theme", "Change the interface theme", "low"),
            ("12", "fmt", "Format Terraform/OpenTofu files", "low"),
            ("13", "cicd", "Run pipeline-friendly init/validate/plan flow", "medium"),
            ("14", "web", "Launch the localhost browser command center", "low"),
            ("15", "output", "Show infrastructure output values", "low"),
            ("16", "policy", "Run built-in security policy checks on a plan", "low"),
            ("0", "exit", "Close infra-guide", "low"),
        ]

        for option, command, description, risk in menu_items:
            badge, token = RISK_STYLE.get(risk, ("INFO", "info"))
            table.add_row(option, command, description, self._status_badge(badge, token))

        self.console.print(
            Panel(
                table,
                title=self._title("cmd.palette"),
                border_style=self._color("surface"),
                box=self._frame_box(),
                padding=(0, 1),
            )
        )

        return Prompt.ask(
            f"[bold {self._color('brand')}]ig>[/] [bold {self._color('accent')}]select[/]",
            choices=[
                "1",
                "2",
                "3",
                "4",
                "5",
                "6",
                "7",
                "8",
                "9",
                "10",
                "11",
                "12",
                "13",
                "14",
                "15",
                "16",
                "0",
            ],
            default="0",
        )

    def show_guide(
        self,
        title: str,
        description: str,
        flags: List[Dict[str, str]],
        best_practices: List[str],
        warnings: List[str],
        risk_level: str = "low",
        examples: Optional[List[str]] = None,
    ):
        """
        Display a guide panel for a command.
        """
        badge, token = RISK_STYLE.get(risk_level, ("INFO", "info"))
        accent_color = self._color(token)
        self.console.print()
        self.console.print(
            Panel(
                Group(
                    Text(title, style=f"bold {self._color('text')}"),
                    Text(description, style=self._base_style()),
                    Text(f"\nRisk: {badge}", style=f"bold {accent_color}"),
                ),
                title=self._title("cmd.guide"),
                border_style=accent_color,
                box=self._frame_box(),
                padding=(0, 1),
            )
        )
        self.console.print()

        if flags:
            flags_table = Table(
                show_header=True,
                header_style=f"bold {self._color('accent')}",
                box=box.SIMPLE_HEAD,
                style=self._base_style(),
            )
            flags_table.add_column("Flag", style=f"bold {self._color('accent_alt')}", width=24)
            flags_table.add_column("Description", style=self._base_style())

            for flag in flags:
                flags_table.add_row(flag["flag"], flag["description"])

            self.console.print(
                Panel(
                    flags_table,
                    title=self._title("flags"),
                    border_style=self._color("accent"),
                    box=self._frame_box(),
                )
            )
            self.console.print()

        if examples:
            example_text = Text("\n".join(examples), style=self._base_style())
            self.console.print(
                Panel(
                    example_text,
                    title=self._title("examples"),
                    border_style=self._color("surface_alt"),
                    box=self._frame_box(),
                )
            )
            self.console.print()

        if best_practices:
            practices_text = Text()
            for index, practice in enumerate(best_practices, 1):
                practices_text.append(f"{index}. ", style=f"bold {self._color('success')}")
                practices_text.append(f"{practice}\n", style=self._base_style())

            self.console.print(
                Panel(
                    practices_text,
                    title=self._title("best.practices"),
                    border_style=self._color("success"),
                    box=self._frame_box(),
                )
            )
            self.console.print()

        if warnings:
            warning_text = Text()
            for warning in warnings:
                warning_text.append(f"- {warning}\n", style=f"{self._color('warning')}")

            self.console.print(
                Panel(
                    warning_text,
                    title=self._title("warnings"),
                    border_style=self._color("warning"),
                    box=self._frame_box(),
                )
            )
            self.console.print()

    def prompt_for_extra_args(self) -> List[str]:
        """Allow the user to add optional CLI flags before execution."""
        while True:
            raw_args = Prompt.ask(
                (
                    f"[bold {self._color('brand')}]ig>[/] "
                    f"[{self._color('accent')}]flags[/] "
                    f"[{self._muted_style()}](enter to skip)[/]"
                ),
                default="",
            ).strip()

            if not raw_args:
                return []

            try:
                return shlex.split(raw_args)
            except ValueError as error:
                self.show_error(f"Could not parse flags: {error}")

    def show_command_preview(
        self, command: str, risk_level: str = "low", is_favorite: bool = False
    ):
        """Display a command preview panel."""
        badge, token = RISK_STYLE.get(risk_level, ("INFO", "info"))
        favorite_label = "Favorited" if is_favorite else "Not favorited"
        favorite_color = self._color("warning") if is_favorite else self._color("muted")
        self.console.print()
        self.console.print(
            Panel(
                Group(
                    Text(command, style=f"bold {self._color('text')}"),
                    Text(f"Risk level: {badge}", style=f"bold {self._color(token)}"),
                    Text(favorite_label, style=favorite_color),
                ),
                title=self._title("exec.preview"),
                border_style=self._color(token),
                box=self._frame_box(),
                padding=(0, 1),
            )
        )
        self.console.print()

    def prompt_favorite_action(self, is_favorite: bool) -> bool:
        """Ask whether the current preview should toggle favorite state."""
        if is_favorite:
            return Confirm.ask(
                (
                    f"[bold {self._color('brand')}]ig>[/] "
                    f"[{self._color('warning')}]unlink favorite?[/]"
                ),
                default=False,
            )
        return Confirm.ask(
            (
                f"[bold {self._color('brand')}]ig>[/] "
                f"[{self._color('accent')}]pin to favorites?[/]"
            ),
            default=False,
        )

    def confirm_execution(self, command: str, risk_level: str = "low") -> bool:
        """Ask user to confirm command execution."""
        default_choice = risk_level == "low"
        # Built from parts so the command is shown exactly as it will run.
        prompt = Text.assemble(
            ("ig>", f"bold {self._color('brand')}"),
            " ",
            ("exec", f"bold {self._color('warning')}"),
            f" '{command}' ?",
        )
        return Confirm.ask(prompt, default=default_choice)

    def show_command_output_header(self, command: str):
        """Display header before command execution."""
        self.console.print()
        self.console.print(
            Panel(
                Text(f"$ {command}", style=f"bold {self._color('text')}"),
                title=self._title("exec"),
                border_style=self._color("surface"),
                box=self._frame_box(),
                padding=(0, 1),
            )
        )
        self.console.print()

    def show_project_status(self, snapshot: Dict[str, Any], title: str = "Project Status"):
        """Display a concise status report suitable for direct CLI commands."""
        readiness_label, readiness_token = READINESS_STYLE.get(
            snapshot.get("readiness", "partial"),
            ("UNKNOWN", "info"),
        )

        table = Table(show_header=False, box=box.SIMPLE_HEAD, padding=(0, 1), pad_edge=False)
        table.add_column(style=f"bold {self._color('accent')}", width=18)
        table.add_column(style=self._base_style())
        table.add_row("Directory", Text(snapshot.get("cwd", ".")))
        table.add_row("Workspace", Text(snapshot.get("workspace", "unknown")))
        table.add_row(
            "Readiness",
            f"[{self._color(readiness_token)}]{readiness_label}[/{self._color(readiness_token)}]",
        )
        table.add_row("Config files", str(snapshot.get("tf_file_count", 0)))
        table.add_row("Var files", str(snapshot.get("tfvars_file_count", 0)))
        table.add_row("Modules", str(snapshot.get("module_block_count", 0)))
        table.add_row("Initialized", self._format_bool(snapshot.get("initialized")))
        table.add_row("Lock file", self._format_bool(snapshot.get("lock_file_present")))
        table.add_row("Backend", self._format_bool(snapshot.get("backend_configured")))
        table.add_row(
            "State",
            self._format_state(snapshot.get("state_present"), snapshot.get("state_resource_count")),
        )

        self.console.print(
            Panel(
                Group(
                    table,
                    Rule(style=self._color("surface_alt")),
                    Text(
                        f"Recommendation: {snapshot.get('recommendation', '')}",
                        style=self._base_style(),
                    ),
                ),
                title=self._title(title.lower().replace(" ", ".")),
                border_style=self._color(readiness_token),
                box=self._frame_box(),
                padding=(0, 1),
            )
        )
        self.console.print()

    def show_history_center(
        self,
        history_entries: List[Dict[str, Any]],
        favorites: List[Dict[str, Any]],
    ):
        """Render the history and favorites center."""
        self.console.print(
            Columns(
                [
                    self._history_panel(history_entries, "Recent Commands"),
                    self._favorites_panel(favorites),
                ],
                expand=True,
                equal=True,
            )
        )
        self.console.print()

    def show_theme_gallery(self, active_theme_name: str):
        """Display available themes."""
        panels = []
        for theme_name, data in THEMES.items():
            active = theme_name == active_theme_name
            title_color = self._color("success") if active else self._color("accent")
            body = Group(
                Text(data["label"], style=f"bold {data['brand']}"),
                Text(data["description"], style=self._muted_style()),
                Text(
                    "ACTIVE" if active else f"Use: {theme_name}",
                    style=f"bold {title_color}",
                ),
            )
            panels.append(
                Panel(
                    body,
                    title=f"[bold {title_color}]{theme_name}[/bold {title_color}]",
                    border_style=data["surface"],
                    box=self._frame_box(),
                    padding=(0, 1),
                )
            )
        self.console.print(Columns(panels, expand=True, equal=True))
        self.console.print()

    def show_cost_preview(self, cost_data: Dict[str, Any]):
        """Display pre-apply cost insight."""
        status = cost_data.get("status", "info")
        token = STATUS_STYLE.get(status, "info")
        impact = str(cost_data.get("impact", "unknown")).upper()

        detail_text = Text()
        for line in cost_data.get("details", []):
            detail_text.append(f"- {line}\n", style=self._base_style())

        self.console.print(
            Panel(
                Group(
                    Text(cost_data.get("summary", ""), style=self._base_style()),
                    Text(
                        (
                            f"\nConfidence: {cost_data.get('confidence', 'low').upper()}"
                            f"  •  Impact: {impact}"
                        ),
                        style=f"bold {self._color(token)}",
                    ),
                    Text(""),
                    detail_text,
                ),
                title=self._title(
                    str(cost_data.get("title", "cost.insight")).lower().replace(" ", ".")
                ),
                border_style=self._color(token),
                box=self._frame_box(),
                padding=(0, 1),
            )
        )
        self.console.print()

    def show_success(self, message: str):
        """Display success message."""
        self._show_message("success", "[+]", message)

    def show_error(self, message: str):
        """Display error message."""
        self._show_message("danger", "[-]", message)

    def show_info(self, message: str):
        """Display info message."""
        self._show_message("info", "[*]", message)

    def _show_message(self, token: str, sign: str, message: str):
        """Print a status line, keeping the message exactly as given."""
        style = f"bold {self._color(token)}"
        self.console.print(Text.assemble("\n", (sign, style), f" {message}\n"))

    def wait_for_enter(self):
        """Wait for user to press Enter."""
        self.console.print()
        Prompt.ask(
            f"[bold {self._color('brand')}]ig>[/] [{self._muted_style()}]continue[/]",
            default="",
        )

    def show_no_tool_error(self):
        """Display error when no tool is detected."""
        error_panel = Panel(
            Text.from_markup(
                f"[bold {self._color('danger')}][-] no infrastructure tool on PATH[/]\n\n"
                f"[{self._color('text')}]infra-guide needs "
                f"[bold {self._color('success')}]terraform[/] "
                f"or [bold {self._color('success')}]tofu[/][/]\n\n"
                f"[{self._color('accent')}]terraform[/]  "
                "https://www.terraform.io/downloads\n"
                f"[{self._color('accent')}]opentofu [/]  "
                "https://opentofu.org/docs/intro/install/\n\n"
                f"[{self._muted_style()}]install one, then relaunch[/]"
            ),
            title=self._title("boot.fail"),
            border_style=self._color("danger"),
            box=self._frame_box(),
            padding=(0, 1),
        )
        self.console.print()
        self.console.print(error_panel)
        self.console.print()

    def show_goodbye(self):
        """Display goodbye message."""
        self.console.print()
        self.console.print(
            Panel(
                Align.center(
                    Group(
                        Text(
                            "connection closed.",
                            style=f"bold {self._color('brand')}",
                            justify="center",
                        ),
                        Text(
                            "stay curious. stay careful. ship reviewed.",
                            style=self._muted_style(),
                            justify="center",
                        ),
                        Text(""),
                        Text(
                            f"infra-guide v{__version__}  |  github.com/iamtejas23/infra-guide",
                            style=self._muted_style(),
                            justify="center",
                        ),
                    )
                ),
                border_style=self._color("brand"),
                box=self._frame_box(),
                padding=(1, 4),
            )
        )
        self.console.print()

    def _metric_panel(self, title: str, value: str, subtitle: str, token: str) -> Panel:
        return Panel(
            Group(
                Text(title, style=self._muted_style()),
                Text(str(value), style=f"bold {self._color(token)}"),
                Text(subtitle, style=self._muted_style()),
            ),
            border_style=self._color(token),
            box=self._frame_box(),
            padding=(0, 1),
        )

    def _history_panel(self, history_entries: List[Dict[str, Any]], title: str) -> Panel:
        if not history_entries:
            content = Text("No commands run yet in this profile.", style=self._muted_style())
        else:
            table = Table(
                show_header=True, box=box.SIMPLE_HEAD, header_style=f"bold {self._color('muted')}"
            )
            table.add_column("when", style=self._muted_style(), width=12)
            table.add_column("cmd", style=self._base_style())
            table.add_column("rc", justify="right", width=4)
            for entry in history_entries:
                when = self._relative_time(entry.get("timestamp", ""))
                label = entry.get("label", entry.get("command_name", "command"))
                raw_code = entry.get("exit_code", "?")
                code_str = (
                    f"[{self._color('success')}]{raw_code}[/{self._color('success')}]"
                    if raw_code == 0
                    else f"[{self._color('danger')}]{raw_code}[/{self._color('danger')}]"
                )
                table.add_row(when, Text(label), code_str)
            content = table

        return Panel(
            content,
            title=self._title(title.lower().replace(" ", ".")),
            border_style=self._color("surface_alt"),
            box=self._frame_box(),
            padding=(0, 1),
        )

    def _favorites_panel(self, favorites: List[Dict[str, Any]]) -> Panel:
        if not favorites:
            content = Text(
                "No favorites yet. Favorite a command from its preview screen.",
                style=self._muted_style(),
            )
        else:
            table = Table(
                show_header=True, box=box.SIMPLE_HEAD, header_style=f"bold {self._color('muted')}"
            )
            table.add_column("cmd", style=self._base_style())
            table.add_column("saved", style=self._muted_style(), width=12)
            for entry in favorites:
                created_at = entry.get("created_at", "").split("T")[0]
                table.add_row(Text(entry.get("label", "command")), created_at)
            content = table

        return Panel(
            content,
            title=self._title("fav"),
            border_style=self._color("accent"),
            box=self._frame_box(),
            padding=(0, 1),
        )

    def _chip(self, label: str, value: str) -> Text:
        chip = Text()
        chip.append("[", style=self._muted_style())
        chip.append(str(label).upper(), style=self._muted_style())
        chip.append(":", style=self._muted_style())
        chip.append(str(value), style=f"bold {self._color('brand')}")
        chip.append("]", style=self._muted_style())
        return chip

    def _status_badge(self, text: str, token: str) -> str:
        color = self._color(token)
        return f"[bold {color}]{text}[/bold {color}]"

    def _format_bool(self, value: Optional[bool]) -> str:
        if value is True:
            return f"[{self._color('success')}]YES[/{self._color('success')}]"
        if value is False:
            return f"[{self._color('danger')}]NO[/{self._color('danger')}]"
        return "[dim]UNKNOWN[/dim]"

    def _format_state(
        self, state_present: Optional[bool], state_resource_count: Optional[int]
    ) -> str:
        if state_present is True and state_resource_count is not None:
            return (
                f"[{self._color('success')}]AVAILABLE[/{self._color('success')}] "
                f"({state_resource_count} resources)"
            )
        if state_present is True:
            return f"[{self._color('success')}]AVAILABLE[/{self._color('success')}]"
        if state_present is False:
            return f"[{self._color('warning')}]NONE[/{self._color('warning')}]"
        return "[dim]UNKNOWN[/dim]"

    def _plain_state(
        self, state_present: Optional[bool], state_resource_count: Optional[int]
    ) -> str:
        if state_present is True and state_resource_count is not None:
            return f"{state_resource_count} resources"
        if state_present is True:
            return "Available"
        if state_present is False:
            return "No state"
        return "Unknown"

    def _plain_guardrail(self, snapshot: Dict[str, Any]) -> str:
        parts = []
        parts.append("init" if snapshot.get("initialized") else "not init")
        parts.append("backend" if snapshot.get("backend_configured") else "local state")
        parts.append("locked" if snapshot.get("lock_file_present") else "no lock")
        return " / ".join(parts)

    def _base_style(self) -> str:
        return self._color("text")

    def _muted_style(self) -> str:
        return self._color("muted")

    def _color(self, token: str) -> str:
        return self.palette.get(token, "white")

    def show_output_panel(self, raw_output: str, command: str):
        """Display terraform/tofu output in a styled panel."""
        self.console.print()
        if not raw_output.strip():
            self.console.print(
                Panel(
                    Text("No outputs declared in this workspace.", style=self._muted_style()),
                    title=self._title("output"),
                    border_style=self._color("surface"),
                    box=self._frame_box(),
                    padding=(0, 1),
                )
            )
        else:
            from rich.syntax import Syntax

            syntax = Syntax(raw_output, "hcl", theme="ansi_dark", word_wrap=True)
            self.console.print(
                Panel(
                    syntax,
                    title=self._title(command),
                    border_style=self._color("accent"),
                    box=self._frame_box(),
                    padding=(0, 1),
                )
            )
        self.console.print()

    def show_policy_panel(self, results: dict):
        """Display policy check results using the active theme."""
        self.console.print()
        total = results.get("total_checks", 0)
        passed = results.get("passed", 0)
        violations = results.get("violations", 0)

        if not results.get("success"):
            self.show_error(results.get("error", "Policy check failed."))
            return

        if total == 0:
            token, label = "warning", "[*] nothing checked: no resources matched a policy"
        elif violations == 0:
            token, label = "success", "[+] all policy checks passed"
        else:
            token, label = "warning", f"[-] {violations} policy violation(s)"

        self.console.print(
            Panel(
                Group(
                    Text(label, style=f"bold {self._color(token)}"),
                    Text(f"Passed {passed}/{total} checks.", style=self._base_style()),
                ),
                title=self._title("policy.report"),
                border_style=self._color(token),
                box=self._frame_box(),
                padding=(0, 1),
            )
        )
        self.console.print()

        if violations > 0:
            sev_colors = {
                "critical": "danger",
                "high": "danger",
                "medium": "warning",
                "low": "info",
            }
            table = Table(
                show_header=True,
                header_style=f"bold {self._color('accent')}",
                box=box.SIMPLE_HEAD,
                style=self._base_style(),
            )
            table.add_column("Severity", width=10)
            table.add_column("Policy", style=f"bold {self._color('accent_alt')}", width=30)
            table.add_column("Resource", style=self._base_style())

            for v in results.get("violation_details", [])[:15]:
                sev = v["severity"]
                color = self._color(sev_colors.get(sev, "info"))
                table.add_row(
                    f"[bold {color}]{sev.upper()}[/bold {color}]",
                    v["policy_name"],
                    Text(v["resource"]),
                )

            self.console.print(
                Panel(
                    table,
                    title=self._title("violations"),
                    border_style=self._color("danger"),
                    box=self._frame_box(),
                )
            )
            self.console.print()

    def _frame_box(self):
        return box.SQUARE

    def _title(self, name: str) -> str:
        return f"[bold {self._color('brand')}] {escape(name)} [/]"

    def _ascii_mark(self) -> Text:
        art = (
            "  ┌─┐┌┐┌┌─┐┬─┐┌─┐  ┌─┐┬ ┬┬┌┬┐┌─┐\n"
            "  │ ││││├┤ ├┬┘├─┤──│ ┬│ ││ ││├┤ \n"
            "  └─┘┘└┘└  ┴└─┴ ┴  └─┘└─┘┴─┴┘└─┘"
        )
        mark = Text(art, style=f"bold {self._color('brand')}")
        return mark

    def _relative_time(self, timestamp: str) -> str:
        """Convert ISO timestamp to a human-readable relative time string."""
        if not timestamp:
            return "—"
        try:
            dt = datetime.fromisoformat(timestamp)
            now = datetime.now(timezone.utc).astimezone()
            diff = now - dt
            seconds = int(diff.total_seconds())
            if seconds < 60:
                return "just now"
            if seconds < 3600:
                return f"{seconds // 60}m ago"
            if seconds < 86400:
                return f"{seconds // 3600}h ago"
            return f"{seconds // 86400}d ago"
        except Exception:
            return timestamp.split("T")[0] if "T" in timestamp else timestamp
