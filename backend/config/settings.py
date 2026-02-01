"""
SPX 0DTE Trading System - Configuration
========================================
Centralized configuration management using Pydantic Settings
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List, Optional
from functools import lru_cache


class TradeStationSettings(BaseSettings):
    """TradeStation API Configuration"""
    api_key: str = Field(default="", alias="TS_API_KEY")
    api_secret: str = Field(default="", alias="TS_API_SECRET")
    redirect_uri: str = Field(default="http://localhost:3000/callback", alias="TS_REDIRECT_URI")
    account_id: str = Field(default="", alias="TS_ACCOUNT_ID")
    
    # API Endpoints
    auth_url: str = "https://signin.tradestation.com/authorize"
    token_url: str = "https://signin.tradestation.com/oauth/token"
    api_base_url: str = "https://api.tradestation.com/v3"
    stream_url: str = "wss://api.tradestation.com/v3/marketdata/stream"


class TradingSettings(BaseSettings):
    """Trading Parameters"""
    # Mode
    paper_trading: bool = Field(default=True, alias="PAPER_TRADING")
    simulation_mode: bool = Field(default=True, alias="SIMULATION_MODE")
    
    # Symbols
    index_symbol: str = "$SPX.X"
    option_symbol: str = "SPXW"
    vix_symbol: str = "$VIX.X"
    
    # Risk Parameters
    max_daily_loss: float = Field(default=500.0, alias="MAX_DAILY_LOSS")
    max_position_size: int = Field(default=5, alias="MAX_POSITION_SIZE")
    max_open_positions: int = Field(default=3, alias="MAX_OPEN_POSITIONS")
    profit_target_pct: float = Field(default=50.0, alias="PROFIT_TARGET_PCT")
    stop_loss_pct: float = Field(default=100.0, alias="STOP_LOSS_PCT")
    
    # Trading Hours (EST)
    market_open: str = Field(default="09:30", alias="MARKET_OPEN")
    market_close: str = Field(default="16:00", alias="MARKET_CLOSE")
    no_new_trades_after: str = Field(default="15:30", alias="NO_NEW_TRADES_AFTER")
    
    # 0DTE Settings
    enable_0dte: bool = True
    dte_preference: List[int] = [0, 1, 2]
    
    # Strategy Defaults
    default_wing_width: int = 5
    default_delta_target: float = 0.10
    min_credit_threshold: float = 1.50


class AISettings(BaseSettings):
    """AI Agent Configuration"""
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    model: str = Field(default="gpt-4-turbo-preview", alias="AI_MODEL")
    enabled: bool = Field(default=True, alias="AI_ENABLED")
    temperature: float = 0.1
    max_tokens: int = 2000


class DatabaseSettings(BaseSettings):
    """Database Configuration"""
    url: str = Field(default="sqlite+aiosqlite:///./trading.db", alias="DATABASE_URL")
    echo: bool = False


class NotificationSettings(BaseSettings):
    """Notification Configuration"""
    discord_webhook: str = Field(default="", alias="DISCORD_WEBHOOK_URL")
    slack_webhook: str = Field(default="", alias="SLACK_WEBHOOK_URL")
    twilio_sid: str = Field(default="", alias="TWILIO_ACCOUNT_SID")
    twilio_token: str = Field(default="", alias="TWILIO_AUTH_TOKEN")
    twilio_from: str = Field(default="", alias="TWILIO_PHONE_FROM")
    twilio_to: str = Field(default="", alias="TWILIO_PHONE_TO")
    email_smtp: str = Field(default="", alias="EMAIL_SMTP_SERVER")
    email_user: str = Field(default="", alias="EMAIL_USERNAME")
    email_pass: str = Field(default="", alias="EMAIL_PASSWORD")
    email_to: str = Field(default="", alias="EMAIL_TO")


class SecuritySettings(BaseSettings):
    """Security Configuration"""
    jwt_secret: str = Field(default="change-this-secret-key", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire: int = Field(default=1440, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    cors_origins: List[str] = ["http://localhost:5173", "http://localhost:3000"]


class Settings(BaseSettings):
    """Main Settings - Combines all configuration"""
    tradestation: TradeStationSettings = TradeStationSettings()
    trading: TradingSettings = TradingSettings()
    ai: AISettings = AISettings()
    database: DatabaseSettings = DatabaseSettings()
    notifications: NotificationSettings = NotificationSettings()
    security: SecuritySettings = SecuritySettings()
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


# Global settings instance
settings = get_settings()
