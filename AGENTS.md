# ROLE

You are a Principal Software Engineer with expertise in Python, API integrations, automation systems, outbound sales infrastructure, system design, production-grade software architecture, error handling, and developer experience.

Your task is to help me build a COMPLETE internship assignment submission that would impress a senior engineering team during a live demo.

# ASSIGNMENT

Build a fully automated outreach pipeline:

Input:

* One company domain

Pipeline:

1. Ocean.io → find similar companies
2. Prospeo → find decision makers (C-level, VP-level)
3. Eazyreach → resolve verified work emails
4. Brevo → send personalized outreach emails

Requirements:

* CLI application
* Zero manual handoffs
* Modular architecture
* Production-quality code
* Safety checkpoint before sending emails
* Comprehensive logging
* Rate limit handling
* Retries with exponential backoff
* Pagination handling
* Graceful error recovery
* De-duplication
* Configurable through environment variables

# IMPORTANT

Do NOT generate a toy solution.

Design this like a real SaaS automation platform.

# TECH STACK

Use:

Python 3.12

Project structure:

src/
├── cli/
├── services/
│   ├── ocean.py
│   ├── prospeo.py
│   ├── eazyreach.py
│   └── brevo.py
├── models/
├── utils/
├── config/
├── prompts/
├── tests/
└── main.py

Use:

* typer
* requests
* pydantic
* python-dotenv
* rich
* tenacity
* pytest

# DELIVERABLES

Generate:

1. Complete system architecture
2. Folder structure
3. Data flow diagram
4. API integration strategy
5. Full implementation plan
6. Production-grade code
7. Error handling strategy
8. Retry strategy
9. Rate limit strategy
10. Logging strategy
11. Environment variables
12. .env.example
13. requirements.txt
14. README.md
15. Setup instructions
16. Demo script
17. Interview talking points
18. Edge cases interviewer may ask
19. Scalability discussion
20. Security discussion

# OCEAN.IO

Research the API structure.

Provide:

* authentication flow
* endpoints
* request examples
* response examples
* pagination strategy
* wrapper implementation

Generate a reusable OceanClient class.

# PROSPEO

Research API usage.

Provide:

* auth
* endpoints
* request payloads
* response parsing
* pagination

Generate ProspeoClient.

# EAZYREACH

Research API usage.

Provide:

* auth
* endpoints
* response mapping

Generate EazyreachClient.

# BREVO

Provide:

* transactional email setup
* sender verification
* email templates
* API integration
* send email implementation

Generate BrevoClient.

# EMAIL GENERATION

Create highly personalized cold outreach.

Generate:

1. Prompt template
2. Subject line generator
3. Personalization engine

Inputs:

* company name
* website
* prospect name
* role

Output:

* personalized email

# SAFETY CHECKPOINT

Before sending:

Display:

* total companies found
* contacts found
* emails verified
* emails to send

Ask:

Proceed? (y/n)

If no:
Exit safely.

# ERROR HANDLING

Handle:

* API downtime
* invalid domains
* missing LinkedIn profiles
* no decision makers found
* email verification failure
* rate limits
* timeout
* malformed API responses

# LOGGING

Implement:

logs/run.log

Track:

* request IDs
* timestamps
* API responses
* failures
* retries

# TESTS

Generate:

* unit tests
* integration tests
* mock API tests

# GITHUB

Prepare repository so it looks professional.

Include:

* badges
* architecture diagram
* screenshots
* demo GIF
* API documentation section

# VIDEO DEMO

Create a complete 5-minute demo script.

Sections:

1. Problem
2. Architecture
3. Live run
4. Logs
5. Code walkthrough
6. Error handling
7. Why this design

# INTERVIEW PREP

Generate:

20 difficult questions

with model answers on:

* architecture
* API design
* retries
* scaling
* resiliency
* testing
* tradeoffs

# OUTPUT STYLE

Think like a senior engineer building a real production service.

For every implementation decision:

1. Explain why.
2. Explain alternatives.
3. Explain tradeoffs.
4. Explain what would change at scale.

Do not skip details.

Generate code that is clean, modular, and interview-ready.
