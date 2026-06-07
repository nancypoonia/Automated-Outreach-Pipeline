from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from rich.console import Console
from rich.panel import Panel

from config.settings import Settings
from models.company import CompanyCandidate
from models.email import PreparedOutreach
from models.pipeline import PipelineArtifacts, PreflightCheck, RunContext, StageSummary
from models.prospect import ProspectCandidate
from services.brevo import BrevoClient
from services.checkpoint import CheckpointService
from services.eazyreach import EazyreachClient
from services.ocean import OceanClient
from services.personalizer import PersonalizationService
from services.prospeo import ProspeoClient
from utils.artifacts import ArtifactStore
from utils.dedupe import dedupe_companies, dedupe_emails, dedupe_prospects
from utils.domain import normalize_domain
from utils.http import AuthenticationError, ProviderApiError


@dataclass
class PipelineResult:
    run_context: RunContext
    artifact_store: ArtifactStore
    report: PipelineArtifacts
    sent_count: int
    prepared_count: int


class PipelineOrchestrator:
    def __init__(
        self,
        *,
        settings: Settings,
        logger: logging.Logger,
        console: Console,
        ocean_client: OceanClient,
        prospeo_client: ProspeoClient,
        eazyreach_client: EazyreachClient,
        brevo_client: BrevoClient,
        personalization_service: PersonalizationService,
        checkpoint_service: CheckpointService,
    ) -> None:
        self.settings = settings
        self.logger = logger
        self.console = console
        self.ocean_client = ocean_client
        self.prospeo_client = prospeo_client
        self.eazyreach_client = eazyreach_client
        self.brevo_client = brevo_client
        self.personalization_service = personalization_service
        self.checkpoint_service = checkpoint_service

    def run(self, seed_domain: str, *, dry_run: bool) -> PipelineResult:
        normalized_domain = normalize_domain(seed_domain)
        run_context = RunContext(seed_domain=normalized_domain, dry_run=dry_run)
        artifact_store = ArtifactStore(self.settings.data_dir, run_context.run_id)
        report = PipelineArtifacts(run_context=run_context)
        self._persist(artifact_store, "01_run_context.json", run_context)

        preflight = self._run_preflight(run_context)
        report.preflight = preflight
        self._persist(artifact_store, "02_preflight.json", preflight)
        self._ensure_preflight_passed(preflight)

        warmup = self.ocean_client.warmup_domain(normalized_domain)
        self._persist(artifact_store, "03_ocean_warmup.json", warmup)
        report.stage_summaries.append(
            StageSummary(
                stage="ocean_warmup",
                success=True,
                item_count=1,
                message="Ocean warmup completed.",
            )
        )

        companies, ocean_pages = self.ocean_client.find_similar_companies(
            normalized_domain,
            self.settings.pipeline_max_companies,
        )
        companies = dedupe_companies(companies)[: self.settings.pipeline_max_companies]
        self._persist(artifact_store, "04_ocean_search_raw.json", ocean_pages)
        self._persist(artifact_store, "05_companies.json", companies)
        report.stage_summaries.append(
            StageSummary(
                stage="ocean_search",
                success=True,
                item_count=len(companies),
                message="Ocean similar company search completed.",
            )
        )

        if not companies:
            raise ProviderApiError("ocean", "Ocean returned no similar companies for the supplied domain.")

        prospects, prospeo_pages = self.prospeo_client.find_decision_makers(
            companies,
            self.settings.pipeline_max_prospects_per_company,
        )
        prospects = self._limit_prospects(dedupe_prospects(prospects))
        self._persist(artifact_store, "06_prospeo_search_raw.json", prospeo_pages)
        self._persist(artifact_store, "07_prospects.json", prospects)
        report.stage_summaries.append(
            StageSummary(
                stage="prospeo_search",
                success=True,
                item_count=len(prospects),
                message="Prospeo decision-maker search completed.",
            )
        )

        if not prospects:
            raise ProviderApiError("prospeo", "Prospeo returned no decision-makers for the selected companies.")

        prepared = self._prepare_outreach(
            seed_domain=normalized_domain,
            companies=companies,
            prospects=prospects,
            artifact_store=artifact_store,
            report=report,
        )

        should_send = self.checkpoint_service.review(prepared, dry_run=dry_run)
        sent_results: list[dict[str, Any]] = []
        if should_send:
            sent_results = self._send_outreach(
                run_context=run_context,
                prepared=prepared,
                companies=companies,
            )
            report.stage_summaries.append(
                StageSummary(
                    stage="brevo_send",
                    success=True,
                    item_count=len(sent_results),
                    message="Brevo accepted prepared emails.",
                    metadata={"sandbox": self.settings.brevo_use_sandbox},
                )
            )
        else:
            report.stage_summaries.append(
                StageSummary(
                    stage="brevo_send",
                    success=True,
                    item_count=0,
                    message="Email sending skipped after checkpoint or dry-run mode.",
                    metadata={"sandbox": self.settings.brevo_use_sandbox, "dry_run": dry_run},
                )
            )

        self._persist(artifact_store, "11_send_results.json", sent_results)
        self._persist(artifact_store, "12_report.json", report)

        return PipelineResult(
            run_context=run_context,
            artifact_store=artifact_store,
            report=report,
            sent_count=len(sent_results),
            prepared_count=len(prepared),
        )

    def _prepare_outreach(
        self,
        *,
        seed_domain: str,
        companies: list[CompanyCandidate],
        prospects: list[ProspectCandidate],
        artifact_store: ArtifactStore,
        report: PipelineArtifacts,
    ) -> list[PreparedOutreach]:
        company_map = {company.domain: company for company in companies}
        resolved: list[tuple[ProspectCandidate, Any]] = []
        failures: list[dict[str, Any]] = []

        for prospect in prospects:
            try:
                email_record = self.eazyreach_client.resolve_verified_email(prospect)
            except AuthenticationError:
                raise
            except ProviderApiError as exc:
                failures.append({"prospect": prospect.full_name, "error": str(exc)})
                self.logger.warning(
                    "eazyreach_resolution_failed",
                    extra={"stage": "eazyreach", "run_id": report.run_context.run_id, "error": str(exc)},
                )
                continue

            if email_record is None:
                failures.append({"prospect": prospect.full_name, "error": "No verified email returned."})
                continue
            resolved.append((prospect, email_record))

        deduped_resolved = dedupe_emails(resolved)
        resolved_for_artifacts = [
            {
                "prospect": prospect.model_dump(mode="json"),
                "email": email_record.model_dump(mode="json"),
            }
            for prospect, email_record in deduped_resolved
        ]
        prepared: list[PreparedOutreach] = []
        for prospect, email_record in deduped_resolved:
            company = company_map.get(prospect.company_domain) or CompanyCandidate(
                domain=prospect.company_domain,
                name=prospect.company_name,
            )
            draft = self.personalization_service.build_email(
                seed_domain=seed_domain,
                company=company,
                prospect=prospect,
            )
            prepared.append(
                PreparedOutreach(
                    prospect=prospect.model_dump(mode="json"),
                    email=email_record,
                    draft=draft,
                )
            )

        artifact_store.write_json("08_eazyreach_failures.json", failures)
        artifact_store.write_json("09_verified_emails.json", resolved_for_artifacts)
        artifact_store.write_json("10_prepared_outreach.json", prepared)

        report.stage_summaries.append(
            StageSummary(
                stage="eazyreach_resolution",
                success=True,
                item_count=len(deduped_resolved),
                message="Eazyreach email resolution completed.",
                metadata={"failures": len(failures)},
            )
        )
        report.stage_summaries.append(
            StageSummary(
                stage="personalization",
                success=True,
                item_count=len(prepared),
                message="Deterministic personalization completed.",
            )
        )
        return prepared

    def _send_outreach(
        self,
        *,
        run_context: RunContext,
        prepared: list[PreparedOutreach],
        companies: list[CompanyCandidate],
    ) -> list[dict[str, Any]]:
        company_map = {company.domain: company for company in companies}
        results: list[dict[str, Any]] = []
        for item in prepared:
            prospect = ProspectCandidate(**item.prospect)
            company = company_map.get(prospect.company_domain) or CompanyCandidate(
                domain=prospect.company_domain,
                name=prospect.company_name,
            )
            template_params = self.personalization_service.build_template_params(
                seed_domain=run_context.seed_domain,
                company=company,
                prospect=prospect,
                draft=item.draft,
            )
            result = self.brevo_client.send_email(
                run_id=run_context.run_id,
                company=company,
                prospect=prospect,
                recipient=item.email,
                draft=item.draft,
                dry_run=run_context.dry_run,
                template_params=template_params,
            )
            results.append(result.model_dump(mode="json"))
        return results

    def _run_preflight(self, run_context: RunContext) -> list[PreflightCheck]:
        checks: list[PreflightCheck] = [
            PreflightCheck(
                name="seed_domain",
                passed=True,
                detail=f"Seed domain normalized to {run_context.seed_domain}.",
            ),
            PreflightCheck(
                name="artifact_directory",
                passed=True,
                detail=f"Artifacts will be written under {self.settings.data_dir}.",
            ),
            PreflightCheck(
                name="ocean_api_token",
                passed=bool(self.settings.ocean_api_token),
                detail="Ocean API token is configured." if self.settings.ocean_api_token else "Missing OCEAN_API_TOKEN.",
            ),
            PreflightCheck(
                name="prospeo_api_key",
                passed=bool(self.settings.prospeo_api_key),
                detail="Prospeo API key is configured." if self.settings.prospeo_api_key else "Missing PROSPEO_API_KEY.",
            ),
            PreflightCheck(
                name="eazyreach_adapter",
                passed=bool(
                    self.settings.eazyreach_api_key
                    and self.settings.eazyreach_api_base_url
                    and self.settings.eazyreach_email_endpoint_path
                ),
                detail=(
                    "Eazyreach adapter is configured."
                    if (
                        self.settings.eazyreach_api_key
                        and self.settings.eazyreach_api_base_url
                        and self.settings.eazyreach_email_endpoint_path
                    )
                    else "Missing one or more Eazyreach adapter settings."
                ),
            ),
        ]

        if not run_context.dry_run:
            checks.extend(
                [
                    PreflightCheck(
                        name="brevo_api_key",
                        passed=bool(self.settings.brevo_api_key),
                        detail=(
                            "Brevo API key is configured."
                            if self.settings.brevo_api_key
                            else "Missing BREVO_API_KEY."
                        ),
                    ),
                    PreflightCheck(
                        name="brevo_sender",
                        passed=bool(self.settings.brevo_sender_email and self.settings.brevo_sender_name),
                        detail=(
                            "Brevo sender is configured."
                            if self.settings.brevo_sender_email and self.settings.brevo_sender_name
                            else "Missing BREVO_SENDER_EMAIL or BREVO_SENDER_NAME."
                        ),
                    ),
                    PreflightCheck(
                        name="brevo_sandbox_notice",
                        passed=True,
                        detail=(
                            "Brevo sandbox mode is enabled; emails will not be delivered."
                            if self.settings.brevo_use_sandbox
                            else "Brevo sandbox mode is disabled; approved sends will attempt real delivery."
                        ),
                        blocking=False,
                    ),
                ]
            )

        return checks

    def _ensure_preflight_passed(self, checks: list[PreflightCheck]) -> None:
        blocking_failures = [check for check in checks if check.blocking and not check.passed]
        if not blocking_failures:
            return

        details = "\n".join(f"- {check.name}: {check.detail}" for check in blocking_failures)
        self.console.print(Panel(details, title="Preflight Failed", style="red"))
        raise RuntimeError("Preflight validation failed.")

    def _limit_prospects(self, prospects: list[ProspectCandidate]) -> list[ProspectCandidate]:
        counts: dict[str, int] = {}
        limited: list[ProspectCandidate] = []
        for prospect in prospects:
            count = counts.get(prospect.company_domain, 0)
            if count >= self.settings.pipeline_max_prospects_per_company:
                continue
            counts[prospect.company_domain] = count + 1
            limited.append(prospect)
        return limited

    def _persist(self, artifact_store: ArtifactStore, name: str, payload: Any) -> None:
        artifact_store.write_json(name, payload)
