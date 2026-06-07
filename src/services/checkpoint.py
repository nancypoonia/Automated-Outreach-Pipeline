from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm
from rich.table import Table

from config.settings import Settings
from models.email import PreparedOutreach


class CheckpointService:
    def __init__(self, console: Console, settings: Settings) -> None:
        self.console = console
        self.settings = settings

    def review(self, prepared: list[PreparedOutreach], *, dry_run: bool) -> bool:
        table = Table(title="Safety Checkpoint")
        table.add_column("Metric")
        table.add_column("Value", justify="right")
        table.add_row("Emails prepared", str(len(prepared)))
        table.add_row("Mode", "Dry run" if dry_run else "Send")
        table.add_row("Brevo sandbox", str(self.settings.brevo_use_sandbox))
        self.console.print(table)

        sample = Table(title="Sample Messages")
        sample.add_column("Prospect")
        sample.add_column("Recipient")
        sample.add_column("Subject")
        for item in prepared[:3]:
            sample.add_row(
                item.prospect.get("full_name", "Unknown"),
                item.email.email,
                item.draft.subject,
            )
        self.console.print(sample)

        if dry_run:
            self.console.print(Panel("Dry-run mode enabled. No emails will be sent.", style="cyan"))
            return False

        if not prepared:
            self.console.print(Panel("No prepared emails are available to send.", style="yellow"))
            return False

        if not self.settings.pipeline_require_approval:
            self.console.print(Panel("Approval checkpoint disabled by configuration.", style="yellow"))
            return True

        if self.settings.pipeline_auto_approve:
            self.console.print(Panel("Auto-approval enabled for this run.", style="yellow"))
            return True

        return Confirm.ask("Proceed with email sending?", default=False)
