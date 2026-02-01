"""
Market Data Service
==================
Real-time and historical market data management
"""

import asyncio
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
import pandas as pd
import numpy as np
from loguru import logger

from backend.core.tradestation_api import api_client
from backend.config.settings import settings


@dataclass
class TechnicalLevels:
    """Container for key technical levels"""
    # Prior day levels
    prior_high: float = 0.0
    prior_low: float = 0.0
    prior_close: float = 0.0
    prior_open: float = 0.0
    
    # Today's levels
    today_open: float = 0.0
    today_high: float = 0.0
    today_low: float = 0.0
    
    # Pivot points
    pivot: float = 0.0
    r1: float = 0.0
    r2: float = 0.0
    r3: float = 0.0
    s1: float = 0.0
    s2: float = 0.0
    s3: float = 0.0
    
    # Camarilla pivots
    cam_r3: float = 0.0
    cam_r4: float = 0.0
    cam_s3: float = 0.0
    cam_s4: float = 0.0
    
    # Moving averages
    ema_9: float = 0.0
    ema_21: float = 0.0
    ema_50: float = 0.0
    sma_200: float = 0.0
    
    # VWAP
    vwap: float = 0.0
    vwap_upper_1: float = 0.0
    vwap_lower_1: float = 0.0
    vwap_upper_2: float = 0.0
    vwap_lower_2: float = 0.0
    
    # Expected move
    expected_move: float = 0.0
    em_high: float = 0.0
    em_low: float = 0.0


@dataclass
class MarketSnapshot:
    """Current market state snapshot"""
    timestamp: datetime = field(default_factory=datetime.now)
    
    # SPX data
    spx_price: float = 0.0
    spx_bid: float = 0.0
    spx_ask: float = 0.0
    spx_change: float = 0.0
    spx_change_pct: float = 0.0
    
    # VIX data
    vix: float = 0.0
    vix_change: float = 0.0
    
    # Technical levels
    levels: TechnicalLevels = field(default_factory=TechnicalLevels)
    
    # Market regime
    trend: str = "NEUTRAL"  # BULLISH, BEARISH, NEUTRAL
    volatility_regime: str = "NORMAL"  # LOW, NORMAL, HIGH, EXTREME
    
    # Option chain (subset)
    atm_iv: float = 0.0
    put_call_ratio: float = 1.0
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for API/frontend"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "spx": {
                "price": self.spx_price,
                "bid": self.spx_bid,
                "ask": self.spx_ask,
                "change": self.spx_change,
                "change_pct": self.spx_change_pct
            },
            "vix": {
                "level": self.vix,
                "change": self.vix_change
            },
            "levels": {
                "prior_high": self.levels.prior_high,
                "prior_low": self.levels.prior_low,
                "prior_close": self.levels.prior_close,
                "pivot": self.levels.pivot,
                "r1": self.levels.r1,
                "r2": self.levels.r2,
                "r3": self.levels.r3,
                "s1": self.levels.s1,
                "s2": self.levels.s2,
                "s3": self.levels.s3,
                "vwap": self.levels.vwap,
                "ema_9": self.levels.ema_9,
                "ema_21": self.levels.ema_21,
                "expected_move_high": self.levels.em_high,
                "expected_move_low": self.levels.em_low
            },
            "trend": self.trend,
            "volatility_regime": self.volatility_regime,
            "atm_iv": self.atm_iv,
            "put_call_ratio": self.put_call_ratio
        }


