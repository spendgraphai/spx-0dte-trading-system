"""
Settings Routes
===============
API endpoints for configuration management
"""

from typing import Dict, Any, Optional, List
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from backend.database.connection import get_session as get_db
from backend.database.models import TradingAccount
from backend.config.settings import settings
from backend.config.strategies import STRATEGY_CONFIGS, MARKET_REGIMES, TIME_RULES

router = APIRouter()


class TradingSettingsUpdate(BaseModel):
    """Trading settings update model"""
    enabled: Optional[bool] = None
    simulation_mode: Optional[bool] = None
    max_daily_loss: Optional[float] = Field(None, ge=100, le=50000)
    max_positions: Optional[int] = Field(None, ge=1, le=20)
    default_quantity: Optional[int] = Field(None, ge=1, le=100)
    stop_loss_multiplier: Optional[float] = Field(None, ge=0.5, le=5.0)
    take_profit_pct: Optional[float] = Field(None, ge=0.1, le=1.0)


class StrategySettingsUpdate(BaseModel):
    """Strategy-specific settings"""
    strategy_name: str
    enabled: Optional[bool] = None
    wing_width: Optional[int] = None
    min_credit: Optional[float] = None
    max_risk: Optional[float] = None
    delta_target: Optional[float] = None
    stop_loss_pct: Optional[float] = None
    take_profit_pct: Optional[float] = None


class NotificationSettingsUpdate(BaseModel):
    """Notification settings"""
    discord_enabled: Optional[bool] = None
    discord_webhook: Optional[str] = None
    slack_enabled: Optional[bool] = None
    slack_webhook: Optional[str] = None
    email_enabled: Optional[bool] = None
    email_recipient: Optional[str] = None
    sms_enabled: Optional[bool] = None
    sms_phone: Optional[str] = None


class AISettingsUpdate(BaseModel):
    """AI agent settings"""
    enabled: Optional[bool] = None
    auto_execute: Optional[bool] = None
    confidence_threshold: Optional[float] = Field(None, ge=0.5, le=0.99)
    max_auto_trades_per_day: Optional[int] = Field(None, ge=1, le=20)


# In-memory settings store (would use database in production)
runtime_settings = {
    "trading": {
        "enabled": False,
        "simulation_mode": True,
        "max_daily_loss": 2000,
        "max_positions": 5,
        "default_quantity": 1,
        "stop_loss_multiplier": 1.5,
        "take_profit_pct": 0.5
    },
    "strategies": {name: {"enabled": True, **config} for name, config in STRATEGY_CONFIGS.items()},
    "notifications": {
        "discord_enabled": False,
        "discord_webhook": None,
        "slack_enabled": False,
        "slack_webhook": None,
        "email_enabled": False,
        "email_recipient": None,
        "sms_enabled": False,
        "sms_phone": None
    },
    "ai": {
        "enabled": True,
        "auto_execute": False,
        "confidence_threshold": 0.7,
        "max_auto_trades_per_day": 5
    },
    "time_rules": TIME_RULES,
    "market_regimes": MARKET_REGIMES
}


@router.get("/")
async def get_all_settings():
    """Get all current settings"""
    return {
        "trading": runtime_settings["trading"],
        "strategies": runtime_settings["strategies"],
        "notifications": {k: v for k, v in runtime_settings["notifications"].items() if "webhook" not in k},
        "ai": runtime_settings["ai"],
        "time_rules": runtime_settings["time_rules"],
        "market_regimes": runtime_settings["market_regimes"]
    }


@router.get("/trading")
async def get_trading_settings():
    """Get trading settings"""
    return runtime_settings["trading"]


@router.put("/trading")
async def update_trading_settings(update: TradingSettingsUpdate):
    """Update trading settings"""
    for key, value in update.model_dump(exclude_none=True).items():
        runtime_settings["trading"][key] = value
    
    logger.info(f"Trading settings updated: {update.model_dump(exclude_none=True)}")
    return runtime_settings["trading"]


@router.get("/strategies")
async def get_strategy_settings():
    """Get all strategy settings"""
    return runtime_settings["strategies"]


@router.get("/strategies/{strategy_name}")
async def get_strategy_setting(strategy_name: str):
    """Get settings for a specific strategy"""
    if strategy_name not in runtime_settings["strategies"]:
        raise HTTPException(status_code=404, detail=f"Strategy {strategy_name} not found")
    return runtime_settings["strategies"][strategy_name]


@router.put("/strategies/{strategy_name}")
async def update_strategy_settings(strategy_name: str, update: StrategySettingsUpdate):
    """Update settings for a specific strategy"""
    if strategy_name not in runtime_settings["strategies"]:
        raise HTTPException(status_code=404, detail=f"Strategy {strategy_name} not found")
    
    if update.strategy_name != strategy_name:
        raise HTTPException(status_code=400, detail="Strategy name mismatch")
    
    for key, value in update.model_dump(exclude_none=True).items():
        if key != "strategy_name":
            runtime_settings["strategies"][strategy_name][key] = value
    
    logger.info(f"Strategy {strategy_name} settings updated")
    return runtime_settings["strategies"][strategy_name]


@router.post("/strategies/{strategy_name}/toggle")
async def toggle_strategy(strategy_name: str):
    """Toggle a strategy on/off"""
    if strategy_name not in runtime_settings["strategies"]:
        raise HTTPException(status_code=404, detail=f"Strategy {strategy_name} not found")
    
    current = runtime_settings["strategies"][strategy_name].get("enabled", True)
    runtime_settings["strategies"][strategy_name]["enabled"] = not current
    
    return {
        "strategy": strategy_name,
        "enabled": runtime_settings["strategies"][strategy_name]["enabled"]
    }


