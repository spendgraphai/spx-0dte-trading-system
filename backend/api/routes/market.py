"""
Market Data Routes
=================
API endpoints for market data
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from loguru import logger

from backend.core import market_data, api_client

router = APIRouter()


@router.get("/snapshot")
async def get_market_snapshot():
    """Get current market snapshot"""
    return market_data.snapshot.to_dict()


@router.get("/quote/{symbol}")
async def get_quote(symbol: str):
    """Get quote for a specific symbol"""
    try:
        quote = await api_client.get_quote(symbol)
        return quote
    except Exception as e:
        logger.error(f"Error getting quote for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/spx")
async def get_spx_data():
    """Get SPX price and related data"""
    snapshot = market_data.snapshot
    return {
        "price": snapshot.spx_price,
        "bid": snapshot.spx_bid,
        "ask": snapshot.spx_ask,
        "change": snapshot.spx_change,
        "change_pct": snapshot.spx_change_pct,
        "timestamp": snapshot.timestamp.isoformat()
    }


@router.get("/vix")
async def get_vix_data():
    """Get VIX data"""
    snapshot = market_data.snapshot
    return {
        "level": snapshot.vix,
        "change": snapshot.vix_change,
        "regime": snapshot.volatility_regime,
        "timestamp": snapshot.timestamp.isoformat()
    }


@router.get("/levels")
async def get_technical_levels():
    """Get all technical levels"""
    levels = market_data.snapshot.levels
    return {
        "prior_day": {
            "high": levels.prior_high,
            "low": levels.prior_low,
            "close": levels.prior_close,
            "open": levels.prior_open
        },
        "pivot_points": {
            "pivot": levels.pivot,
            "r1": levels.r1,
            "r2": levels.r2,
            "r3": levels.r3,
            "s1": levels.s1,
            "s2": levels.s2,
            "s3": levels.s3
        },
        "camarilla": {
            "r3": levels.cam_r3,
            "r4": levels.cam_r4,
            "s3": levels.cam_s3,
            "s4": levels.cam_s4
        },
        "moving_averages": {
            "ema_9": levels.ema_9,
            "ema_21": levels.ema_21,
            "ema_50": levels.ema_50,
            "sma_200": levels.sma_200
        },
        "vwap": {
            "vwap": levels.vwap,
            "upper_1": levels.vwap_upper_1,
            "lower_1": levels.vwap_lower_1,
            "upper_2": levels.vwap_upper_2,
            "lower_2": levels.vwap_lower_2
        },
        "expected_move": {
            "move": levels.expected_move,
            "high": levels.em_high,
            "low": levels.em_low
        },
        "key_levels": {
            "nearest_support": market_data.get_nearest_support(),
            "nearest_resistance": market_data.get_nearest_resistance()
        }
    }


@router.get("/options/chain")
async def get_option_chain(
    underlying: str = "$SPX.X",
    expiration: Optional[str] = None,
    strike_range: int = Query(default=20, ge=5, le=50)
):
    """Get option chain"""
    try:
        chain = await api_client.get_option_chain(
            underlying,
            expiration=expiration,
            strike_range=strike_range
        )
        return chain
    except Exception as e:
        logger.error(f"Error getting option chain: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/options/expirations")
async def get_expirations(underlying: str = "$SPX.X"):
    """Get available option expirations"""
    try:
        expirations = await api_client.get_option_expirations(underlying)
        return {"expirations": expirations}
    except Exception as e:
        logger.error(f"Error getting expirations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/options/strikes")
async def get_strikes(
    underlying: str = "$SPX.X",
    expiration: str = Query(..., description="Expiration date YYYY-MM-DD")
):
    """Get available strikes for expiration"""
    try:
        strikes = await api_client.get_option_strikes(underlying, expiration)
        return {"strikes": strikes}
    except Exception as e:
        logger.error(f"Error getting strikes: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/bars/{symbol}")
async def get_bars(
    symbol: str,
    interval: str = "5",
    unit: str = "Minute",
    bars_back: int = Query(default=100, ge=10, le=500)
):
    """Get historical bars"""
    try:
        bars = await api_client.get_bars(symbol, interval, unit, bars_back)
        return {"bars": bars}
    except Exception as e:
        logger.error(f"Error getting bars: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/trend")
async def get_trend():
    """Get current market trend analysis"""
    snapshot = market_data.snapshot
    return {
        "trend": snapshot.trend,
        "volatility_regime": snapshot.volatility_regime,
        "spx_vs_ema9": "above" if snapshot.spx_price > snapshot.levels.ema_9 else "below",
        "spx_vs_vwap": "above" if snapshot.spx_price > snapshot.levels.vwap else "below",
        "within_expected_move": (
            snapshot.levels.em_low <= snapshot.spx_price <= snapshot.levels.em_high
        ),
        "distance_from_support": snapshot.spx_price - market_data.get_nearest_support(),
        "distance_from_resistance": market_data.get_nearest_resistance() - snapshot.spx_price
    }
