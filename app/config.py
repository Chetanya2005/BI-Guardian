import os
from dotenv import load_dotenv

load_dotenv()

DATA_MODE = os.getenv("DATA_MODE", "sample")        # sample | live
USE_AI = os.getenv("USE_AI", "false").lower() == "true"
AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").lower()   # gemini | claude

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
AI_MODEL = os.getenv("AI_MODEL", "claude-sonnet-5-5")

TENANT_ID = os.getenv("TENANT_ID", "")
CLIENT_ID = os.getenv("CLIENT_ID", "")
CLIENT_SECRET = os.getenv("CLIENT_SECRET", "")

# Detection thresholds
SLOW_REFRESH_FACTOR = 2.0      # slower than 2x the average = warning
CAPACITY_WARN_PCT = 80
CAPACITY_CRITICAL_PCT = 95

# Report (.pbix) checks - common best-practice guidelines
REPORT_VISUALS_WARN = 20
REPORT_VISUALS_CRIT = 35
REPORT_SLICERS_WARN = 8
REPORT_TABLES_WARN = 4
REPORT_PAGES_WARN = 20

# Data quality checks (imported tables)
QUALITY_MISSING_WARN = 5      # % of empty cells in a column
QUALITY_MISSING_CRIT = 30
QUALITY_DUP_CRIT_PCT = 10     # % duplicate rows