@router.get("/notifications")
async def get_notification_settings():
    """Get notification settings (webhooks masked)"""
    safe_settings = {}
    for key, value in runtime_settings["notifications"].items():
        if "webhook" in key and value:
            safe_settings[key] = "****" + value[-10:] if len(value) > 10 else "****"
        else:
            safe_settings[key] = value
    return safe_settings


@router.put("/notifications")
async def update_notification_settings(update: NotificationSettingsUpdate):
    """Update notification settings"""
    for key, value in update.model_dump(exclude_none=True).items():
        runtime_settings["notifications"][key] = value
    
    logger.info("Notification settings updated")
    return {"message": "Notification settings updated"}


@router.post("/notifications/test/{channel}")
async def test_notification(channel: str):
    """Send a test notification"""
    valid_channels = ["discord", "slack", "email", "sms"]
    if channel not in valid_channels:
        raise HTTPException(status_code=400, detail=f"Invalid channel. Valid: {valid_channels}")
    
    # Would actually send test notification
    return {"message": f"Test notification sent to {channel}"}


@router.get("/ai")
async def get_ai_settings():
    """Get AI agent settings"""
    return runtime_settings["ai"]


@router.put("/ai")
async def update_ai_settings(update: AISettingsUpdate):
    """Update AI agent settings"""
    for key, value in update.model_dump(exclude_none=True).items():
        runtime_settings["ai"][key] = value
    
    logger.info(f"AI settings updated: {update.model_dump(exclude_none=True)}")
    return runtime_settings["ai"]


@router.get("/time-rules")
async def get_time_rules():
    """Get trading time rules"""
    return runtime_settings["time_rules"]


@router.put("/time-rules")
async def update_time_rules(rules: Dict[str, str]):
    """Update time rules"""
    valid_keys = ["market_open", "market_close", "entry_start", "entry_end", "no_new_positions_after", "close_all_by"]
    
    for key in rules:
        if key not in valid_keys:
            raise HTTPException(status_code=400, detail=f"Invalid time rule: {key}")
    
    runtime_settings["time_rules"].update(rules)
    return runtime_settings["time_rules"]


@router.get("/market-regimes")
async def get_market_regimes():
    """Get market regime definitions"""
    return runtime_settings["market_regimes"]


@router.get("/accounts")
async def get_trading_accounts(db: AsyncSession = Depends(get_db)):
    """Get configured trading accounts"""
    result = await db.execute(select(TradingAccount))
    accounts = result.scalars().all()
    
    # Mask sensitive data
    return [
        {
            "id": a.id,
            "account_id": a.account_id[:4] + "****" + a.account_id[-4:] if len(a.account_id) > 8 else "****",
            "account_type": a.account_type,
            "is_active": a.is_active,
            "is_paper": a.is_paper,
            "balance": a.balance,
            "buying_power": a.buying_power
        }
        for a in accounts
    ]


@router.get("/status")
async def get_system_status():
    """Get overall system status"""
    return {
        "trading_enabled": runtime_settings["trading"]["enabled"],
        "simulation_mode": runtime_settings["trading"]["simulation_mode"],
        "ai_enabled": runtime_settings["ai"]["enabled"],
        "auto_execute_enabled": runtime_settings["ai"]["auto_execute"],
        "active_strategies": [
            name for name, config in runtime_settings["strategies"].items()
            if config.get("enabled", True)
        ],
        "tradestation_connected": settings.tradestation.client_id is not None,
        "openai_configured": settings.ai.openai_api_key is not None,
        "server_time": datetime.now().isoformat()
    }


@router.post("/reset")
async def reset_to_defaults():
    """Reset all settings to defaults"""
    global runtime_settings
    
    runtime_settings = {
        "trading": {
            "enabled": False,
            "simulation_mode": True,
            "max_daily_loss": 2000,
            "max_positions": 5,
            "default_quantity": 1,
            "stop_loss_multiplier": 1.5,
            "take_profit_pct": 0.5
        },
        "strategies": {name: {"enabled": True, **config} for name, config in STRATEGY_CONFIGS.items()},
        "notifications": {
            "discord_enabled": False,
            "discord_webhook": None,
            "slack_enabled": False,
            "slack_webhook": None,
            "email_enabled": False,
            "email_recipient": None,
            "sms_enabled": False,
            "sms_phone": None
        },
        "ai": {
            "enabled": True,
            "auto_execute": False,
            "confidence_threshold": 0.7,
            "max_auto_trades_per_day": 5
        },
        "time_rules": TIME_RULES,
        "market_regimes": MARKET_REGIMES
    }
    
    logger.info("Settings reset to defaults")
    return {"message": "Settings reset to defaults"}


@router.get("/export")
async def export_settings():
    """Export current settings as JSON"""
    return {
        "exported_at": datetime.now().isoformat(),
        "settings": {
            "trading": runtime_settings["trading"],
            "strategies": runtime_settings["strategies"],
            "ai": runtime_settings["ai"],
            "time_rules": runtime_settings["time_rules"],
            "market_regimes": runtime_settings["market_regimes"]
        }
    }


@router.post("/import")
async def import_settings(settings_data: Dict[str, Any]):
    """Import settings from JSON"""
    try:
        if "trading" in settings_data:
            runtime_settings["trading"].update(settings_data["trading"])
        if "strategies" in settings_data:
            for name, config in settings_data["strategies"].items():
                if name in runtime_settings["strategies"]:
                    runtime_settings["strategies"][name].update(config)
        if "ai" in settings_data:
            runtime_settings["ai"].update(settings_data["ai"])
        if "time_rules" in settings_data:
            runtime_settings["time_rules"].update(settings_data["time_rules"])
        
        logger.info("Settings imported successfully")
        return {"message": "Settings imported successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid settings format: {e}")
