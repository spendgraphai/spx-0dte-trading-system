"""
Base Strategy Class
==================
Abstract base class for all options trading strategies
"""

from abc import ABC, abstractmethod
from datetime import datetime, time
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import uuid

from loguru import logger

from backend.config.settings import settings
from backend.config.strategies import STRATEGY_CONFIGS
from backend.core.market_data import MarketSnapshot
from backend.core.order_manager import OrderLeg, SpreadOrder


class PositionStatus(Enum):
    PENDING = "pending"
    OPEN = "open"
    CLOSED = "closed"
    EXPIRED = "expired"


@dataclass
class OptionLeg:
    """Represents a single option leg in a position"""
    symbol: str
    strike: float
    expiration: str
    option_type: str  # CALL or PUT
    action: str  # BUY or SELL
    quantity: int
    entry_price: float = 0.0
    current_price: float = 0.0
    
    # Greeks
    delta: float = 0.0
    gamma: float = 0.0
    theta: float = 0.0
    vega: float = 0.0
    
    def to_dict(self) -> Dict:
        return {
            "symbol": self.symbol,
            "strike": self.strike,
            "expiration": self.expiration,
            "option_type": self.option_type,
            "action": self.action,
            "quantity": self.quantity,
            "entry_price": self.entry_price,
            "current_price": self.current_price,
            "delta": self.delta,
            "gamma": self.gamma,
            "theta": self.theta,
            "vega": self.vega
        }


@dataclass
class StrategyPosition:
    """Represents an open strategy position"""
    position_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    strategy_name: str = ""
    underlying: str = "SPX"
    
    # Legs
    legs: List[OptionLeg] = field(default_factory=list)
    
    # Entry details
    entry_time: datetime = field(default_factory=datetime.now)
    entry_credit: float = 0.0  # Positive for credit, negative for debit
    
    # Risk/Reward
    max_profit: float = 0.0
    max_loss: float = 0.0
    
    # Current state
    status: PositionStatus = PositionStatus.PENDING
    current_value: float = 0.0
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    
    # Exit details
    exit_time: Optional[datetime] = None
    exit_reason: Optional[str] = None
    
    # Order tracking
    entry_order_id: Optional[str] = None
    exit_order_id: Optional[str] = None
    
    # Analysis
    ai_analysis: Optional[str] = None
    notes: Optional[str] = None
    
    @property
    def profit_target(self) -> float:
        """Calculate profit target based on config"""
        return self.max_profit * (settings.trading.profit_target_pct / 100)
    
    @property
    def stop_loss(self) -> float:
        """Calculate stop loss level"""
        return abs(self.entry_credit) * (settings.trading.stop_loss_pct / 100)
    
    @property
    def net_delta(self) -> float:
        """Calculate net delta of position"""
        return sum(
            leg.delta * leg.quantity * (1 if leg.action == "BUY" else -1)
            for leg in self.legs
        )
    
    @property
    def net_theta(self) -> float:
        """Calculate net theta of position"""
        return sum(
            leg.theta * leg.quantity * (1 if leg.action == "BUY" else -1)
            for leg in self.legs
        )
    
    def to_dict(self) -> Dict:
        return {
            "position_id": self.position_id,
            "strategy_name": self.strategy_name,
            "underlying": self.underlying,
            "legs": [leg.to_dict() for leg in self.legs],
            "entry_time": self.entry_time.isoformat(),
            "entry_credit": self.entry_credit,
            "max_profit": self.max_profit,
            "max_loss": self.max_loss,
            "status": self.status.value,
            "current_value": self.current_value,
            "unrealized_pnl": self.unrealized_pnl,
            "realized_pnl": self.realized_pnl,
            "profit_target": self.profit_target,
            "stop_loss": self.stop_loss,
            "net_delta": self.net_delta,
            "net_theta": self.net_theta,
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "exit_reason": self.exit_reason,
            "ai_analysis": self.ai_analysis
        }


