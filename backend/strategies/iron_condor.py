"""
Iron Condor Strategy
====================
Sell OTM call spread + OTM put spread for range-bound markets
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple
from loguru import logger

from backend.strategies.base_strategy import (
    BaseStrategy, StrategyPosition, OptionLeg, PositionStatus
)
from backend.core.market_data import MarketSnapshot
from backend.core.tradestation_api import api_client


class IronCondorStrategy(BaseStrategy):
    """
    Iron Condor Strategy
    
    Structure:
    - Buy OTM Put (long put - protection)
    - Sell OTM Put (short put - collect premium)
    - Sell OTM Call (short call - collect premium)  
    - Buy OTM Call (long call - protection)
    
    Max Profit: Net credit received
    Max Loss: Width of spread - credit received
    Best when: Neutral outlook, expect low volatility
    """
    
    def __init__(self):
        super().__init__("Iron Condor", "iron_condor")
        self.params = self.config.get("parameters", {})
        
    async def scan_for_entry(self, market: MarketSnapshot,
                            option_chain: Dict) -> Optional[StrategyPosition]:
        """Scan for Iron Condor entry opportunity"""
        
        # Check basic entry conditions
        can_enter, reason = self.check_entry_conditions(market)
        if not can_enter:
            logger.debug(f"Iron Condor: {reason}")
            return None
        
        # Additional IC-specific conditions
        # Prefer neutral trend
        if market.trend != "NEUTRAL":
            # Allow entry but log
            logger.debug(f"Iron Condor: Market trend is {market.trend}, not ideal")
        
        # Get strikes and expiration
        strikes, expiration = self.calculate_strikes(market.spx_price, option_chain)
        
        if not strikes or len(strikes) != 4:
            logger.debug("Iron Condor: Could not calculate valid strikes")
            return None
        
        # Build position
        position = self.build_position(strikes, expiration, option_chain, market.spx_price)
        
        if not position:
            return None
        
        # Check minimum credit
        min_credit = self.params.get("min_credit", 1.50) * 100  # Convert to dollars
        if position.entry_credit < min_credit:
            logger.debug(f"Iron Condor: Credit ${position.entry_credit/100:.2f} below minimum ${min_credit/100:.2f}")
            return None
        
        logger.info(f"Iron Condor opportunity: Credit ${position.entry_credit/100:.2f}, "
                   f"Max Loss ${position.max_loss/100:.2f}")
        
        return position
    
    def calculate_strikes(self, spot_price: float,
                         option_chain: Dict) -> Tuple[List[float], str]:
        """Calculate Iron Condor strikes based on delta targeting"""
        
        # Get expirations
        expirations = option_chain.get("Expirations", [])
        if not expirations:
            return [], ""
        
        # Prefer 0DTE
        today = datetime.now().strftime("%Y-%m-%d")
        expiration = today if today in expirations else expirations[0]
        
        # Get options for this expiration
        calls = option_chain.get("Calls", {}).get(expiration, [])
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        if not calls or not puts:
            return [], ""
        
        # Target delta for short strikes
        target_delta = self.params.get("short_delta", 0.10)
        wing_width = self.params.get("wing_width", 5)
        
        # Find short strikes by delta
        short_put = self.find_option_by_delta(puts, target_delta, "PUT")
        short_call = self.find_option_by_delta(calls, target_delta, "CALL")
        
        if not short_put or not short_call:
            return [], ""
        
        short_put_strike = float(short_put.get("StrikePrice"))
        short_call_strike = float(short_call.get("StrikePrice"))
        
        # Calculate long strikes (wings)
        long_put_strike = short_put_strike - wing_width
        long_call_strike = short_call_strike + wing_width
        
        strikes = [long_put_strike, short_put_strike, short_call_strike, long_call_strike]
        
        logger.debug(f"IC Strikes: LP={long_put_strike}, SP={short_put_strike}, "
                    f"SC={short_call_strike}, LC={long_call_strike}")
        
        return strikes, expiration
    
    def build_position(self, strikes: List[float], expiration: str,
                      option_chain: Dict, spot_price: float) -> Optional[StrategyPosition]:
        """Build Iron Condor position from strikes"""
        
        long_put_strike, short_put_strike, short_call_strike, long_call_strike = strikes
        
        calls = option_chain.get("Calls", {}).get(expiration, [])
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        # Find all four options
        long_put = self.find_option_by_strike(puts, long_put_strike, "PUT")
        short_put = self.find_option_by_strike(puts, short_put_strike, "PUT")
        short_call = self.find_option_by_strike(calls, short_call_strike, "CALL")
        long_call = self.find_option_by_strike(calls, long_call_strike, "CALL")
        
        if not all([long_put, short_put, short_call, long_call]):
            logger.warning("Could not find all four options for Iron Condor")
            return None
        
        # Calculate credit received
        # Credit = (short put bid - long put ask) + (short call bid - long call ask)
        put_spread_credit = float(short_put.get("Bid", 0)) - float(long_put.get("Ask", 0))
        call_spread_credit = float(short_call.get("Bid", 0)) - float(long_call.get("Ask", 0))
        total_credit = (put_spread_credit + call_spread_credit) * 100  # In dollars
        
        if total_credit <= 0:
            logger.warning("Iron Condor would result in debit, skipping")
            return None
        
        # Build legs
        underlying = "SPXW"
        legs = [
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, long_put_strike, "P"),
                strike=long_put_strike,
                expiration=expiration,
                option_type="PUT",
                action="BUY",
                quantity=1,
                entry_price=float(long_put.get("Ask", 0)),
                delta=float(long_put.get("Delta", 0)),
                gamma=float(long_put.get("Gamma", 0)),
                theta=float(long_put.get("Theta", 0)),
                vega=float(long_put.get("Vega", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, short_put_strike, "P"),
                strike=short_put_strike,
                expiration=expiration,
                option_type="PUT",
                action="SELL",
                quantity=1,
                entry_price=float(short_put.get("Bid", 0)),
                delta=float(short_put.get("Delta", 0)),
                gamma=float(short_put.get("Gamma", 0)),
                theta=float(short_put.get("Theta", 0)),
                vega=float(short_put.get("Vega", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, short_call_strike, "C"),
                strike=short_call_strike,
                expiration=expiration,
                option_type="CALL",
                action="SELL",
                quantity=1,
                entry_price=float(short_call.get("Bid", 0)),
                delta=float(short_call.get("Delta", 0)),
                gamma=float(short_call.get("Gamma", 0)),
                theta=float(short_call.get("Theta", 0)),
                vega=float(short_call.get("Vega", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, long_call_strike, "C"),
                strike=long_call_strike,
                expiration=expiration,
                option_type="CALL",
                action="BUY",
                quantity=1,
                entry_price=float(long_call.get("Ask", 0)),
                delta=float(long_call.get("Delta", 0)),
                gamma=float(long_call.get("Gamma", 0)),
                theta=float(long_call.get("Theta", 0)),
                vega=float(long_call.get("Vega", 0))
            )
        ]
        
        # Max loss is wing width minus credit (both sides same width)
        wing_width = self.params.get("wing_width", 5)
        max_loss = (wing_width * 100) - total_credit
        
        position = StrategyPosition(
            strategy_name=self.name,
            legs=legs,
            entry_time=datetime.now(),
            entry_credit=total_credit,
            max_profit=total_credit,
            max_loss=max_loss
        )
        
        return position
    
    def check_adjustment_needed(self, position: StrategyPosition,
                               spot_price: float) -> Optional[str]:
        """
        Check if Iron Condor needs adjustment
        
        Returns adjustment type needed or None
        """
        if not position.legs:
            return None
        
        short_put = next((l for l in position.legs if l.option_type == "PUT" and l.action == "SELL"), None)
        short_call = next((l for l in position.legs if l.option_type == "CALL" and l.action == "SELL"), None)
        
        if not short_put or not short_call:
            return None
        
        adjustment_trigger = self.params.get("adjustment_trigger", 0.25)
        
        # Check if short put is being tested
        if abs(short_put.delta) > adjustment_trigger:
            logger.warning(f"Put side threatened: delta={short_put.delta:.2f}, price={spot_price}")
            return "ROLL_PUT_SIDE"
        
        # Check if short call is being tested
        if abs(short_call.delta) > adjustment_trigger:
            logger.warning(f"Call side threatened: delta={short_call.delta:.2f}, price={spot_price}")
            return "ROLL_CALL_SIDE"
        
        return None
