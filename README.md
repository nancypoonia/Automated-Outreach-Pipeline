# Automated Outreach Pipeline

Production-style CLI pipeline for discovering similar companies, finding decision-makers, enriching verified work emails through Prospeo, and preparing or sending personalized outreach emails.

## What This Project Does

Input:

- one seed company domain

Pipeline:

1. Ocean.io finds similar companies
2. Prospeo searches for C-level and VP-level decision-makers
3. Prospeo enriches those prospects with verified work emails
4. Brevo sends deterministic personalized emails

## Why This Implementation Is Demo-Friendly

- strict preflight validation before the run starts
- low default scope to control cost and runtime
- artifacts persisted under `data/runs/<run_id>/`
- deterministic personalization instead of another fragile external dependency
- Brevo sandbox mode enabled by default in `.env.example`
- manual checkpoint before any send attempt

## Project Structure

```text
src/
├── cli/
├── config/
├── models/
├── prompts/
├── services/
├── utils/
└── main.py

tests/
├── integration/
├── unit/
└── fixtures/
```

## Requirements

- Python 3.12
- Ocean.io API access
- Prospeo API access
- Brevo API access

Install dependencies:

```bash
pip install -r requirements.txt
```

## Configuration

Copy the example env file and fill in your credentials:

```powershell
Copy-Item .env.example .env
```

Important notes:

- `BREVO_USE_SANDBOX=true` is the safest default for a live demo.
- Prospeo search does not return email addresses; the pipeline automatically follows search with Prospeo bulk enrichment to retrieve verified emails.
- `OCEAN_SEARCH_PAYLOAD_OVERRIDE` exists as a reliability valve if your Ocean account expects a different filter payload shape.

## Usage

Run a normal pipeline:

```bash
python src/main.py company.com
```

Run a dry run without sending:

```bash
python src/main.py company.com --dry-run
```

## Preflight Checks

Before the pipeline runs, it validates:

- normalized seed domain
- artifact directory setup
- Ocean credentials
- Prospeo credentials
- Brevo credentials and sender settings for live-send mode

## Artifact Layout

Each run produces a UUID directory:

```text
data/runs/<run_id>/
├── 01_run_context.json
├── 02_preflight.json
├── 03_ocean_warmup.json
├── 04_ocean_search_raw.json
├── 05_companies.json
├── 06_prospeo_search_raw.json
├── 07_prospects.json
├── 08_prospeo_enrichment_raw.json
├── 09_prospeo_email_failures.json
├── 10_verified_emails.json
├── 11_prepared_outreach.json
├── 12_send_results.json
└── 13_report.json
```

## Reliability Decisions

### Deterministic Personalization

This project avoids a fifth API dependency for copy generation. Emails are generated deterministically from:

- seed domain
- company name
- prospect name
- prospect role

This improves repeatability during demos and testing.

### Retry Handling

Retries are applied to:

- network failures
- timeouts
- `429`
- `5xx`

The backoff logic respects provider headers such as:

- Ocean `Retry-After`
- Prospeo reset headers
- Brevo `x-sib-ratelimit-reset`

### De-duplication

The pipeline deduplicates:

- companies by domain
- prospects by LinkedIn URL plus name plus company
- emails by email address

### Safe Sending

The send stage is protected by:

- dry-run mode
- Brevo sandbox mode
- an explicit runtime approval checkpoint
- idempotency headers on Brevo requests

## Prospeo Email Enrichment Note

Prospeo's official `search-person` endpoint does not return email addresses. To comply with the recruiter's instruction and keep the pipeline on Prospeo only, the application uses Prospeo's `bulk-enrich-person` endpoint immediately after search and builds `VerifiedEmailRecord` objects from the returned `person.email` payloads.

## Testing

Run tests:

```bash
pytest
```

The suite includes:

- unit tests for normalization, dedupe, and personalization
- mocked integration tests for Ocean, Prospeo search, Prospeo enrichment, Brevo, and the full dry-run pipeline

## Interview Talking Points

- Why the architecture is modular but still intentionally single-process
- Why deterministic copy generation is a better internship MVP than another AI dependency
- Why Prospeo search and Prospeo enrichment are deliberately separated
- Why Brevo sandbox mode is the safest live-demo default
- How artifact persistence helps both debugging and demo resilience

## Known Tradeoffs

- Ocean similar-company request payloads can vary by account context, so an override hook is included.
- Prospeo search and Prospeo enrichment are distinct paid API steps, so bounded result sets matter for both runtime and credit usage.
- Live sending through Brevo depends on sender verification, account policy, and deliverability setup.
