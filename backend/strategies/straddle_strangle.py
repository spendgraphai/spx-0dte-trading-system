"""
Straddle and Strangle Strategies
================================
Long volatility strategies for expected large moves
"""

from datetime import datetime, time
from typing import Dict, List, Optional, Tuple
from loguru import logger

from backend.strategies.base_strategy import (
    BaseStrategy, StrategyPosition, OptionLeg
)
from backend.core.market_data import MarketSnapshot
from backend.core.tradestation_api import api_client


class LongStraddleStrategy(BaseStrategy):
    """
    Long Straddle Strategy
    
    Structure:
    - Buy ATM Call
    - Buy ATM Put
    
    Max Profit: Unlimited
    Max Loss: Total premium paid
    Best when: Expecting large move, low IV before catalyst
    """
    
    def __init__(self):
        super().__init__("Long Straddle", "long_straddle")
        self.params = self.config.get("parameters", {})
        self.entry_time: Optional[datetime] = None
    
    async def scan_for_entry(self, market: MarketSnapshot,
                            option_chain: Dict) -> Optional[StrategyPosition]:
        """Scan for Long Straddle entry"""
        
        can_enter, reason = self.check_entry_conditions(market)
        if not can_enter:
            logger.debug(f"Long Straddle: {reason}")
            return None
        
        # Straddles work best in low IV before expected move
        if market.vix > 18:
            logger.debug(f"Long Straddle: VIX {market.vix} too high")
            return None
        
        # Check for catalyst times (e.g., 8:30 AM economic data)
        now = datetime.now()
        catalyst_windows = [
            (time(8, 25), time(8, 35)),   # Economic data
            (time(9, 25), time(9, 35)),   # Market open
            (time(13, 55), time(14, 5)),  # FOMC
        ]
        
        in_catalyst_window = any(
            start <= now.time() <= end for start, end in catalyst_windows
        )
        
        if not in_catalyst_window:
            # Only enter during catalyst windows for straddles
            return None
        
        strikes, expiration = self.calculate_strikes(market.spx_price, option_chain)
        
        if not strikes:
            return None
        
        position = self.build_position(strikes, expiration, option_chain, market.spx_price)
        
        if position:
            max_debit = self.params.get("max_debit", 15.0) * 100
            if abs(position.entry_credit) <= max_debit:
                logger.info(f"Long Straddle: Debit ${abs(position.entry_credit)/100:.2f}")
                return position
        
        return None
    
    def calculate_strikes(self, spot_price: float,
                         option_chain: Dict) -> Tuple[List[float], str]:
        """Calculate ATM strike for straddle"""
        
        expirations = option_chain.get("Expirations", [])
        if not expirations:
            return [], ""
        
        expiration = expirations[0]
        calls = option_chain.get("Calls", {}).get(expiration, [])
        
        if not calls:
            return [], ""
        
        atm_strike = self.get_atm_strike(calls, spot_price)
        
        return [atm_strike], expiration
    
    def build_position(self, strikes: List[float], expiration: str,
                      option_chain: Dict, spot_price: float) -> Optional[StrategyPosition]:
        """Build Long Straddle position"""
        
        atm_strike = strikes[0]
        
        calls = option_chain.get("Calls", {}).get(expiration, [])
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        atm_call = self.find_option_by_strike(calls, atm_strike, "CALL")
        atm_put = self.find_option_by_strike(puts, atm_strike, "PUT")
        
        if not atm_call or not atm_put:
            return None
        
        # Total debit (negative credit)
        total_debit = (float(atm_call.get("Ask", 0)) + float(atm_put.get("Ask", 0))) * 100
        
        underlying = "SPXW"
        legs = [
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, atm_strike, "C"),
                strike=atm_strike,
                expiration=expiration,
                option_type="CALL",
                action="BUY",
                quantity=1,
                entry_price=float(atm_call.get("Ask", 0)),
                delta=float(atm_call.get("Delta", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, atm_strike, "P"),
                strike=atm_strike,
                expiration=expiration,
                option_type="PUT",
                action="BUY",
                quantity=1,
                entry_price=float(atm_put.get("Ask", 0)),
                delta=float(atm_put.get("Delta", 0))
            )
        ]
        
        return StrategyPosition(
            strategy_name=self.name,
            legs=legs,
            entry_time=datetime.now(),
            entry_credit=-total_debit,  # Negative because we're paying
            max_profit=float('inf'),  # Unlimited
            max_loss=total_debit
        )
    
    def check_exit_conditions(self, position: StrategyPosition,
                             current_prices: Dict) -> Tuple[bool, str]:
        """Special exit logic for straddles"""
        
        # Standard exit checks
        should_exit, reason = super().check_exit_conditions(position, current_prices)
        if should_exit:
            return should_exit, reason
        
        # Time-based stop: if no move after X hours, cut losses
        time_stop_hours = self.params.get("time_stop_hours", 2)
        hours_held = (datetime.now() - position.entry_time).total_seconds() / 3600
        
        if hours_held >= time_stop_hours:
            # If not profitable after time stop, exit
            if position.unrealized_pnl <= 0:
                return True, "TIME_STOP"
        
        return False, ""


