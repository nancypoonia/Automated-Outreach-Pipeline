# Automated Outreach Pipeline

Production-style CLI pipeline for discovering similar companies, finding decision-makers, resolving verified work emails, and preparing or sending personalized outreach emails.

## What This Project Does

Input:

- one seed company domain

Pipeline:

1. Ocean.io finds similar companies
2. Prospeo finds C-level and VP-level decision-makers
3. Eazyreach resolves verified work emails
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
- Eazyreach API access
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
- `EAZYREACH_API_BASE_URL` and `EAZYREACH_EMAIL_ENDPOINT_PATH` are intentionally explicit because the public docs do not expose a stable email-resolution contract.
- `OCEAN_SEARCH_PAYLOAD_OVERRIDE` exists as a reliability valve if your Ocean account expects a different filter payload shape.

## Usage

Run a normal pipeline:

```bash
python src/main.py company.com
```

Run a dry run without sending:

```bash
python src/main.py apple.com --dry-run
```

## Preflight Checks

Before the pipeline runs, it validates:

- normalized seed domain
- artifact directory setup
- Ocean credentials
- Prospeo credentials
- Eazyreach adapter configuration
- Brevo credentials and sender settings for live-send mode

## Artifact Layout

Each run produces a timestamp-independent UUID directory:

```text
data/runs/<run_id>/
├── 01_run_context.json
├── 02_preflight.json
├── 03_ocean_warmup.json
├── 04_ocean_search_raw.json
├── 05_companies.json
├── 06_prospeo_search_raw.json
├── 07_prospects.json
├── 08_eazyreach_failures.json
├── 09_verified_emails.json
├── 10_prepared_outreach.json
├── 11_send_results.json
└── 12_report.json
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

## Eazyreach Adapter Note

The Eazyreach integration is intentionally isolated behind a clean adapter because the public docs visible during implementation exposed high-level API primitives but not a stable public email-reveal contract. You can configure:

- auth header name
- auth token prefix
- endpoint path
- request payload template
- response email path
- response status path

That keeps the rest of the pipeline stable even if the Eazyreach contract changes.

## Testing

Run tests:

```bash
pytest
```

The suite includes:

- unit tests for normalization, dedupe, personalization, and Eazyreach heuristics
- mocked integration tests for Ocean, Prospeo, Brevo, and the full dry-run pipeline

## Interview Talking Points

- Why the architecture is modular but still intentionally single-process
- Why deterministic copy generation is a better internship MVP than another AI dependency
- Why Eazyreach was isolated behind a configurable adapter
- Why Brevo sandbox mode is the safest live-demo default
- How artifact persistence helps both debugging and demo resilience

## Known Tradeoffs

- Ocean similar-company request payloads can vary by account context, so an override hook is included.
- Eazyreach’s exact public email-resolution contract is not assumed; configuration drives the adapter.
- Live sending through Brevo depends on sender verification, account policy, and deliverability setup.
