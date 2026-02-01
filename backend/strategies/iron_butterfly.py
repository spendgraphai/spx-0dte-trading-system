"""
Iron Butterfly Strategy
=======================
ATM straddle with OTM wing protection
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple
from loguru import logger

from backend.strategies.base_strategy import (
    BaseStrategy, StrategyPosition, OptionLeg
)
from backend.core.market_data import MarketSnapshot
from backend.core.tradestation_api import api_client


class IronButterflyStrategy(BaseStrategy):
    """
    Iron Butterfly Strategy
    
    Structure:
    - Buy OTM Put (protection)
    - Sell ATM Put (collect premium)
    - Sell ATM Call (collect premium) - same strike as short put
    - Buy OTM Call (protection)
    
    Max Profit: Net credit received
    Max Loss: Wing width - credit received
    Best when: Expecting minimal movement, high IV environment
    """
    
    def __init__(self):
        super().__init__("Iron Butterfly", "iron_butterfly")
        self.params = self.config.get("parameters", {})
    
    async def scan_for_entry(self, market: MarketSnapshot,
                            option_chain: Dict) -> Optional[StrategyPosition]:
        """Scan for Iron Butterfly entry"""
        
        can_enter, reason = self.check_entry_conditions(market)
        if not can_enter:
            logger.debug(f"Iron Butterfly: {reason}")
            return None
        
        # Iron Butterfly needs neutral trend and higher VIX for good premium
        if market.trend != "NEUTRAL":
            logger.debug(f"Iron Butterfly: Trend {market.trend} not ideal")
            return None
        
        if market.vix < 18:
            logger.debug(f"Iron Butterfly: VIX {market.vix} too low for good premium")
            return None
        
        strikes, expiration = self.calculate_strikes(market.spx_price, option_chain)
        
        if not strikes or len(strikes) != 3:
            return None
        
        position = self.build_position(strikes, expiration, option_chain, market.spx_price)
        
        if position and position.entry_credit >= self.params.get("min_credit", 3.0) * 100:
            logger.info(f"Iron Butterfly: Credit ${position.entry_credit/100:.2f}")
            return position
        
        return None
    
    def calculate_strikes(self, spot_price: float,
                         option_chain: Dict) -> Tuple[List[float], str]:
        """
        Calculate Iron Butterfly strikes
        
        Returns: [long_put_strike, atm_strike, long_call_strike], expiration
        """
        expirations = option_chain.get("Expirations", [])
        if not expirations:
            return [], ""
        
        expiration = expirations[0]
        calls = option_chain.get("Calls", {}).get(expiration, [])
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        if not calls or not puts:
            return [], ""
        
        # Get ATM strike
        atm_strike = self.get_atm_strike(calls + puts, spot_price)
        
        wing_width = self.params.get("wing_width", 10)
        long_put_strike = atm_strike - wing_width
        long_call_strike = atm_strike + wing_width
        
        return [long_put_strike, atm_strike, long_call_strike], expiration
    
    def build_position(self, strikes: List[float], expiration: str,
                      option_chain: Dict, spot_price: float) -> Optional[StrategyPosition]:
        """Build Iron Butterfly position"""
        
        long_put_strike, atm_strike, long_call_strike = strikes
        
        calls = option_chain.get("Calls", {}).get(expiration, [])
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        # Find all options
        long_put = self.find_option_by_strike(puts, long_put_strike, "PUT")
        short_put = self.find_option_by_strike(puts, atm_strike, "PUT")
        short_call = self.find_option_by_strike(calls, atm_strike, "CALL")
        long_call = self.find_option_by_strike(calls, long_call_strike, "CALL")
        
        if not all([long_put, short_put, short_call, long_call]):
            return None
        
        # Calculate credit: ATM straddle credit minus wing costs
        straddle_credit = float(short_put.get("Bid", 0)) + float(short_call.get("Bid", 0))
        wing_cost = float(long_put.get("Ask", 0)) + float(long_call.get("Ask", 0))
        total_credit = (straddle_credit - wing_cost) * 100
        
        if total_credit <= 0:
            return None
        
        underlying = "SPXW"
        legs = [
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, long_put_strike, "P"),
                strike=long_put_strike,
                expiration=expiration,
                option_type="PUT",
                action="BUY",
                quantity=1,
                entry_price=float(long_put.get("Ask", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, atm_strike, "P"),
                strike=atm_strike,
                expiration=expiration,
                option_type="PUT",
                action="SELL",
                quantity=1,
                entry_price=float(short_put.get("Bid", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, atm_strike, "C"),
                strike=atm_strike,
                expiration=expiration,
                option_type="CALL",
                action="SELL",
                quantity=1,
                entry_price=float(short_call.get("Bid", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, long_call_strike, "C"),
                strike=long_call_strike,
                expiration=expiration,
                option_type="CALL",
                action="BUY",
                quantity=1,
                entry_price=float(long_call.get("Ask", 0))
            )
        ]
        
        wing_width = self.params.get("wing_width", 10)
        max_loss = (wing_width * 100) - total_credit
        
        return StrategyPosition(
            strategy_name=self.name,
            legs=legs,
            entry_time=datetime.now(),
            entry_credit=total_credit,
            max_profit=total_credit,
            max_loss=max_loss
        )
