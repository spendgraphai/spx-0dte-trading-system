"""
Risk Manager
============
Portfolio-level risk management and position sizing
"""

from datetime import datetime, date, time
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from loguru import logger

from backend.config.settings import settings
from backend.strategies import StrategyPosition, PositionStatus


@dataclass
class DailyStats:
    """Daily trading statistics"""
    date: date = field(default_factory=date.today)
    trades_taken: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    scratch_trades: int = 0
    total_pnl: float = 0.0
    realized_pnl: float = 0.0
    unrealized_pnl: float = 0.0
    max_drawdown: float = 0.0
    peak_pnl: float = 0.0
    fees_paid: float = 0.0
    
    # Strategy breakdown
    strategy_pnl: Dict[str, float] = field(default_factory=dict)
    strategy_trades: Dict[str, int] = field(default_factory=dict)
    
    @property
    def win_rate(self) -> float:
        if self.trades_taken == 0:
            return 0.0
        return self.winning_trades / self.trades_taken * 100
    
    @property
    def avg_win(self) -> float:
        if self.winning_trades == 0:
            return 0.0
        # Approximation - would need to track individual wins
        return self.realized_pnl / self.winning_trades if self.realized_pnl > 0 else 0
    
    @property
    def avg_loss(self) -> float:
        if self.losing_trades == 0:
            return 0.0
        return abs(self.realized_pnl) / self.losing_trades if self.realized_pnl < 0 else 0
    
    def to_dict(self) -> Dict:
        return {
            "date": self.date.isoformat(),
            "trades_taken": self.trades_taken,
            "winning_trades": self.winning_trades,
            "losing_trades": self.losing_trades,
            "win_rate": f"{self.win_rate:.1f}%",
            "total_pnl": self.total_pnl,
            "realized_pnl": self.realized_pnl,
            "unrealized_pnl": self.unrealized_pnl,
            "max_drawdown": self.max_drawdown,
            "fees_paid": self.fees_paid,
            "strategy_pnl": self.strategy_pnl
        }


