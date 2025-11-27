"""
Configuration management for Personal Finance Agent
Uses environment variables with sensible defaults
"""
import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

# Load .env file if it exists
load_dotenv()

class Config:
    """Centralized configuration for the agent system"""
    
    # Base paths
    BASE_DIR = Path(__file__).parent.parent
    DATA_DIR = BASE_DIR / "Dataset"
    OUTPUT_DIR = BASE_DIR / "output"
    MEMORY_DIR = BASE_DIR / "memory"
    TEMPLATES_DIR = BASE_DIR / "templates"
    
    # Memory storage
    MEMORY_STORE_PATH = MEMORY_DIR / "memory_store.json"
    FEEDBACK_STORE_PATH = MEMORY_DIR / "feedback_store.json"
    
    # API Keys
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
    GOOGLE_VISION_API_KEY: Optional[str] = os.getenv("GOOGLE_VISION_API_KEY")
    
    # Email configuration
    EMAIL_IMAP_SERVER: str = os.getenv("EMAIL_IMAP_SERVER", "imap.gmail.com")
    EMAIL_ADDRESS: Optional[str] = os.getenv("EMAIL_ADDRESS")
    EMAIL_PASSWORD: Optional[str] = os.getenv("EMAIL_PASSWORD")
    
    # Feature flags
    USE_GEMINI: bool = os.getenv("USE_GEMINI", "false").lower() == "true"
    USE_VISION_API: bool = os.getenv("USE_VISION_API", "false").lower() == "true"
    USE_EMAIL_INGESTION: bool = os.getenv("USE_EMAIL_INGESTION", "false").lower() == "true"
    
    # Model configuration
    CATEGORIZATION_CONFIDENCE_THRESHOLD: float = float(os.getenv("CAT_CONFIDENCE_THRESHOLD", "0.7"))
    FORECAST_HORIZON_MONTHS: int = int(os.getenv("FORECAST_HORIZON_MONTHS", "3"))
    
    # Observability
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    ENABLE_METRICS: bool = os.getenv("ENABLE_METRICS", "true").lower() == "true"
    ENABLE_TRACING: bool = os.getenv("ENABLE_TRACING", "true").lower() == "true"
    
    # Report generation
    REPORT_FORMAT: str = os.getenv("REPORT_FORMAT", "markdown")  # markdown or pdf
    INCLUDE_CHARTS: bool = os.getenv("INCLUDE_CHARTS", "true").lower() == "true"
    
    # Anomaly detection thresholds
    SPIKE_THRESHOLD_SIGMA: float = float(os.getenv("SPIKE_THRESHOLD_SIGMA", "2.5"))
    DUPLICATE_TIME_WINDOW_HOURS: int = int(os.getenv("DUPLICATE_TIME_WINDOW_HOURS", "24"))
    
    @classmethod
    def ensure_directories(cls):
        """Ensure all required directories exist"""
        cls.DATA_DIR.mkdir(exist_ok=True)
        cls.OUTPUT_DIR.mkdir(exist_ok=True)
        cls.MEMORY_DIR.mkdir(exist_ok=True)
        cls.TEMPLATES_DIR.mkdir(exist_ok=True)
    
    @classmethod
    def validate(cls):
        """Validate configuration and warn about missing optional settings"""
        issues = []
        
        if cls.USE_GEMINI and not cls.GEMINI_API_KEY:
            issues.append("USE_GEMINI is enabled but GEMINI_API_KEY is not set")
        
        if cls.USE_VISION_API and not cls.GOOGLE_VISION_API_KEY:
            issues.append("USE_VISION_API is enabled but GOOGLE_VISION_API_KEY is not set")
        
        if cls.USE_EMAIL_INGESTION and (not cls.EMAIL_ADDRESS or not cls.EMAIL_PASSWORD):
            issues.append("USE_EMAIL_INGESTION is enabled but EMAIL credentials are not set")
        
        return issues

# Initialize directories on import
Config.ensure_directories()

