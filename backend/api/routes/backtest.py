"""
Backtest Routes
===============
API endpoints for backtesting strategies
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from enum import Enum

from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from pydantic import BaseModel, Field
from loguru import logger
import numpy as np

router = APIRouter()


class BacktestStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class BacktestRequest(BaseModel):
    """Backtest request parameters"""
    strategy_name: str = Field(..., description="Strategy to backtest")
    start_date: str = Field(..., description="Start date YYYY-MM-DD")
    end_date: str = Field(..., description="End date YYYY-MM-DD")
    initial_capital: float = Field(default=100000, ge=10000)
    max_daily_trades: int = Field(default=5, ge=1, le=20)
    
    # Strategy parameters (optional overrides)
    strategy_params: Optional[Dict[str, Any]] = None
    
    # Risk parameters
    max_position_size: float = Field(default=0.05, ge=0.01, le=0.20)
    stop_loss_pct: float = Field(default=1.5, ge=0.5, le=5.0)
    take_profit_pct: float = Field(default=0.5, ge=0.1, le=1.0)
    
    # Entry filters
    min_premium: float = Field(default=1.0, ge=0.5)
    max_vix: float = Field(default=35, ge=10, le=80)
    min_vix: float = Field(default=12, ge=5, le=30)
    
    # Time filters
    entry_start_time: str = Field(default="09:45")
    entry_end_time: str = Field(default="14:30")
    exit_by_time: str = Field(default="15:45")


class TradeResult(BaseModel):
    """Individual trade result"""
    entry_date: str
    exit_date: str
    entry_price: float
    exit_price: float
    pnl: float
    pnl_pct: float
    hold_time_minutes: int
    exit_reason: str
    vix_at_entry: float
    spx_at_entry: float


class BacktestResult(BaseModel):
    """Backtest result summary"""
    id: str
    status: BacktestStatus
    strategy_name: str
    start_date: str
    end_date: str
    
    # Performance metrics
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    win_rate: float = 0.0
    
    total_pnl: float = 0.0
    total_return_pct: float = 0.0
    
    avg_winner: float = 0.0
    avg_loser: float = 0.0
    profit_factor: float = 0.0
    expectancy: float = 0.0
    
    max_drawdown: float = 0.0
    max_drawdown_pct: float = 0.0
    
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0
    
    avg_hold_time_minutes: float = 0.0
    
    # Equity curve
    equity_curve: List[Dict[str, Any]] = []
    
    # Individual trades
    trades: List[TradeResult] = []
    
    # Monthly breakdown
    monthly_returns: Dict[str, float] = {}
    
    # Error message if failed
    error_message: Optional[str] = None


# In-memory storage for backtest results (would use database in production)
backtest_results: Dict[str, BacktestResult] = {}
backtest_counter = 0


@router.post("/run", response_model=BacktestResult)
async def run_backtest(
    request: BacktestRequest,
    background_tasks: BackgroundTasks
):
    """Start a new backtest"""
    global backtest_counter
    backtest_counter += 1
    backtest_id = f"bt_{backtest_counter}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    # Validate dates
    try:
        start = datetime.fromisoformat(request.start_date)
        end = datetime.fromisoformat(request.end_date)
        if start >= end:
            raise ValueError("Start date must be before end date")
        if end > datetime.now():
            raise ValueError("End date cannot be in the future")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # Validate strategy
    from backend.strategies import ALL_STRATEGIES
    if request.strategy_name not in ALL_STRATEGIES:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown strategy: {request.strategy_name}. Available: {list(ALL_STRATEGIES.keys())}"
        )
    
    # Create initial result
    result = BacktestResult(
        id=backtest_id,
        status=BacktestStatus.PENDING,
        strategy_name=request.strategy_name,
        start_date=request.start_date,
        end_date=request.end_date
    )
    backtest_results[backtest_id] = result
    
    # Run backtest in background
    background_tasks.add_task(
        _run_backtest_task,
        backtest_id,
        request
    )
    
    return result


async def _run_backtest_task(backtest_id: str, request: BacktestRequest):
    """Background task to run backtest"""
    result = backtest_results[backtest_id]
    result.status = BacktestStatus.RUNNING
    
    try:
        # Simulate backtest (in production, would use historical data)
        trades = _simulate_backtest(request)
        
        # Calculate metrics
        result.total_trades = len(trades)
        result.trades = trades
        
        if trades:
            pnls = [t.pnl for t in trades]
            winners = [t for t in trades if t.pnl > 0]
            losers = [t for t in trades if t.pnl <= 0]
            
            result.winning_trades = len(winners)
            result.losing_trades = len(losers)
            result.win_rate = len(winners) / len(trades)
            result.total_pnl = sum(pnls)
            result.total_return_pct = (result.total_pnl / request.initial_capital) * 100
            
            if winners:
                result.avg_winner = sum(t.pnl for t in winners) / len(winners)
            if losers:
                result.avg_loser = sum(t.pnl for t in losers) / len(losers)
            
            if losers and result.avg_loser != 0:
                result.profit_factor = abs(result.avg_winner * len(winners)) / abs(result.avg_loser * len(losers))
            
            result.expectancy = (result.win_rate * result.avg_winner) - ((1 - result.win_rate) * abs(result.avg_loser))
            
            # Calculate drawdown
            equity = [request.initial_capital]
            for t in trades:
                equity.append(equity[-1] + t.pnl)
            
            peak = equity[0]
            max_dd = 0
            for e in equity:
                if e > peak:
                    peak = e
                dd = peak - e
                if dd > max_dd:
                    max_dd = dd
            
            result.max_drawdown = max_dd
            result.max_drawdown_pct = (max_dd / request.initial_capital) * 100
            
            # Build equity curve
            result.equity_curve = [
                {"date": t.exit_date, "equity": request.initial_capital + sum(pnls[:i+1]), "pnl": t.pnl}
                for i, t in enumerate(trades)
            ]
            
            # Calculate ratios
            if len(pnls) > 1:
                returns = np.array(pnls) / request.initial_capital
                result.sharpe_ratio = (np.mean(returns) / np.std(returns)) * np.sqrt(252) if np.std(returns) > 0 else 0
                
                downside_returns = returns[returns < 0]
                if len(downside_returns) > 0 and np.std(downside_returns) > 0:
                    result.sortino_ratio = (np.mean(returns) / np.std(downside_returns)) * np.sqrt(252)
            
            if result.max_drawdown_pct > 0:
                result.calmar_ratio = result.total_return_pct / result.max_drawdown_pct
            
            result.avg_hold_time_minutes = sum(t.hold_time_minutes for t in trades) / len(trades)
            
            # Monthly returns
            monthly = {}
            for t in trades:
                month = t.exit_date[:7]
                monthly[month] = monthly.get(month, 0) + t.pnl
            result.monthly_returns = monthly
        
        result.status = BacktestStatus.COMPLETED
        
    except Exception as e:
        logger.error(f"Backtest {backtest_id} failed: {e}")
        result.status = BacktestStatus.FAILED
        result.error_message = str(e)


def _simulate_backtest(request: BacktestRequest) -> List[TradeResult]:
    """
    Simulate backtest with realistic trade outcomes
    In production, this would use actual historical option data
    """
    trades = []
    
    start = datetime.fromisoformat(request.start_date)
    end = datetime.fromisoformat(request.end_date)
    
    current_date = start
    
    # Strategy-specific win rates (based on historical data)
    strategy_profiles = {
        "iron_condor": {"base_win_rate": 0.75, "avg_credit": 2.50, "avg_risk": 7.50},
        "bull_put_spread": {"base_win_rate": 0.72, "avg_credit": 1.50, "avg_risk": 3.50},
        "bear_call_spread": {"base_win_rate": 0.72, "avg_credit": 1.50, "avg_risk": 3.50},
        "iron_butterfly": {"base_win_rate": 0.40, "avg_credit": 5.00, "avg_risk": 5.00},
        "long_straddle": {"base_win_rate": 0.35, "avg_credit": -8.00, "avg_risk": 8.00},
        "long_strangle": {"base_win_rate": 0.30, "avg_credit": -4.00, "avg_risk": 4.00},
        "put_ratio_spread": {"base_win_rate": 0.55, "avg_credit": 1.00, "avg_risk": 4.00},
        "call_ratio_spread": {"base_win_rate": 0.55, "avg_credit": 1.00, "avg_risk": 4.00},
        "calendar_spread": {"base_win_rate": 0.50, "avg_credit": -3.00, "avg_risk": 3.00}
    }
    
    profile = strategy_profiles.get(
        request.strategy_name,
        {"base_win_rate": 0.60, "avg_credit": 2.00, "avg_risk": 5.00}
    )
    
    np.random.seed(42)  # For reproducibility
    
    while current_date <= end:
        # Skip weekends
        if current_date.weekday() >= 5:
            current_date += timedelta(days=1)
            continue
        
        # Simulate VIX for the day
        vix = np.random.uniform(12, 30)
        
        # Skip if VIX outside range
        if vix > request.max_vix or vix < request.min_vix:
            current_date += timedelta(days=1)
            continue
        
        # Simulate SPX price
        spx = np.random.uniform(4800, 5200)
        
        # Determine number of trades for the day
        num_trades = np.random.randint(1, min(3, request.max_daily_trades + 1))
        
        for _ in range(num_trades):
            # Adjust win rate based on VIX
            vix_factor = 1.0 if vix < 20 else (0.9 if vix < 25 else 0.8)
            win_rate = profile["base_win_rate"] * vix_factor
            
            # Determine outcome
            is_winner = np.random.random() < win_rate
            
            # Calculate P&L
            if is_winner:
                # Winners typically capture 50-80% of credit
                pnl = profile["avg_credit"] * np.random.uniform(0.5, 0.8) * 100  # Per contract
            else:
                # Losers
                if np.random.random() < 0.7:
                    # Most losses are stopped out
                    pnl = -profile["avg_risk"] * request.stop_loss_pct * 100
                else:
                    # Some losses are larger
                    pnl = -profile["avg_risk"] * np.random.uniform(1.5, 2.5) * 100
            
            # Hold time
            hold_time = np.random.randint(30, 300)
            
            exit_reasons = ["take_profit", "stop_loss", "time_exit", "manual"]
            exit_reason = exit_reasons[0] if is_winner else exit_reasons[1]
            
            entry_time = current_date.replace(
                hour=np.random.randint(9, 14),
                minute=np.random.randint(0, 59)
            )
            exit_time = entry_time + timedelta(minutes=hold_time)
            
            trades.append(TradeResult(
                entry_date=entry_time.isoformat(),
                exit_date=exit_time.isoformat(),
                entry_price=profile["avg_credit"],
                exit_price=profile["avg_credit"] - (pnl / 100),
                pnl=pnl,
                pnl_pct=(pnl / request.initial_capital) * 100,
                hold_time_minutes=hold_time,
                exit_reason=exit_reason,
                vix_at_entry=vix,
                spx_at_entry=spx
            ))
        
        current_date += timedelta(days=1)
    
    return trades


@router.get("/{backtest_id}", response_model=BacktestResult)
async def get_backtest(backtest_id: str):
    """Get backtest result by ID"""
    if backtest_id not in backtest_results:
        raise HTTPException(status_code=404, detail="Backtest not found")
    return backtest_results[backtest_id]


@router.get("/", response_model=List[BacktestResult])
async def list_backtests(
    strategy: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(default=20, ge=1, le=100)
):
    """List all backtests"""
    results = list(backtest_results.values())
    
    if strategy:
        results = [r for r in results if r.strategy_name == strategy]
    
    if status:
        results = [r for r in results if r.status == status]
    
    return sorted(results, key=lambda x: x.id, reverse=True)[:limit]


@router.delete("/{backtest_id}")
async def delete_backtest(backtest_id: str):
    """Delete a backtest result"""
    if backtest_id not in backtest_results:
        raise HTTPException(status_code=404, detail="Backtest not found")
    
    del backtest_results[backtest_id]
    return {"message": f"Backtest {backtest_id} deleted"}


@router.get("/{backtest_id}/equity-curve")
async def get_equity_curve(backtest_id: str):
    """Get equity curve data for charting"""
    if backtest_id not in backtest_results:
        raise HTTPException(status_code=404, detail="Backtest not found")
    
    result = backtest_results[backtest_id]
    return {
        "backtest_id": backtest_id,
        "equity_curve": result.equity_curve,
        "initial_capital": 100000  # Would be from request
    }


@router.get("/{backtest_id}/trades")
async def get_backtest_trades(
    backtest_id: str,
    outcome: Optional[str] = Query(None, description="Filter by 'winners' or 'losers'")
):
    """Get individual trades from backtest"""
    if backtest_id not in backtest_results:
        raise HTTPException(status_code=404, detail="Backtest not found")
    
    result = backtest_results[backtest_id]
    trades = result.trades
    
    if outcome == "winners":
        trades = [t for t in trades if t.pnl > 0]
    elif outcome == "losers":
        trades = [t for t in trades if t.pnl <= 0]
    
    return {"trades": trades, "count": len(trades)}
