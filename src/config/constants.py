"""Application-wide constants."""

DEFAULT_OCEAN_FIELDS = [
    "domain",
    "name",
    "legalName",
    "rootUrl",
    "description",
    "medias",
    "industries",
    "industryCategories",
    "linkedinIndustry",
    "companySize",
    "employeeCountOcean",
    "employeeCountLinkedin",
    "revenue",
    "yearFounded",
    "technologies",
    "technologyCategories",
    "locations",
    "updatedAt",
]

DEFAULT_PROSPEO_SENIORITIES = ["C-Suite", "Vice President"]

DEFAULT_REQUEST_TIMEOUT_SECONDS = 30
DEFAULT_MAX_RETRIES = 4
DEFAULT_BACKOFF_MULTIPLIER = 1.5
DEFAULT_MAX_BACKOFF_SECONDS = 30

DEFAULT_MAX_COMPANIES = 5
DEFAULT_MAX_PROSPECTS_PER_COMPANY = 2

DEFAULT_LOG_LEVEL = "INFO"
