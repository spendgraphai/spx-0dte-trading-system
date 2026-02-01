"""
Credit Spread Strategies
========================
Bull Put Spread and Bear Call Spread implementations
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple
from loguru import logger

from backend.strategies.base_strategy import (
    BaseStrategy, StrategyPosition, OptionLeg, PositionStatus
)
from backend.core.market_data import MarketSnapshot
from backend.core.tradestation_api import api_client


class BullPutSpreadStrategy(BaseStrategy):
    """
    Bull Put Spread (Put Credit Spread)
    
    Structure:
    - Sell OTM Put (collect premium)
    - Buy further OTM Put (protection)
    
    Max Profit: Net credit received
    Max Loss: Width of spread - credit received
    Best when: Bullish outlook, near support level
    """
    
    def __init__(self):
        super().__init__("Bull Put Spread", "bull_put_spread")
        self.params = self.config.get("parameters", {})
    
    async def scan_for_entry(self, market: MarketSnapshot,
                            option_chain: Dict) -> Optional[StrategyPosition]:
        """Scan for Bull Put Spread entry"""
        
        can_enter, reason = self.check_entry_conditions(market)
        if not can_enter:
            logger.debug(f"Bull Put Spread: {reason}")
            return None
        
        # Bull Put works best with bullish bias or near support
        if market.trend == "BEARISH":
            # Check if near support
            support = market.levels.s1
            if support > 0 and market.spx_price > support * 1.01:  # More than 1% above support
                logger.debug("Bull Put Spread: Bearish trend and not near support")
                return None
        
        strikes, expiration = self.calculate_strikes(market.spx_price, option_chain)
        
        if not strikes or len(strikes) != 2:
            return None
        
        position = self.build_position(strikes, expiration, option_chain, market.spx_price)
        
        if position and position.entry_credit >= self.params.get("min_credit", 1.0) * 100:
            logger.info(f"Bull Put Spread: Credit ${position.entry_credit/100:.2f}, "
                       f"Strikes {strikes}")
            return position
        
        return None
    
    def calculate_strikes(self, spot_price: float,
                         option_chain: Dict) -> Tuple[List[float], str]:
        """Calculate Bull Put Spread strikes"""
        
        expirations = option_chain.get("Expirations", [])
        if not expirations:
            return [], ""
        
        expiration = expirations[0]
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        if not puts:
            return [], ""
        
        target_delta = self.params.get("short_delta", 0.15)
        width = self.params.get("width", 5)
        
        # Find short put by delta
        short_put = self.find_option_by_delta(puts, target_delta, "PUT")
        if not short_put:
            return [], ""
        
        short_strike = float(short_put.get("StrikePrice"))
        long_strike = short_strike - width
        
        return [long_strike, short_strike], expiration
    
    def build_position(self, strikes: List[float], expiration: str,
                      option_chain: Dict, spot_price: float) -> Optional[StrategyPosition]:
        """Build Bull Put Spread position"""
        
        long_strike, short_strike = strikes
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        long_put = self.find_option_by_strike(puts, long_strike, "PUT")
        short_put = self.find_option_by_strike(puts, short_strike, "PUT")
        
        if not long_put or not short_put:
            return None
        
        credit = (float(short_put.get("Bid", 0)) - float(long_put.get("Ask", 0))) * 100
        
        if credit <= 0:
            return None
        
        underlying = "SPXW"
        legs = [
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, long_strike, "P"),
                strike=long_strike,
                expiration=expiration,
                option_type="PUT",
                action="BUY",
                quantity=1,
                entry_price=float(long_put.get("Ask", 0)),
                delta=float(long_put.get("Delta", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, short_strike, "P"),
                strike=short_strike,
                expiration=expiration,
                option_type="PUT",
                action="SELL",
                quantity=1,
                entry_price=float(short_put.get("Bid", 0)),
                delta=float(short_put.get("Delta", 0))
            )
        ]
        
        width = self.params.get("width", 5)
        max_loss = (width * 100) - credit
        
        return StrategyPosition(
            strategy_name=self.name,
            legs=legs,
            entry_time=datetime.now(),
            entry_credit=credit,
            max_profit=credit,
            max_loss=max_loss
        )


class BearCallSpreadStrategy(BaseStrategy):
    """
    Bear Call Spread (Call Credit Spread)
    
    Structure:
    - Sell OTM Call (collect premium)
    - Buy further OTM Call (protection)
    
    Max Profit: Net credit received
    Max Loss: Width of spread - credit received
    Best when: Bearish outlook, near resistance level
    """
    
    def __init__(self):
        super().__init__("Bear Call Spread", "bear_call_spread")
        self.params = self.config.get("parameters", {})
    
    async def scan_for_entry(self, market: MarketSnapshot,
                            option_chain: Dict) -> Optional[StrategyPosition]:
        """Scan for Bear Call Spread entry"""
        
        can_enter, reason = self.check_entry_conditions(market)
        if not can_enter:
            logger.debug(f"Bear Call Spread: {reason}")
            return None
        
        # Bear Call works best with bearish bias or near resistance
        if market.trend == "BULLISH":
            resistance = market.levels.r1
            if resistance > 0 and market.spx_price < resistance * 0.99:
                logger.debug("Bear Call Spread: Bullish trend and not near resistance")
                return None
        
        strikes, expiration = self.calculate_strikes(market.spx_price, option_chain)
        
        if not strikes or len(strikes) != 2:
            return None
        
        position = self.build_position(strikes, expiration, option_chain, market.spx_price)
        
        if position and position.entry_credit >= self.params.get("min_credit", 1.0) * 100:
            logger.info(f"Bear Call Spread: Credit ${position.entry_credit/100:.2f}, "
                       f"Strikes {strikes}")
            return position
        
        return None
    
    def calculate_strikes(self, spot_price: float,
                         option_chain: Dict) -> Tuple[List[float], str]:
        """Calculate Bear Call Spread strikes"""
        
        expirations = option_chain.get("Expirations", [])
        if not expirations:
            return [], ""
        
        expiration = expirations[0]
        calls = option_chain.get("Calls", {}).get(expiration, [])
        
        if not calls:
            return [], ""
        
        target_delta = self.params.get("short_delta", 0.15)
        width = self.params.get("width", 5)
        
        short_call = self.find_option_by_delta(calls, target_delta, "CALL")
        if not short_call:
            return [], ""
        
        short_strike = float(short_call.get("StrikePrice"))
        long_strike = short_strike + width
        
        return [short_strike, long_strike], expiration
    
    def build_position(self, strikes: List[float], expiration: str,
                      option_chain: Dict, spot_price: float) -> Optional[StrategyPosition]:
        """Build Bear Call Spread position"""
        
        short_strike, long_strike = strikes
        calls = option_chain.get("Calls", {}).get(expiration, [])
        
        short_call = self.find_option_by_strike(calls, short_strike, "CALL")
        long_call = self.find_option_by_strike(calls, long_strike, "CALL")
        
        if not short_call or not long_call:
            return None
        
        credit = (float(short_call.get("Bid", 0)) - float(long_call.get("Ask", 0))) * 100
        
        if credit <= 0:
            return None
        
        underlying = "SPXW"
        legs = [
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, short_strike, "C"),
                strike=short_strike,
                expiration=expiration,
                option_type="CALL",
                action="SELL",
                quantity=1,
                entry_price=float(short_call.get("Bid", 0)),
                delta=float(short_call.get("Delta", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, long_strike, "C"),
                strike=long_strike,
                expiration=expiration,
                option_type="CALL",
                action="BUY",
                quantity=1,
                entry_price=float(long_call.get("Ask", 0)),
                delta=float(long_call.get("Delta", 0))
            )
        ]
        
        width = self.params.get("width", 5)
        max_loss = (width * 100) - credit
        
        return StrategyPosition(
            strategy_name=self.name,
            legs=legs,
            entry_time=datetime.now(),
            entry_credit=credit,
            max_profit=credit,
            max_loss=max_loss
        )
