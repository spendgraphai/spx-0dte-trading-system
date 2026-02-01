"""
Trading Routes
==============
API endpoints for trading operations
"""

from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from pydantic import BaseModel, Field
from loguru import logger

from backend.api.routes.auth import get_current_user
from backend.database import User
from backend.core import market_data, order_manager, OrderType, SpreadOrder
from backend.strategies import ALL_STRATEGIES, StrategyPosition
from backend.agent import trading_agent, risk_manager

router = APIRouter()


# ==================== Schemas ====================

class TradeRequest(BaseModel):
    strategy: str = Field(..., description="Strategy name (e.g., 'iron_condor')")
    quantity: int = Field(default=1, ge=1, le=10)
    custom_params: Optional[Dict[str, Any]] = None


class TradeResponse(BaseModel):
    success: bool
    message: str
    position_id: Optional[str] = None
    order_id: Optional[str] = None
    details: Optional[Dict] = None


class ExitRequest(BaseModel):
    position_id: str
    reason: Optional[str] = "manual"


class AgentDecisionRequest(BaseModel):
    force_decision: bool = False


# ==================== Routes ====================

@router.get("/strategies")
async def list_strategies():
    """List all available trading strategies"""
    strategies = []
    for key, strategy_class in ALL_STRATEGIES.items():
        strategy = strategy_class()
        strategies.append({
            "key": key,
            "name": strategy.name,
            "config": strategy.config,
            "enabled": strategy.config.get("enabled", True)
        })
    return {"strategies": strategies}


@router.post("/scan")
async def scan_for_trades(current_user: User = Depends(get_current_user)):
    """Scan all strategies for trade opportunities"""
    
    snapshot = market_data.snapshot
    option_chain = await market_data.get_option_chain_snapshot()
    
    opportunities = []
    
    for key, strategy_class in ALL_STRATEGIES.items():
        try:
            strategy = strategy_class()
            position = await strategy.scan_for_entry(snapshot, option_chain)
            
            if position:
                can_trade, reason = risk_manager.can_take_trade(position)
                opportunities.append({
                    "strategy": key,
                    "strategy_name": strategy.name,
                    "can_trade": can_trade,
                    "reason": reason if not can_trade else "Trade opportunity found",
                    "position": position.to_dict() if position else None
                })
        except Exception as e:
            logger.error(f"Error scanning {key}: {e}")
    
    return {
        "timestamp": datetime.now().isoformat(),
        "market": {
            "spx": snapshot.spx_price,
            "vix": snapshot.vix,
            "trend": snapshot.trend
        },
        "opportunities": opportunities
    }


