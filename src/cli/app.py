from __future__ import annotations

import typer
from rich.console import Console
from rich.panel import Panel

from config.settings import Settings
from services.brevo import BrevoClient
from services.checkpoint import CheckpointService
from services.eazyreach import EazyreachClient
from services.ocean import OceanClient
from services.orchestrator import PipelineOrchestrator
from services.personalizer import PersonalizationService
from services.prospeo import ProspeoClient
from utils.http import HttpClient, ProviderApiError
from utils.logging import configure_logging


def run_pipeline(
    domain: str = typer.Argument(..., help="Seed company domain, e.g. company.com"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Prepare artifacts and drafts without sending emails."),
) -> None:
    settings = Settings.from_env()
    logger = configure_logging(settings.log_dir, settings.log_level)
    console = Console()
    http_client = HttpClient(settings, logger)

    orchestrator = PipelineOrchestrator(
        settings=settings,
        logger=logger,
        console=console,
        ocean_client=OceanClient(settings, http_client, logger),
        prospeo_client=ProspeoClient(settings, http_client, logger),
        eazyreach_client=EazyreachClient(settings, http_client, logger),
        brevo_client=BrevoClient(settings, http_client, logger),
        personalization_service=PersonalizationService(settings),
        checkpoint_service=CheckpointService(console, settings),
    )

    try:
        result = orchestrator.run(domain, dry_run=dry_run)
    except ProviderApiError as exc:
        logger.error("pipeline_provider_failure", extra={"error": str(exc)})
        console.print(Panel(str(exc), title="Provider Failure", style="red"))
        raise typer.Exit(code=1) from exc
    except Exception as exc:
        logger.error("pipeline_failure", extra={"error": str(exc)})
        console.print(Panel(str(exc), title="Pipeline Failure", style="red"))
        raise typer.Exit(code=1) from exc

    summary = (
        f"Run ID: {result.run_context.run_id}\n"
        f"Artifacts: {result.artifact_store.run_dir}\n"
        f"Prepared emails: {result.prepared_count}\n"
        f"Accepted by Brevo: {result.sent_count}"
    )
    console.print(Panel(summary, title="Pipeline Complete", style="green"))
