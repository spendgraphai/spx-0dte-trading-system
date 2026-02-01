"""
Calendar Spread Strategy
========================
Time decay exploitation across expirations
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from loguru import logger

from backend.strategies.base_strategy import (
    BaseStrategy, StrategyPosition, OptionLeg
)
from backend.core.market_data import MarketSnapshot
from backend.core.tradestation_api import api_client


class CalendarSpreadStrategy(BaseStrategy):
    """
    Calendar Spread (Horizontal/Time Spread)
    
    Structure:
    - Sell near-term option (high theta)
    - Buy longer-term option at same strike (lower theta)
    
    Max Profit: When underlying at strike at front expiration
    Max Loss: Net debit paid
    Best when: Expecting sideways movement, front month IV > back month
    """
    
    def __init__(self, option_type: str = "PUT"):
        name = f"Calendar Spread ({option_type})"
        super().__init__(name, "calendar_spread")
        self.params = self.config.get("parameters", {})
        self.option_type = option_type.upper()  # PUT or CALL
    
    async def scan_for_entry(self, market: MarketSnapshot,
                            option_chain: Dict) -> Optional[StrategyPosition]:
        """Scan for Calendar Spread entry"""
        
        can_enter, reason = self.check_entry_conditions(market)
        if not can_enter:
            return None
        
        # Calendars work best with neutral trend
        if market.trend != "NEUTRAL":
            return None
        
        # Need multiple expirations
        expirations = option_chain.get("Expirations", [])
        if len(expirations) < 2:
            logger.debug("Calendar Spread: Need at least 2 expirations")
            return None
        
        strikes, expiration_pair = self.calculate_strikes(market.spx_price, option_chain)
        
        if not strikes or not expiration_pair:
            return None
        
        position = self.build_position(strikes, expiration_pair, option_chain, market.spx_price)
        
        if position:
            max_debit = self.params.get("max_debit", 3.0) * 100
            if abs(position.entry_credit) <= max_debit:
                logger.info(f"Calendar Spread: Debit ${abs(position.entry_credit)/100:.2f}")
                return position
        
        return None
    
    def calculate_strikes(self, spot_price: float,
                         option_chain: Dict) -> Tuple[List[float], Tuple[str, str]]:
        """
        Calculate calendar spread strikes and expirations
        
        Returns: ([atm_strike], (front_expiration, back_expiration))
        """
        expirations = option_chain.get("Expirations", [])
        if len(expirations) < 2:
            return [], None
        
        # Front month: nearest (0DTE preferred)
        front_exp = expirations[0]
        
        # Back month: ~7 days out (or next available)
        back_dte = self.params.get("back_dte", 7)
        target_back_date = datetime.now() + timedelta(days=back_dte)
        
        # Find expiration closest to target
        back_exp = None
        for exp in expirations[1:]:
            exp_date = datetime.strptime(exp, "%Y-%m-%d")
            if exp_date >= target_back_date:
                back_exp = exp
                break
        
        if not back_exp:
            back_exp = expirations[-1]  # Use furthest available
        
        # Get ATM strike
        options = option_chain.get(
            "Calls" if self.option_type == "CALL" else "Puts", {}
        ).get(front_exp, [])
        
        if not options:
            return [], None
        
        atm_strike = self.get_atm_strike(options, spot_price)
        
        return [atm_strike], (front_exp, back_exp)
    
    def build_position(self, strikes: List[float], expiration_pair: Tuple[str, str],
                      option_chain: Dict, spot_price: float) -> Optional[StrategyPosition]:
        """Build Calendar Spread position"""
        
        atm_strike = strikes[0]
        front_exp, back_exp = expiration_pair
        
        option_key = "Calls" if self.option_type == "CALL" else "Puts"
        
        front_options = option_chain.get(option_key, {}).get(front_exp, [])
        back_options = option_chain.get(option_key, {}).get(back_exp, [])
        
        front_option = self.find_option_by_strike(front_options, atm_strike, self.option_type)
        back_option = self.find_option_by_strike(back_options, atm_strike, self.option_type)
        
        if not front_option or not back_option:
            return None
        
        # Sell front (receive premium), buy back (pay premium)
        front_credit = float(front_option.get("Bid", 0))
        back_cost = float(back_option.get("Ask", 0))
        net_debit = (back_cost - front_credit) * 100
        
        if net_debit <= 0:
            # Should be a debit trade for calendars
            return None
        
        underlying = "SPXW"
        opt_char = "C" if self.option_type == "CALL" else "P"
        
        legs = [
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, front_exp, atm_strike, opt_char),
                strike=atm_strike,
                expiration=front_exp,
                option_type=self.option_type,
                action="SELL",
                quantity=1,
                entry_price=front_credit,
                theta=float(front_option.get("Theta", 0))
            ),
            OptionLeg(
                symbol=api_client.build_option_symbol(underlying, back_exp, atm_strike, opt_char),
                strike=atm_strike,
                expiration=back_exp,
                option_type=self.option_type,
                action="BUY",
                quantity=1,
                entry_price=back_cost,
                theta=float(back_option.get("Theta", 0))
            )
        ]
        
        # Max loss is the debit paid
        # Max profit is hard to calculate - depends on IV and time
        # Approximate as 50% of debit for target
        
        return StrategyPosition(
            strategy_name=self.name,
            legs=legs,
            entry_time=datetime.now(),
            entry_credit=-net_debit,  # Negative because debit
            max_profit=net_debit * 0.5,  # Conservative estimate
            max_loss=net_debit,
            notes=f"Front: {front_exp}, Back: {back_exp}"
        )
    
    def check_exit_conditions(self, position: StrategyPosition,
                             current_prices: Dict) -> Tuple[bool, str]:
        """Special exit logic for calendars"""
        
        # Standard checks
        should_exit, reason = super().check_exit_conditions(position, current_prices)
        if should_exit:
            return should_exit, reason
        
        # Close before front month expiration
        if position.legs:
            front_leg = next((l for l in position.legs if l.action == "SELL"), None)
            if front_leg:
                front_exp = datetime.strptime(front_leg.expiration, "%Y-%m-%d")
                if datetime.now().date() == front_exp.date():
                    return True, "FRONT_EXPIRATION"
        
        return False, ""


class PutCalendarSpread(CalendarSpreadStrategy):
    """Put Calendar Spread - slightly bearish bias"""
    def __init__(self):
        super().__init__("PUT")


class CallCalendarSpread(CalendarSpreadStrategy):
    """Call Calendar Spread - slightly bullish bias"""
    def __init__(self):
        super().__init__("CALL")