@router.post("/execute", response_model=TradeResponse)
async def execute_trade(
    request: TradeRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    """Execute a trade for specified strategy"""
    
    if request.strategy not in ALL_STRATEGIES:
        raise HTTPException(status_code=400, detail=f"Unknown strategy: {request.strategy}")
    
    try:
        # Get strategy instance
        strategy_class = ALL_STRATEGIES[request.strategy]
        strategy = strategy_class()
        
        # Get market data
        snapshot = market_data.snapshot
        option_chain = await market_data.get_option_chain_snapshot()
        
        # Scan for entry
        position = await strategy.scan_for_entry(snapshot, option_chain)
        
        if not position:
            return TradeResponse(
                success=False,
                message="No valid trade setup found for current market conditions"
            )
        
        # Check risk limits
        can_trade, reason = risk_manager.can_take_trade(position)
        if not can_trade:
            return TradeResponse(
                success=False,
                message=reason
            )
        
        # Adjust quantity if specified
        if request.quantity > 1:
            for leg in position.legs:
                leg.quantity = request.quantity
            position.entry_credit *= request.quantity
            position.max_profit *= request.quantity
            position.max_loss *= request.quantity
        
        # Build and submit order
        order_legs = strategy.build_order_legs(position, is_closing=False)
        order = await order_manager.create_spread_order(
            legs=[{"symbol": l.symbol, "quantity": l.quantity, "action": l.action} for l in order_legs],
            limit_price=position.entry_credit / 100,  # Convert to per-share
            order_type=OrderType.LIMIT
        )
        
        success, message = await order_manager.submit_order(order)
        
        if success:
            position.entry_order_id = order.order_id
            position.status = "OPEN" if order.status.value == "filled" else "PENDING"
            risk_manager.add_position(position)
            
            return TradeResponse(
                success=True,
                message=message,
                position_id=position.position_id,
                order_id=order.order_id,
                details=position.to_dict()
            )
        else:
            return TradeResponse(
                success=False,
                message=message
            )
            
    except Exception as e:
        logger.error(f"Trade execution error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/exit", response_model=TradeResponse)
async def exit_position(
    request: ExitRequest,
    current_user: User = Depends(get_current_user)
):
    """Exit an open position"""
    
    # Find position
    position = None
    for p in risk_manager.positions:
        if p.position_id == request.position_id:
            position = p
            break
    
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    
    if position.status.value not in ["open", "pending"]:
        raise HTTPException(status_code=400, detail="Position is not open")
    
    try:
        # Get current prices
        current_prices = {}  # TODO: fetch current option prices
        
        # Build closing order
        strategy_class = ALL_STRATEGIES.get(
            position.strategy_name.lower().replace(" ", "_"),
            list(ALL_STRATEGIES.values())[0]
        )
        strategy = strategy_class()
        order_legs = strategy.build_order_legs(position, is_closing=True)
        
        order = await order_manager.create_spread_order(
            legs=[{"symbol": l.symbol, "quantity": l.quantity, "action": l.action} for l in order_legs],
            order_type=OrderType.MARKET  # Market order for exits
        )
        
        success, message = await order_manager.submit_order(order)
        
        if success:
            # Calculate final P&L (approximate for now)
            final_pnl = position.unrealized_pnl
            risk_manager.close_position(position, request.reason, final_pnl)
            
            return TradeResponse(
                success=True,
                message=f"Position closed: {message}",
                position_id=position.position_id,
                order_id=order.order_id
            )
        else:
            return TradeResponse(
                success=False,
                message=message
            )
            
    except Exception as e:
        logger.error(f"Exit error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/agent/decide")
async def agent_decision(
    request: AgentDecisionRequest,
    current_user: User = Depends(get_current_user)
):
    """Get AI agent's trading decision"""
    
    snapshot = market_data.snapshot
    positions = risk_manager.get_open_positions()
    
    # Get strategy signals
    strategy_signals = {}
    option_chain = await market_data.get_option_chain_snapshot()
    
    for key, strategy_class in ALL_STRATEGIES.items():
        try:
            strategy = strategy_class()
            position = await strategy.scan_for_entry(snapshot, option_chain)
            strategy_signals[key] = {
                "signal": "ENTRY" if position else "NO_SETUP",
                "confidence": 0.7 if position else 0.3
            }
        except:
            strategy_signals[key] = {"signal": "ERROR", "confidence": 0}
    
    # Get AI decision
    decision = await trading_agent.make_decision(
        market=snapshot,
        positions=positions,
        strategy_signals=strategy_signals,
        daily_pnl=risk_manager.daily_stats.total_pnl,
        risk_budget=risk_manager.config.max_daily_loss + risk_manager.daily_stats.total_pnl
    )
    
    return {
        "timestamp": datetime.now().isoformat(),
        "decision": decision.model_dump(),
        "market_summary": snapshot.to_dict(),
        "strategy_signals": strategy_signals
    }


@router.get("/agent/history")
async def agent_history(
    limit: int = 50,
    current_user: User = Depends(get_current_user)
):
    """Get AI agent decision history"""
    return {
        "decisions": trading_agent.get_decision_history(limit)
    }


@router.get("/daily-summary")
async def daily_summary(current_user: User = Depends(get_current_user)):
    """Get daily trading summary"""
    return risk_manager.get_daily_summary()


@router.get("/risk-metrics")
async def risk_metrics(current_user: User = Depends(get_current_user)):
    """Get current risk metrics"""
    return risk_manager.get_risk_metrics()