class MarketDataService:
    """
    Centralized market data service
    
    Responsibilities:
    - Fetch and cache market data
    - Calculate technical levels
    - Determine market regime
    - Provide real-time updates via callbacks
    """
    
    def __init__(self):
        self.api = api_client
        self.snapshot = MarketSnapshot()
        self._callbacks: List[Callable] = []
        self._running = False
        self._bars_cache: Dict[str, pd.DataFrame] = {}
        
    async def initialize(self):
        """Initialize market data service"""
        logger.info("Initializing market data service...")
        
        # Load historical bars for technical analysis
        await self._load_historical_data()
        
        # Get initial snapshot
        await self.update_snapshot()
        
        logger.info(f"Market data initialized. SPX: {self.snapshot.spx_price:.2f}, VIX: {self.snapshot.vix:.2f}")
    
    async def _load_historical_data(self):
        """Load historical bars for technical analysis"""
        try:
            # Get daily bars for longer-term MAs
            daily_bars = await self.api.get_bars(
                "$SPX.X", interval="1", unit="Daily", bars_back=250
            )
            if daily_bars:
                self._bars_cache["daily"] = self._bars_to_dataframe(daily_bars)
            
            # Get 5-minute bars for intraday analysis
            intraday_bars = await self.api.get_bars(
                "$SPX.X", interval="5", unit="Minute", bars_back=200
            )
            if intraday_bars:
                self._bars_cache["5min"] = self._bars_to_dataframe(intraday_bars)
                
        except Exception as e:
            logger.error(f"Error loading historical data: {e}")
    
    def _bars_to_dataframe(self, bars: List[Dict]) -> pd.DataFrame:
        """Convert API bars to DataFrame"""
        df = pd.DataFrame(bars)
        if not df.empty:
            df['TimeStamp'] = pd.to_datetime(df['TimeStamp'])
            df = df.rename(columns={
                'TimeStamp': 'timestamp',
                'Open': 'open',
                'High': 'high', 
                'Low': 'low',
                'Close': 'close',
                'TotalVolume': 'volume'
            })
            df = df.set_index('timestamp')
        return df
    
    async def update_snapshot(self) -> MarketSnapshot:
        """Update complete market snapshot"""
        try:
            # Fetch SPX and VIX quotes in parallel
            spx_quote, vix_quote = await asyncio.gather(
                self.api.get_quote("$SPX.X"),
                self.api.get_quote("$VIX.X"),
                return_exceptions=True
            )
            
            # Update SPX data
            if isinstance(spx_quote, dict):
                self.snapshot.spx_price = float(spx_quote.get("Last", 0))
                self.snapshot.spx_bid = float(spx_quote.get("Bid", 0))
                self.snapshot.spx_ask = float(spx_quote.get("Ask", 0))
                self.snapshot.spx_change = float(spx_quote.get("NetChange", 0))
                self.snapshot.spx_change_pct = float(spx_quote.get("NetChangePct", 0))
            
            # Update VIX data
            if isinstance(vix_quote, dict):
                self.snapshot.vix = float(vix_quote.get("Last", 20))
                self.snapshot.vix_change = float(vix_quote.get("NetChange", 0))
            
            # Update technical levels
            await self._update_technical_levels()
            
            # Determine market regime
            self._determine_market_regime()
            
            # Update timestamp
            self.snapshot.timestamp = datetime.now()
            
            # Notify callbacks
            await self._notify_callbacks()
            
        except Exception as e:
            logger.error(f"Error updating market snapshot: {e}")
        
        return self.snapshot
    
    async def _update_technical_levels(self):
        """Calculate all technical levels"""
        levels = self.snapshot.levels
        
        # Get daily data for prior day levels
        daily_df = self._bars_cache.get("daily")
        if daily_df is not None and len(daily_df) >= 2:
            prior_day = daily_df.iloc[-2]
            levels.prior_high = prior_day['high']
            levels.prior_low = prior_day['low']
            levels.prior_close = prior_day['close']
            levels.prior_open = prior_day['open']
            
            # Today's OHLC (if available)
            today = daily_df.iloc[-1]
            levels.today_open = today['open']
            levels.today_high = today['high']
            levels.today_low = today['low']
        
        # Calculate pivot points
        self._calculate_pivot_points(levels)
        
        # Calculate Camarilla pivots
        self._calculate_camarilla_pivots(levels)
        
        # Calculate moving averages
        self._calculate_moving_averages(levels)
        
        # Calculate VWAP
        await self._calculate_vwap(levels)
        
        # Calculate expected move
        self._calculate_expected_move(levels)
    
    def _calculate_pivot_points(self, levels: TechnicalLevels):
        """Calculate standard pivot points"""
        h = levels.prior_high
        l = levels.prior_low
        c = levels.prior_close
        
        if h == 0 or l == 0 or c == 0:
            return
        
        levels.pivot = (h + l + c) / 3
        levels.r1 = 2 * levels.pivot - l
        levels.r2 = levels.pivot + (h - l)
        levels.r3 = h + 2 * (levels.pivot - l)
        levels.s1 = 2 * levels.pivot - h
        levels.s2 = levels.pivot - (h - l)
        levels.s3 = l - 2 * (h - levels.pivot)
    
    def _calculate_camarilla_pivots(self, levels: TechnicalLevels):
        """Calculate Camarilla pivot points"""
        h = levels.prior_high
        l = levels.prior_low
        c = levels.prior_close
        
        if h == 0 or l == 0 or c == 0:
            return
        
        range_hl = h - l
        levels.cam_r3 = c + range_hl * 1.1 / 4
        levels.cam_r4 = c + range_hl * 1.1 / 2
        levels.cam_s3 = c - range_hl * 1.1 / 4
        levels.cam_s4 = c - range_hl * 1.1 / 2
    
    def _calculate_moving_averages(self, levels: TechnicalLevels):
        """Calculate EMAs and SMAs"""
        daily_df = self._bars_cache.get("daily")
        if daily_df is None or len(daily_df) < 200:
            return
        
        closes = daily_df['close']
        
        levels.ema_9 = closes.ewm(span=9).mean().iloc[-1]
        levels.ema_21 = closes.ewm(span=21).mean().iloc[-1]
        levels.ema_50 = closes.ewm(span=50).mean().iloc[-1]
        levels.sma_200 = closes.rolling(window=200).mean().iloc[-1]
    
    async def _calculate_vwap(self, levels: TechnicalLevels):
        """Calculate VWAP and bands for today"""
        intraday_df = self._bars_cache.get("5min")
        if intraday_df is None or intraday_df.empty:
            return
        
        # Filter to today's data only
        today = date.today()
        today_df = intraday_df[intraday_df.index.date == today]
        
        if today_df.empty or 'volume' not in today_df.columns:
            return
        
        typical_price = (today_df['high'] + today_df['low'] + today_df['close']) / 3
        cumulative_tp_vol = (typical_price * today_df['volume']).cumsum()
        cumulative_vol = today_df['volume'].cumsum()
        
        if cumulative_vol.iloc[-1] == 0:
            return
        
        vwap = cumulative_tp_vol / cumulative_vol
        levels.vwap = vwap.iloc[-1]
        
        # Calculate standard deviation bands
        squared_diff = ((typical_price - vwap) ** 2 * today_df['volume']).cumsum()
        variance = squared_diff / cumulative_vol
        std_dev = np.sqrt(variance).iloc[-1]
        
        levels.vwap_upper_1 = levels.vwap + std_dev
        levels.vwap_lower_1 = levels.vwap - std_dev
        levels.vwap_upper_2 = levels.vwap + 2 * std_dev
        levels.vwap_lower_2 = levels.vwap - 2 * std_dev
    
    def _calculate_expected_move(self, levels: TechnicalLevels):
        """Calculate expected move from VIX"""
        price = self.snapshot.spx_price
        vix = self.snapshot.vix
        
        if price == 0 or vix == 0:
            return
        
        # Daily expected move: Price * (VIX/100) * sqrt(1/365)
        levels.expected_move = price * (vix / 100) * np.sqrt(1 / 365)
        levels.em_high = price + levels.expected_move
        levels.em_low = price - levels.expected_move
    
    def _determine_market_regime(self):
        """Determine current market trend and volatility regime"""
        price = self.snapshot.spx_price
        levels = self.snapshot.levels
        vix = self.snapshot.vix
        
        # Determine trend
        if levels.ema_9 > 0 and levels.ema_21 > 0:
            if price > levels.ema_9 > levels.ema_21:
                self.snapshot.trend = "BULLISH"
            elif price < levels.ema_9 < levels.ema_21:
                self.snapshot.trend = "BEARISH"
            else:
                self.snapshot.trend = "NEUTRAL"
        
        # Determine volatility regime
        if vix < 15:
            self.snapshot.volatility_regime = "LOW"
        elif vix < 25:
            self.snapshot.volatility_regime = "NORMAL"
        elif vix < 40:
            self.snapshot.volatility_regime = "HIGH"
        else:
            self.snapshot.volatility_regime = "EXTREME"
    
    def get_nearest_support(self) -> float:
        """Get nearest support level below current price"""
        price = self.snapshot.spx_price
        levels = self.snapshot.levels
        
        supports = [
            levels.s1, levels.s2, levels.s3,
            levels.prior_low, levels.vwap_lower_1,
            levels.cam_s3, levels.cam_s4,
            levels.em_low
        ]
        supports = [s for s in supports if s > 0 and s < price]
        return max(supports) if supports else price - 10
    
    def get_nearest_resistance(self) -> float:
        """Get nearest resistance level above current price"""
        price = self.snapshot.spx_price
        levels = self.snapshot.levels
        
        resistances = [
            levels.r1, levels.r2, levels.r3,
            levels.prior_high, levels.vwap_upper_1,
            levels.cam_r3, levels.cam_r4,
            levels.em_high
        ]
        resistances = [r for r in resistances if r > 0 and r > price]
        return min(resistances) if resistances else price + 10
    
    def register_callback(self, callback: Callable):
        """Register callback for market updates"""
        self._callbacks.append(callback)
    
    def unregister_callback(self, callback: Callable):
        """Unregister callback"""
        if callback in self._callbacks:
            self._callbacks.remove(callback)
    
    async def _notify_callbacks(self):
        """Notify all registered callbacks"""
        for callback in self._callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(self.snapshot)
                else:
                    callback(self.snapshot)
            except Exception as e:
                logger.error(f"Error in market data callback: {e}")
    
    async def start_streaming(self, interval_seconds: int = 5):
        """Start background market data updates"""
        self._running = True
        logger.info(f"Starting market data streaming (interval: {interval_seconds}s)")
        
        while self._running:
            await self.update_snapshot()
            await asyncio.sleep(interval_seconds)
    
    def stop_streaming(self):
        """Stop background updates"""
        self._running = False
        logger.info("Market data streaming stopped")
    
    async def get_option_chain_snapshot(self, expiration: str = None) -> Dict:
        """Get current option chain with Greeks"""
        try:
            chain = await self.api.get_option_chain(
                "$SPX.X",
                expiration=expiration,
                strike_range=30
            )
            return chain
        except Exception as e:
            logger.error(f"Error fetching option chain: {e}")
            return {}


# Singleton instance
market_data = MarketDataService()
