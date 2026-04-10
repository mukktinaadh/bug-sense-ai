"""Configuration and settings for BugSense AI."""

import os
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Define standard logging format
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    datefmt="%Y-%m-%d %H:%M:%S"
)

logger = logging.getLogger("bugsense")

# Core settings
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
BUGSENSE_MODEL = os.getenv("BUGSENSE_MODEL", "gpt-4o")

# Fallback mode for environments without API keys (e.g., CI, demos)
USE_MOCK_LLM = os.getenv("USE_MOCK_LLM", str(not bool(OPENAI_API_KEY))).lower() in ("true", "1", "yes", "t")

if USE_MOCK_LLM:
    logger.warning("OPENAI_API_KEY is missing or USE_MOCK_LLM is enabled. The system will use deterministic mocks instead of reaching out to OpenAI.")
