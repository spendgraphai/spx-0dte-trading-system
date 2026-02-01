"""
Ratio Spread Strategies
=======================
Directional strategies with asymmetric risk/reward
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple
from loguru import logger

from backend.strategies.base_strategy import (
    BaseStrategy, StrategyPosition, OptionLeg
)
from backend.core.market_data import MarketSnapshot
from backend.core.tradestation_api import api_client


class PutRatioSpreadStrategy(BaseStrategy):
    """
    Put Ratio Spread (1x2 Put Spread)
    
    Structure:
    - Buy 1 ATM/ITM Put
    - Sell 2 OTM Puts
    
    Max Profit: At short strike
    Max Loss: Unlimited to the downside (use with caution!)
    Best when: Expecting measured move down, high IV to sell
    
    Note: This has naked put risk below the lower breakeven!
    """
    
    def __init__(self):
        super().__init__("Put Ratio Spread", "put_ratio_spread")
        self.params = self.config.get("parameters", {})
    
    async def scan_for_entry(self, market: MarketSnapshot,
                            option_chain: Dict) -> Optional[StrategyPosition]:
        """Scan for Put Ratio Spread entry"""
        
        can_enter, reason = self.check_entry_conditions(market)
        if not can_enter:
            return None
        
        # Ratio spreads need bearish bias
        if market.trend != "BEARISH":
            return None
        
        # Need elevated VIX to get good credit
        if market.vix < 20:
            return None
        
        strikes, expiration = self.calculate_strikes(market.spx_price, option_chain)
        
        if not strikes or len(strikes) != 2:
            return None
        
        position = self.build_position(strikes, expiration, option_chain, market.spx_price)
        
        if position:
            target_credit = self.params.get("target_credit", 0.50) * 100
            if position.entry_credit >= target_credit:
                logger.info(f"Put Ratio Spread: Credit ${position.entry_credit/100:.2f}")
                return position
        
        return None
    
    def calculate_strikes(self, spot_price: float,
                         option_chain: Dict) -> Tuple[List[float], str]:
        """Calculate ratio spread strikes"""
        
        expirations = option_chain.get("Expirations", [])
        if not expirations:
            return [], ""
        
        expiration = expirations[0]
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        if not puts:
            return [], ""
        
        long_delta = self.params.get("long_delta", 0.50)
        short_delta = self.params.get("short_delta", 0.25)
        
        long_put = self.find_option_by_delta(puts, long_delta, "PUT")
        short_put = self.find_option_by_delta(puts, short_delta, "PUT")
        
        if not long_put or not short_put:
            return [], ""
        
        long_strike = float(long_put.get("StrikePrice"))
        short_strike = float(short_put.get("StrikePrice"))
        
        return [long_strike, short_strike], expiration
    
    def build_position(self, strikes: List[float], expiration: str,
                      option_chain: Dict, spot_price: float) -> Optional[StrategyPosition]:
        """Build Put Ratio Spread position"""
        
        long_strike, short_strike = strikes
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        long_put = self.find_option_by_strike(puts, long_strike, "PUT")
        short_put = self.find_option_by_strike(puts, short_strike, "PUT")
        
        if not long_put or not short_put:
            return None
        
        # 1x2 ratio: buy 1, sell 2
        long_cost = float(long_put.get("Ask", 0)) * 1
        short_credit = float(short_put.get("Bid", 0)) * 2
        net_credit = (short_credit - long_cost) * 100
        
        underlying = "SPXW"
        legs = [
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, long_strike, "P"),
                strike=long_strike,
                expiration=expiration,
                option_type="PUT",
                action="BUY",
                quantity=1,
                entry_price=float(long_put.get("Ask", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, short_strike, "P"),
                strike=short_strike,
                expiration=expiration,
                option_type="PUT",
                action="SELL",
                quantity=2,
                entry_price=float(short_put.get("Bid", 0))
            )
        ]
        
        # Max profit is at short strike
        # Max loss is unlimited below lower breakeven
        width = long_strike - short_strike
        max_profit = (width * 100) + net_credit
        
        # Lower breakeven = short strike - width - (credit/100)
        lower_breakeven = short_strike - width - (net_credit / 100)
        
        return StrategyPosition(
            strategy_name=self.name,
            legs=legs,
            entry_time=datetime.now(),
            entry_credit=net_credit,
            max_profit=max_profit,
            max_loss=lower_breakeven * 100,  # Approximation - unlimited below this
            notes=f"Lower breakeven: {lower_breakeven:.0f} - naked risk below!"
        )


class CallRatioSpreadStrategy(BaseStrategy):
    """
    Call Ratio Spread (1x2 Call Spread)
    
    Structure:
    - Buy 1 ATM/ITM Call
    - Sell 2 OTM Calls
    
    Max Profit: At short strike
    Max Loss: Unlimited to the upside (use with caution!)
    Best when: Expecting measured move up, high IV to sell
    """
    
    def __init__(self):
        super().__init__("Call Ratio Spread", "call_ratio_spread")
        self.params = self.config.get("parameters", {})
    
    async def scan_for_entry(self, market: MarketSnapshot,
                            option_chain: Dict) -> Optional[StrategyPosition]:
        """Scan for Call Ratio Spread entry"""
        
        can_enter, reason = self.check_entry_conditions(market)
        if not can_enter:
            return None
        
        if market.trend != "BULLISH":
            return None
        
        if market.vix < 20:
            return None
        
        strikes, expiration = self.calculate_strikes(market.spx_price, option_chain)
        
        if not strikes or len(strikes) != 2:
            return None
        
        position = self.build_position(strikes, expiration, option_chain, market.spx_price)
        
        if position:
            target_credit = self.params.get("target_credit", 0.50) * 100
            if position.entry_credit >= target_credit:
                logger.info(f"Call Ratio Spread: Credit ${position.entry_credit/100:.2f}")
                return position
        
        return None
    
    def calculate_strikes(self, spot_price: float,
                         option_chain: Dict) -> Tuple[List[float], str]:
        """Calculate ratio spread strikes"""
        
        expirations = option_chain.get("Expirations", [])
        if not expirations:
            return [], ""
        
        expiration = expirations[0]
        calls = option_chain.get("Calls", {}).get(expiration, [])
        
        if not calls:
            return [], ""
        
        long_delta = self.params.get("long_delta", 0.50)
        short_delta = self.params.get("short_delta", 0.25)
        
        long_call = self.find_option_by_delta(calls, long_delta, "CALL")
        short_call = self.find_option_by_delta(calls, short_delta, "CALL")
        
        if not long_call or not short_call:
            return [], ""
        
        long_strike = float(long_call.get("StrikePrice"))
        short_strike = float(short_call.get("StrikePrice"))
        
        return [long_strike, short_strike], expiration
    
    def build_position(self, strikes: List[float], expiration: str,
                      option_chain: Dict, spot_price: float) -> Optional[StrategyPosition]:
        """Build Call Ratio Spread position"""
        
        long_strike, short_strike = strikes
        calls = option_chain.get("Calls", {}).get(expiration, [])
        
        long_call = self.find_option_by_strike(calls, long_strike, "CALL")
        short_call = self.find_option_by_strike(calls, short_strike, "CALL")
        
        if not long_call or not short_call:
            return None
        
        long_cost = float(long_call.get("Ask", 0)) * 1
        short_credit = float(short_call.get("Bid", 0)) * 2
        net_credit = (short_credit - long_cost) * 100
        
        underlying = "SPXW"
        legs = [
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, long_strike, "C"),
                strike=long_strike,
                expiration=expiration,
                option_type="CALL",
                action="BUY",
                quantity=1,
                entry_price=float(long_call.get("Ask", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, short_strike, "C"),
                strike=short_strike,
                expiration=expiration,
                option_type="CALL",
                action="SELL",
                quantity=2,
                entry_price=float(short_call.get("Bid", 0))
            )
        ]
        
        width = short_strike - long_strike
        max_profit = (width * 100) + net_credit
        upper_breakeven = short_strike + width + (net_credit / 100)
        
        return StrategyPosition(
            strategy_name=self.name,
            legs=legs,
            entry_time=datetime.now(),
            entry_credit=net_credit,
            max_profit=max_profit,
            max_loss=upper_breakeven * 100,
            notes=f"Upper breakeven: {upper_breakeven:.0f} - naked risk above!"
        )