class LongStrangleStrategy(BaseStrategy):
    """
    Long Strangle Strategy
    
    Structure:
    - Buy OTM Call
    - Buy OTM Put
    
    Max Profit: Unlimited
    Max Loss: Total premium paid (cheaper than straddle)
    Best when: Expecting large move, want cheaper entry than straddle
    """
    
    def __init__(self):
        super().__init__("Long Strangle", "long_strangle")
        self.params = self.config.get("parameters", {})
    
    async def scan_for_entry(self, market: MarketSnapshot,
                            option_chain: Dict) -> Optional[StrategyPosition]:
        """Scan for Long Strangle entry"""
        
        can_enter, reason = self.check_entry_conditions(market)
        if not can_enter:
            return None
        
        # Similar conditions to straddle but can be slightly higher VIX
        if market.vix > 20:
            return None
        
        strikes, expiration = self.calculate_strikes(market.spx_price, option_chain)
        
        if not strikes or len(strikes) != 2:
            return None
        
        position = self.build_position(strikes, expiration, option_chain, market.spx_price)
        
        if position:
            max_debit = self.params.get("max_debit", 8.0) * 100
            if abs(position.entry_credit) <= max_debit:
                logger.info(f"Long Strangle: Debit ${abs(position.entry_credit)/100:.2f}")
                return position
        
        return None
    
    def calculate_strikes(self, spot_price: float,
                         option_chain: Dict) -> Tuple[List[float], str]:
        """Calculate OTM strikes for strangle"""
        
        expirations = option_chain.get("Expirations", [])
        if not expirations:
            return [], ""
        
        expiration = expirations[0]
        calls = option_chain.get("Calls", {}).get(expiration, [])
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        if not calls or not puts:
            return [], ""
        
        call_delta = self.params.get("call_delta", 0.30)
        put_delta = self.params.get("put_delta", 0.30)
        
        otm_call = self.find_option_by_delta(calls, call_delta, "CALL")
        otm_put = self.find_option_by_delta(puts, put_delta, "PUT")
        
        if not otm_call or not otm_put:
            return [], ""
        
        call_strike = float(otm_call.get("StrikePrice"))
        put_strike = float(otm_put.get("StrikePrice"))
        
        return [put_strike, call_strike], expiration
    
    def build_position(self, strikes: List[float], expiration: str,
                      option_chain: Dict, spot_price: float) -> Optional[StrategyPosition]:
        """Build Long Strangle position"""
        
        put_strike, call_strike = strikes
        
        calls = option_chain.get("Calls", {}).get(expiration, [])
        puts = option_chain.get("Puts", {}).get(expiration, [])
        
        otm_call = self.find_option_by_strike(calls, call_strike, "CALL")
        otm_put = self.find_option_by_strike(puts, put_strike, "PUT")
        
        if not otm_call or not otm_put:
            return None
        
        total_debit = (float(otm_call.get("Ask", 0)) + float(otm_put.get("Ask", 0))) * 100
        
        underlying = "SPXW"
        legs = [
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, put_strike, "P"),
                strike=put_strike,
                expiration=expiration,
                option_type="PUT",
                action="BUY",
                quantity=1,
                entry_price=float(otm_put.get("Ask", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, expiration, call_strike, "C"),
                strike=call_strike,
                expiration=expiration,
                option_type="CALL",
                action="BUY",
                quantity=1,
                entry_price=float(otm_call.get("Ask", 0))
            )
        ]
        
        return StrategyPosition(
            strategy_name=self.name,
            legs=legs,
            entry_time=datetime.now(),
            entry_credit=-total_debit,
            max_profit=float('inf'),
            max_loss=total_debit
        )
