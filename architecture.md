# Automated Outreach Pipeline Architecture v2

## Executive Summary

This project implements a production-style, CLI-driven outreach pipeline that accepts one company domain and executes four provider-backed stages:

1. Ocean.io discovers similar companies.
2. Prospeo finds senior decision-makers.
3. Eazyreach resolves verified work emails.
4. Brevo sends deterministic personalized outreach emails.

The implementation is intentionally optimized for live-demo reliability:

- bounded result sets to control cost and runtime
- preflight validation before paid stages
- deterministic copy generation instead of another external AI dependency
- artifact persistence for replay and debugging
- strict checkpoint approval before sending
- low operational complexity with a single-process CLI

## Architectural Goals

- Zero manual handoffs between stages
- Modular provider adapters
- Production-grade logging and retries
- Safe demo defaults
- Clear failure boundaries
- Easy future migration to a worker-based system

## High-Level Components

### CLI Layer

The CLI accepts the seed domain and optional flags such as `--dry-run`. It configures settings, logging, and the top-level orchestrator.

### Orchestrator

The orchestrator owns the stage order, preflight checks, artifact persistence, and graceful failure handling.

### Provider Adapters

Each provider is wrapped in a small adapter:

- `OceanClient`
- `ProspeoClient`
- `EazyreachClient`
- `BrevoClient`

These adapters use a shared `HttpClient` for retries, header-aware backoff, and structured request logging.

### Shared Utilities

- domain normalization
- response normalization
- de-duplication
- rate-limit parsing
- artifact persistence
- structured JSON logging

## Execution Flow

```mermaid
flowchart TD
    A["CLI input"] --> B["Normalize domain"]
    B --> C["Preflight validation"]
    C --> D["Persist run context"]
    D --> E["Ocean warmup"]
    E --> F["Ocean similar company search"]
    F --> G["Deduplicate and cap companies"]
    G --> H["Prospeo decision-maker search"]
    H --> I["Deduplicate and cap prospects"]
    I --> J["Eazyreach email resolution"]
    J --> K["Deterministic personalization"]
    K --> L["Safety checkpoint"]
    L -->|approved| M["Brevo send or sandbox send"]
    L -->|rejected or dry-run| N["Skip sending"]
    M --> O["Persist final report"]
    N --> O
```

## Provider Strategy

### Ocean.io

The implementation uses the documented `warmup` and `search companies v3` endpoints, with a configurable payload override because Ocean’s public docs do not clearly expose every filter shape in machine-readable form. This keeps the default integration real while preserving a clean escape hatch for account-specific schemas.

### Prospeo

The implementation uses the documented `search-person` endpoint with `company.websites.include` and `person_seniority.include` filters. Results are normalized immediately and capped per company.

### Eazyreach

Because the public documentation exposed to browsing does not reveal a complete email-resolution contract, the implementation isolates Eazyreach behind a configurable adapter. The rest of the pipeline remains stable even if the exact request/response schema changes.

### Brevo

The implementation uses the documented transactional email endpoint with:

- sandbox support
- idempotency headers
- optional template mode
- inline HTML/text by default

## Data Persistence

Every run writes artifacts under:

`data/runs/<run_id>/`

This includes:

- run context
- preflight checks
- provider raw payloads
- normalized companies
- normalized prospects
- verified emails
- prepared outreach drafts
- send results
- final report

## Reliability Strategy

### Retries

The shared `HttpClient` retries:

- timeouts
- transport exceptions
- `429`
- `5xx`

Backoff is exponential with jitter and respects `Retry-After`-style headers where available.

### Rate Limits

The shared client extracts provider-specific rate-limit headers and logs them on every response. This makes throttling visible during a demo and easier to extend later.

### Graceful Failure

- Blocking failures stop early during preflight.
- Per-prospect enrichment failures are isolated and logged.
- Dry-run mode never reaches delivery.
- Sending is protected by a manual confirmation checkpoint.

## Why This Design Is Interview-Ready

- It is modular without being overbuilt.
- It uses real integrations where public documentation is strong.
- It isolates undocumented or unstable contracts behind narrow seams.
- It demonstrates engineering judgment around safety, cost, and compliance.
- It leaves an obvious path to future scaling without dragging distributed-systems complexity into the internship MVP.