class RiskManager:
    """
    Risk Management System
    
    Responsibilities:
    - Position sizing
    - Daily loss limits
    - Maximum position limits
    - Greeks exposure monitoring
    - Drawdown tracking
    """
    
    def __init__(self):
        self.config = settings.trading
        self.daily_stats = DailyStats()
        self.positions: List[StrategyPosition] = []
        self._reset_if_new_day()
    
    def _reset_if_new_day(self):
        """Reset daily stats if new trading day"""
        if self.daily_stats.date != date.today():
            logger.info(f"New trading day - resetting stats. Previous: {self.daily_stats.to_dict()}")
            self.daily_stats = DailyStats()
    
    def can_take_trade(self, position: StrategyPosition) -> Tuple[bool, str]:
        """
        Evaluate if a new trade should be allowed
        
        Returns:
            (allowed, reason)
        """
        self._reset_if_new_day()
        
        # Check daily loss limit
        if self.daily_stats.total_pnl <= -self.config.max_daily_loss:
            return False, f"Daily loss limit reached: ${self.daily_stats.total_pnl:.2f}"
        
        # Check if this trade could exceed daily loss limit
        potential_total_loss = self.daily_stats.total_pnl - position.max_loss
        if potential_total_loss < -self.config.max_daily_loss * 1.5:
            return False, f"Trade could exceed risk limits. Max loss: ${position.max_loss:.2f}"
        
        # Check max open positions
        open_positions = [p for p in self.positions if p.status == PositionStatus.OPEN]
        if len(open_positions) >= self.config.max_open_positions:
            return False, f"Max positions ({self.config.max_open_positions}) reached"
        
        # Check time of day
        now = datetime.now()
        cutoff = datetime.strptime(self.config.no_new_trades_after, "%H:%M").time()
        if now.time() > cutoff:
            return False, f"No new trades after {self.config.no_new_trades_after}"
        
        # Check market hours
        market_open = datetime.strptime(self.config.market_open, "%H:%M").time()
        if now.time() < market_open:
            return False, "Market not yet open"
        
        # Check position size
        max_contracts = self.config.max_position_size
        if position.legs and position.legs[0].quantity > max_contracts:
            return False, f"Position size {position.legs[0].quantity} exceeds max {max_contracts}"
        
        # Check for duplicate strategy
        open_same_strategy = [
            p for p in open_positions 
            if p.strategy_name == position.strategy_name
        ]
        if len(open_same_strategy) >= 2:
            return False, f"Already have 2 open {position.strategy_name} positions"
        
        return True, "Trade approved"
    
    def calculate_position_size(
        self,
        strategy_name: str,
        max_loss_per_contract: float,
        win_rate: float = 0.50,
        confidence: float = 0.5
    ) -> int:
        """
        Calculate optimal position size using modified Kelly Criterion
        
        Args:
            strategy_name: Name of strategy
            max_loss_per_contract: Maximum loss per contract
            win_rate: Historical win rate
            confidence: AI confidence in trade
        """
        self._reset_if_new_day()
        
        # Remaining risk budget
        remaining_risk = self.config.max_daily_loss + self.daily_stats.total_pnl
        
        if remaining_risk <= 0:
            return 0
        
        # Risk per trade: 20-30% of remaining budget, adjusted by confidence
        base_risk_pct = 0.25
        risk_pct = base_risk_pct * confidence
        risk_per_trade = remaining_risk * risk_pct
        
        # Calculate contracts
        if max_loss_per_contract <= 0:
            return 1
        
        contracts = int(risk_per_trade / max_loss_per_contract)
        
        # Apply limits
        contracts = min(contracts, self.config.max_position_size)
        contracts = max(contracts, 1)  # At least 1 contract
        
        logger.debug(f"Position size for {strategy_name}: {contracts} contracts "
                    f"(risk: ${risk_per_trade:.2f}, max loss/contract: ${max_loss_per_contract:.2f})")
        
        return contracts
    
    def add_position(self, position: StrategyPosition):
        """Add new position to tracking"""
        self.positions.append(position)
        logger.info(f"Position added: {position.strategy_name} ({position.position_id})")
    
    def update_position(self, position: StrategyPosition, current_pnl: float) -> str:
        """
        Update position P&L and check for risk triggers
        
        Returns:
            Action: "HOLD", "CLOSE_PROFIT", "CLOSE_STOP", "CLOSE_TIME"
        """
        position.unrealized_pnl = current_pnl
        
        # Update daily stats
        self._update_daily_stats()
        
        # Check profit target (50% of max profit default)
        profit_target = position.max_profit * (self.config.profit_target_pct / 100)
        if current_pnl >= profit_target:
            logger.info(f"Position hit profit target: ${current_pnl:.2f} >= ${profit_target:.2f}")
            return "CLOSE_PROFIT"
        
        # Check stop loss (100% of credit default)
        stop_loss = abs(position.entry_credit) * (self.config.stop_loss_pct / 100)
        if current_pnl <= -stop_loss:
            logger.warning(f"Position hit stop loss: ${current_pnl:.2f} <= -${stop_loss:.2f}")
            return "CLOSE_STOP"
        
        # Check time-based exit for 0DTE
        now = datetime.now()
        if position.legs:
            exp_str = position.legs[0].expiration
            exp_date = datetime.strptime(exp_str, "%Y-%m-%d").date()
            if exp_date == now.date() and now.time() >= time(15, 45):
                logger.info("0DTE position - time exit triggered")
                return "CLOSE_TIME"
        
        return "HOLD"
    
    def close_position(self, position: StrategyPosition, reason: str, final_pnl: float):
        """Record position closure"""
        position.status = PositionStatus.CLOSED
        position.realized_pnl = final_pnl
        position.exit_time = datetime.now()
        position.exit_reason = reason
        
        # Update daily stats
        self.daily_stats.trades_taken += 1
        self.daily_stats.realized_pnl += final_pnl
        
        if final_pnl > 1:  # Small threshold for "win"
            self.daily_stats.winning_trades += 1
        elif final_pnl < -1:
            self.daily_stats.losing_trades += 1
        else:
            self.daily_stats.scratch_trades += 1
        
        # Update strategy breakdown
        strategy = position.strategy_name
        self.daily_stats.strategy_pnl[strategy] = \
            self.daily_stats.strategy_pnl.get(strategy, 0) + final_pnl
        self.daily_stats.strategy_trades[strategy] = \
            self.daily_stats.strategy_trades.get(strategy, 0) + 1
        
        self._update_daily_stats()
        
        logger.info(f"Position closed ({reason}): {strategy} | P&L: ${final_pnl:.2f}")
    
    def _update_daily_stats(self):
        """Recalculate daily statistics"""
        # Calculate unrealized P&L from open positions
        open_positions = [p for p in self.positions if p.status == PositionStatus.OPEN]
        self.daily_stats.unrealized_pnl = sum(p.unrealized_pnl for p in open_positions)
        
        # Total P&L
        self.daily_stats.total_pnl = \
            self.daily_stats.realized_pnl + self.daily_stats.unrealized_pnl
        
        # Track drawdown
        if self.daily_stats.total_pnl > self.daily_stats.peak_pnl:
            self.daily_stats.peak_pnl = self.daily_stats.total_pnl
        
        current_drawdown = self.daily_stats.peak_pnl - self.daily_stats.total_pnl
        if current_drawdown > self.daily_stats.max_drawdown:
            self.daily_stats.max_drawdown = current_drawdown
    
    def get_portfolio_greeks(self) -> Dict[str, float]:
        """Calculate aggregate portfolio Greeks"""
        open_positions = [p for p in self.positions if p.status == PositionStatus.OPEN]
        
        total_delta = 0.0
        total_gamma = 0.0
        total_theta = 0.0
        total_vega = 0.0
        
        for position in open_positions:
            for leg in position.legs:
                multiplier = 1 if leg.action == "BUY" else -1
                total_delta += leg.delta * leg.quantity * multiplier * 100
                total_gamma += leg.gamma * leg.quantity * multiplier * 100
                total_theta += leg.theta * leg.quantity * multiplier * 100
                total_vega += leg.vega * leg.quantity * multiplier * 100
        
        return {
            "delta": round(total_delta, 2),
            "gamma": round(total_gamma, 4),
            "theta": round(total_theta, 2),
            "vega": round(total_vega, 2)
        }
    
    def get_open_positions(self) -> List[StrategyPosition]:
        """Get all open positions"""
        return [p for p in self.positions if p.status == PositionStatus.OPEN]
    
    def get_daily_summary(self) -> Dict:
        """Get daily trading summary"""
        self._reset_if_new_day()
        self._update_daily_stats()
        
        return {
            **self.daily_stats.to_dict(),
            "open_positions": len(self.get_open_positions()),
            "portfolio_greeks": self.get_portfolio_greeks(),
            "remaining_risk_budget": self.config.max_daily_loss + self.daily_stats.total_pnl
        }
    
    def get_risk_metrics(self) -> Dict:
        """Get current risk metrics"""
        return {
            "daily_pnl": self.daily_stats.total_pnl,
            "max_daily_loss": self.config.max_daily_loss,
            "remaining_budget": self.config.max_daily_loss + self.daily_stats.total_pnl,
            "utilization": abs(self.daily_stats.total_pnl) / self.config.max_daily_loss * 100,
            "open_positions": len(self.get_open_positions()),
            "max_positions": self.config.max_open_positions,
            "greeks": self.get_portfolio_greeks(),
            "max_drawdown_today": self.daily_stats.max_drawdown
        }


# Singleton instance
risk_manager = RiskManager()
