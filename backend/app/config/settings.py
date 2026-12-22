from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "ProposIQ"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    MONGODB_URL: str
    DATABASE_NAME: str
    MONGODB_MAX_POOL_SIZE: int = 50
    MONGODB_MIN_POOL_SIZE: int = 10

    HF_TOKEN: str = ""

    QDRANT_URL: str = ""
    QDRANT_API_KEY: str = ""
    QDRANT_COLLECTION_PROPOSALS: str = "proposal_examples"
    QDRANT_COLLECTION_INDUSTRY: str = "industry_knowledge"
    QDRANT_COLLECTION_TECH: str = "technology_knowledge"
    QDRANT_COLLECTION_PRICING: str = "pricing_data"
    QDRANT_COLLECTION_CASE_STUDIES: str = "case_studies"
    QDRANT_COLLECTION_BEST_PRACTICES: str = "best_practices"
    QDRANT_COLLECTION_AUTOMATION: str = "automation_patterns"
    QDRANT_COLLECTION_COMPLIANCE: str = "compliance_standards"

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    PASSWORD_BCRYPT_ROUNDS: int = 12

    LLM_PROVIDER: str = "groq"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_FAST_MODEL: str = "llama-3.1-8b-instant"

    OPENAI_API_KEY: str = ""

    NVIDIA_API_KEY: str = ""
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    NVIDIA_MODEL: str = "nvidia/llama-3.3-nemotron-super-49b-v1.5"
    NVIDIA_FAST_MODEL: str = "nvidia/llama-3.3-nemotron-super-49b-v1.5"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.6-flash"

    CEREBRAS_API_KEY: str = ""
    CEREBRAS_MODEL: str = "gpt-oss-120b"
    CEREBRAS_BASE_URL: str = "https://api.cerebras.ai/v1"

    EMBEDDING_PROVIDER: str = "fastembed"

    ENABLE_LLM_CACHE: bool = True
    ENABLE_EMBEDDING_CACHE: bool = True
    ENABLE_RAG_CACHE: bool = True
    REDIS_URL: str = ""

    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""

    STRIPE_PRICE_STARTER_MONTHLY: str = ""
    STRIPE_PRICE_STARTER_YEARLY: str = ""
    STRIPE_PRICE_PROFESSIONAL_MONTHLY: str = ""
    STRIPE_PRICE_PROFESSIONAL_YEARLY: str = ""
    STRIPE_PRICE_ENTERPRISE_MONTHLY: str = ""
    STRIPE_PRICE_ENTERPRISE_YEARLY: str = ""

    BILLING_SUCCESS_URL: str = "http://localhost:5173/billing?billing=success"
    BILLING_CANCEL_URL: str = "http://localhost:5173/billing?billing=canceled"
    BILLING_PORTAL_URL: str = "http://localhost:5173/billing"

    SENDGRID_API_KEY: str = ""
    FROM_EMAIL: str = "noreply@proposiq.ai"

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    RATE_LIMIT_PER_USER: int = 100
    RATE_LIMIT_PER_ORG: int = 1000
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    ENABLE_ACTIVITY_EVENTS: bool = True
    ENABLE_USAGE_METERING: bool = True

    MAX_UPLOAD_SIZE_MB: int = 10
    UPLOAD_DIR: str = "uploads"
    STORAGE_BACKEND: str = "local"
    DEFAULT_LOGO_PATH: str = "app/assets/logo.png"
    DEFAULT_CURRENCY: str = "INR"
    ENABLE_DIAGRAMS_APPENDIX: bool = True
    S3_BUCKET: str = ""
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""
    S3_REGION: str = "us-east-1"
    S3_ENDPOINT: str = ""

    ACCOUNT_LOCKOUT_ATTEMPTS: int = 5
    ACCOUNT_LOCKOUT_MINUTES: int = 30
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30
    EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES: int = 1440

    SECURITY_HEADERS_ENABLED: bool = True

    # Token budget per writer batch (input tokens).  Set conservatively for the
    # current provider's limits (e.g. Groq free-tier ~8K TPM) but make it easy
    # to raise when switching to a paid provider with higher limits.
    WRITER_TARGET_INPUT_TOKENS: int = 5000

    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    ENABLE_AUDIT_LOG: bool = True
    INLINE_GENERATION: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