class BaseStrategy(ABC):
    """
    Abstract base class for all options trading strategies
    
    All strategies must implement:
    - scan_for_entry(): Look for trade opportunities
    - calculate_strikes(): Determine optimal strikes
    - build_position(): Construct the position
    - check_exit_conditions(): Determine if position should be closed
    """
    
    def __init__(self, name: str, config_key: str = None):
        self.name = name
        self.config_key = config_key or name.lower().replace(" ", "_")
        self.config = STRATEGY_CONFIGS.get(self.config_key, {})
        self.positions: List[StrategyPosition] = []
        self.daily_trades = 0
        self.daily_pnl = 0.0
        
    @abstractmethod
    async def scan_for_entry(self, market: MarketSnapshot, 
                            option_chain: Dict) -> Optional[StrategyPosition]:
        """
        Scan market conditions for entry opportunity
        
        Returns:
            StrategyPosition if entry criteria met, None otherwise
        """
        pass
    
    @abstractmethod
    def calculate_strikes(self, spot_price: float, 
                         option_chain: Dict) -> Tuple[List[float], str]:
        """
        Calculate optimal strikes for the strategy
        
        Returns:
            (list of strikes, expiration date)
        """
        pass
    
    @abstractmethod
    def build_position(self, strikes: List[float], expiration: str,
                      option_chain: Dict, spot_price: float) -> Optional[StrategyPosition]:
        """
        Build strategy position from strikes
        
        Returns:
            StrategyPosition or None if can't be constructed
        """
        pass
    
    def check_entry_conditions(self, market: MarketSnapshot) -> Tuple[bool, str]:
        """
        Check if general entry conditions are met
        
        Returns:
            (allowed, reason)
        """
        now = datetime.now()
        
        # Check trading hours
        market_open = time(9, 30)
        no_new_trades = time(15, 30)
        
        if now.time() < market_open:
            return False, "Market not yet open"
        
        if now.time() > no_new_trades:
            return False, "Past cutoff time for new trades"
        
        # Check VIX conditions
        vix_range = self.config.get("best_conditions", {}).get("vix_range", [0, 100])
        if not (vix_range[0] <= market.vix <= vix_range[1]):
            return False, f"VIX {market.vix:.1f} outside range {vix_range}"
        
        # Check daily trade limit
        max_daily = self.config.get("risk_params", {}).get("max_daily_trades", 10)
        if self.daily_trades >= max_daily:
            return False, f"Daily trade limit reached ({max_daily})"
        
        # Check if strategy prefers certain trend
        preferred_trend = self.config.get("best_conditions", {}).get("trend")
        if preferred_trend and preferred_trend != "NEUTRAL":
            if isinstance(preferred_trend, list):
                if market.trend not in preferred_trend:
                    return False, f"Trend {market.trend} not in {preferred_trend}"
            elif market.trend != preferred_trend:
                return False, f"Trend {market.trend} != {preferred_trend}"
        
        return True, "Entry conditions met"
    
    def check_exit_conditions(self, position: StrategyPosition,
                             current_prices: Dict) -> Tuple[bool, str]:
        """
        Check if position should be closed
        
        Returns:
            (should_exit, reason)
        """
        # Calculate current P&L
        position.current_value = self._calculate_position_value(position, current_prices)
        position.unrealized_pnl = position.entry_credit - position.current_value
        
        # Check profit target
        if position.unrealized_pnl >= position.profit_target:
            return True, "PROFIT_TARGET"
        
        # Check stop loss
        if position.unrealized_pnl <= -position.stop_loss:
            return True, "STOP_LOSS"
        
        # Time-based exit for 0DTE
        now = datetime.now()
        if position.legs:
            exp_date = datetime.strptime(position.legs[0].expiration, "%Y-%m-%d").date()
            if exp_date == now.date():
                # 0DTE - close by 3:50 PM
                if now.time() >= time(15, 50):
                    return True, "TIME_EXIT_0DTE"
        
        return False, ""
    
    def _calculate_position_value(self, position: StrategyPosition,
                                  current_prices: Dict) -> float:
        """Calculate current value of position to close"""
        total_value = 0.0
        for leg in position.legs:
            price = current_prices.get(leg.symbol, leg.current_price)
            # To close: reverse the action
            # If we sold, we buy back (pay the ask)
            # If we bought, we sell (receive the bid)
            multiplier = -1 if leg.action == "SELL" else 1
            total_value += price * leg.quantity * multiplier * 100
        return total_value
    
    def find_option_by_delta(self, options: List[Dict], 
                            target_delta: float,
                            option_type: str) -> Optional[Dict]:
        """Find option closest to target delta"""
        filtered = [o for o in options if o.get("Type", "").upper() == option_type.upper()]
        
        if not filtered:
            return None
        
        # Sort by distance from target delta (use absolute delta)
        filtered.sort(key=lambda x: abs(abs(float(x.get("Delta", 0))) - target_delta))
        return filtered[0]
    
    def find_option_by_strike(self, options: List[Dict],
                             strike: float,
                             option_type: str) -> Optional[Dict]:
        """Find option at specific strike"""
        for option in options:
            if (float(option.get("StrikePrice", 0)) == strike and 
                option.get("Type", "").upper() == option_type.upper()):
                return option
        return None
    
    def get_atm_strike(self, options: List[Dict], spot_price: float) -> float:
        """Get at-the-money strike"""
        strikes = sorted(set(float(o.get("StrikePrice", 0)) for o in options))
        if not strikes:
            return round(spot_price / 5) * 5  # Round to nearest 5
        
        # Find strike closest to spot
        return min(strikes, key=lambda x: abs(x - spot_price))
    
    def build_order_legs(self, position: StrategyPosition, 
                        is_closing: bool = False) -> List[OrderLeg]:
        """Build order legs for position"""
        order_legs = []
        
        for leg in position.legs:
            if is_closing:
                # Reverse action for closing
                action = "BUYTOCLOSE" if leg.action == "SELL" else "SELLTOCLOSE"
            else:
                action = "SELLTOOPEN" if leg.action == "SELL" else "BUYTOOPEN"
            
            order_legs.append(OrderLeg(
                symbol=leg.symbol,
                quantity=leg.quantity,
                action=action
            ))
        
        return order_legs
    
    def reset_daily_stats(self):
        """Reset daily statistics"""
        self.daily_trades = 0
        self.daily_pnl = 0.0
    
    def record_trade(self, pnl: float):
        """Record completed trade"""
        self.daily_trades += 1
        self.daily_pnl += pnl
