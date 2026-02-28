"""
Global settings and configuration
Loads from environment variables
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Settings:
    """Application-wide settings"""
    
    # Base paths
    BASE_DIR = Path(__file__).parent.parent.absolute()
    DATA_DIR = BASE_DIR / "data"
    LOGS_DIR = BASE_DIR / "logs"
    REPORTS_DIR = BASE_DIR / "reports"
    
    # Angel One API Credentials
    ANGEL_API_KEY = os.getenv("ANGEL_API_KEY")
    ANGEL_CLIENT_ID = os.getenv("ANGEL_CLIENT_ID")
    ANGEL_PASSWORD = os.getenv("ANGEL_PASSWORD")
    ANGEL_TOTP_SECRET = os.getenv("ANGEL_TOTP_SECRET")
    
    # Telegram (Optional)
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
    
    # Trading Configuration
    MODE = os.getenv("MODE", "paper")  # 'paper' or 'live'
    CAPITAL = float(os.getenv("CAPITAL", 100000))
    RISK_PER_TRADE = float(os.getenv("RISK_PER_TRADE", 0.02))
    
    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    
    # NIFTY Configuration
    LOT_SIZE = 50  # NIFTY lot size
    SYMBOL = "NIFTY 50"
    EXCHANGE = "NSE"
    INSTRUMENT_TOKEN = "99926000"  # NIFTY 50 token
    
    # File paths
    TRADES_LOG = LOGS_DIR / "trades" / "trades.json"
    SIGNALS_LOG = LOGS_DIR / "signals" / "signals.json"
    ERROR_LOG = LOGS_DIR / "errors" / "error.log"
    BOT_LOG = LOGS_DIR / "bot.log"
    
    @classmethod
    def validate(cls):
        """Validate that all required settings are present"""
        required = [
            "ANGEL_API_KEY",
            "ANGEL_CLIENT_ID",
            "ANGEL_PASSWORD",
            "ANGEL_TOTP_SECRET"
        ]
        
        missing = []
        for key in required:
            if not getattr(cls, key):
                missing.append(key)
        
        if missing:
            raise ValueError(
                f"Missing required environment variables: {', '.join(missing)}\n"
                f"Please copy .env.example to .env and fill in your credentials"
            )
        
        return True
    
    @classmethod
    def is_paper_mode(cls):
        """Check if running in paper trading mode"""
        return cls.MODE.lower() == "paper"
    
    @classmethod
    def is_live_mode(cls):
        """Check if running in live trading mode"""
        return cls.MODE.lower() == "live"
    
    @classmethod
    def create_directories(cls):
        """Create necessary directories if they don't exist"""
        dirs = [
            cls.DATA_DIR / "historical",
            cls.DATA_DIR / "cache",
            cls.DATA_DIR / "backtest_results",
            cls.LOGS_DIR / "trades",
            cls.LOGS_DIR / "signals",
            cls.LOGS_DIR / "errors",
            cls.LOGS_DIR / "performance",
            cls.REPORTS_DIR / "daily",
            cls.REPORTS_DIR / "weekly",
            cls.REPORTS_DIR / "monthly"
        ]
        
        for dir_path in dirs:
            dir_path.mkdir(parents=True, exist_ok=True)

# Global settings instance
settings = Settings()

# Create directories on import
settings.create_directories()