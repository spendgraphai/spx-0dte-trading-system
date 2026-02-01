"""
Positions Routes
================
API endpoints for position management
"""

from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from loguru import logger

from backend.database.connection import get_session as get_db
from backend.database.models import Position, Order, PositionStatus, OrderStatus
from backend.core import order_manager

router = APIRouter()


class PositionResponse(BaseModel):
    """Position response model"""
    id: int
    symbol: str
    underlying: str
    strategy_name: str
    legs: dict
    entry_credit: float
    current_value: float
    unrealized_pnl: float
    realized_pnl: float
    max_profit: float
    max_loss: float
    status: str
    stop_loss_price: Optional[float]
    take_profit_price: Optional[float]
    opened_at: datetime
    closed_at: Optional[datetime]
    greeks: Optional[dict]

    class Config:
        from_attributes = True


class ExitPositionRequest(BaseModel):
    """Request to exit a position"""
    reason: str = "manual_exit"


@router.get("/", response_model=List[PositionResponse])
async def get_positions(
    status: Optional[str] = Query(None, description="Filter by status"),
    strategy: Optional[str] = Query(None, description="Filter by strategy"),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db)
):
    """Get all positions with optional filters"""
    query = select(Position).order_by(Position.opened_at.desc())
    
    conditions = []
    if status:
        try:
            status_enum = PositionStatus(status)
            conditions.append(Position.status == status_enum)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}")
    
    if strategy:
        conditions.append(Position.strategy_name == strategy)
    
    if conditions:
        query = query.where(and_(*conditions))
    
    query = query.limit(limit)
    result = await db.execute(query)
    positions = result.scalars().all()
    
    return positions


@router.get("/active")
async def get_active_positions(db: AsyncSession = Depends(get_db)):
    """Get all active/open positions"""
    query = select(Position).where(
        Position.status == PositionStatus.OPEN
    ).order_by(Position.opened_at.desc())
    
    result = await db.execute(query)
    positions = result.scalars().all()
    
    # Calculate total portfolio metrics
    total_unrealized = sum(p.unrealized_pnl for p in positions)
    total_delta = sum(p.greeks.get('delta', 0) for p in positions if p.greeks)
    total_theta = sum(p.greeks.get('theta', 0) for p in positions if p.greeks)
    total_vega = sum(p.greeks.get('vega', 0) for p in positions if p.greeks)
    
    return {
        "positions": positions,
        "count": len(positions),
        "total_unrealized_pnl": total_unrealized,
        "portfolio_greeks": {
            "delta": total_delta,
            "theta": total_theta,
            "vega": total_vega
        }
    }


@router.get("/{position_id}")
async def get_position(position_id: int, db: AsyncSession = Depends(get_db)):
    """Get a specific position by ID"""
    result = await db.execute(
        select(Position).where(Position.id == position_id)
    )
    position = result.scalar_one_or_none()
    
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    
    # Get associated orders
    orders_result = await db.execute(
        select(Order).where(Order.position_id == position_id).order_by(Order.created_at)
    )
    orders = orders_result.scalars().all()
    
    return {
        "position": position,
        "orders": orders
    }


@router.post("/{position_id}/exit")
async def exit_position(
    position_id: int,
    request: ExitPositionRequest,
    db: AsyncSession = Depends(get_db)
):
    """Exit a specific position"""
    result = await db.execute(
        select(Position).where(Position.id == position_id)
    )
    position = result.scalar_one_or_none()
    
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    
    if position.status != PositionStatus.OPEN:
        raise HTTPException(status_code=400, detail="Position is not open")
    
    try:
        # Create closing orders through order manager
        closing_result = await order_manager.close_position(
            position=position,
            reason=request.reason
        )
        
        return {
            "success": True,
            "message": f"Position {position_id} exit initiated",
            "details": closing_result
        }
    except Exception as e:
        logger.error(f"Error exiting position {position_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{position_id}/adjust")
async def adjust_position(
    position_id: int,
    adjustment: dict,
    db: AsyncSession = Depends(get_db)
):
    """Adjust an existing position (roll, add/remove legs)"""
    result = await db.execute(
        select(Position).where(Position.id == position_id)
    )
    position = result.scalar_one_or_none()
    
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    
    if position.status != PositionStatus.OPEN:
        raise HTTPException(status_code=400, detail="Position is not open")
    
    adjustment_type = adjustment.get("type")
    
    if adjustment_type == "roll":
        # Roll position to new expiration
        new_expiration = adjustment.get("new_expiration")
        if not new_expiration:
            raise HTTPException(status_code=400, detail="new_expiration required")
        
        # Implementation would close current and open new position
        return {"message": "Roll adjustment not fully implemented"}
    
    elif adjustment_type == "add_leg":
        # Add protective leg
        return {"message": "Add leg adjustment not fully implemented"}
    
    elif adjustment_type == "remove_leg":
        # Close one leg
        return {"message": "Remove leg adjustment not fully implemented"}
    
    else:
        raise HTTPException(status_code=400, detail=f"Unknown adjustment type: {adjustment_type}")


@router.put("/{position_id}/stops")
async def update_stops(
    position_id: int,
    stop_loss: Optional[float] = None,
    take_profit: Optional[float] = None,
    db: AsyncSession = Depends(get_db)
):
    """Update stop loss and take profit levels"""
    result = await db.execute(
        select(Position).where(Position.id == position_id)
    )
    position = result.scalar_one_or_none()
    
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    
    if stop_loss is not None:
        position.stop_loss_price = stop_loss
    
    if take_profit is not None:
        position.take_profit_price = take_profit
    
    await db.commit()
    
    return {
        "success": True,
        "position_id": position_id,
        "stop_loss": position.stop_loss_price,
        "take_profit": position.take_profit_price
    }


@router.get("/history/closed")
async def get_closed_positions(
    start_date: Optional[str] = Query(None, description="Start date YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="End date YYYY-MM-DD"),
    strategy: Optional[str] = Query(None),
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db)
):
    """Get closed position history"""
    query = select(Position).where(
        Position.status == PositionStatus.CLOSED
    ).order_by(Position.closed_at.desc())
    
    conditions = []
    if start_date:
        start = datetime.fromisoformat(start_date)
        conditions.append(Position.closed_at >= start)
    
    if end_date:
        end = datetime.fromisoformat(end_date)
        conditions.append(Position.closed_at <= end)
    
    if strategy:
        conditions.append(Position.strategy_name == strategy)
    
    if conditions:
        query = query.where(and_(*conditions))
    
    query = query.limit(limit)
    result = await db.execute(query)
    positions = result.scalars().all()
    
    # Calculate summary statistics
    total_pnl = sum(p.realized_pnl for p in positions)
    winners = [p for p in positions if p.realized_pnl > 0]
    losers = [p for p in positions if p.realized_pnl < 0]
    
    return {
        "positions": positions,
        "statistics": {
            "total_trades": len(positions),
            "total_pnl": total_pnl,
            "winners": len(winners),
            "losers": len(losers),
            "win_rate": len(winners) / len(positions) if positions else 0,
            "avg_winner": sum(p.realized_pnl for p in winners) / len(winners) if winners else 0,
            "avg_loser": sum(p.realized_pnl for p in losers) / len(losers) if losers else 0,
            "profit_factor": abs(sum(p.realized_pnl for p in winners) / sum(p.realized_pnl for p in losers)) if losers and sum(p.realized_pnl for p in losers) != 0 else float('inf')
        }
    }


@router.get("/stats/by-strategy")
async def get_stats_by_strategy(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db)
):
    """Get performance statistics grouped by strategy"""
    start_date = datetime.now().replace(hour=0, minute=0, second=0) - timedelta(days=days)
    
    query = select(Position).where(
        and_(
            Position.status == PositionStatus.CLOSED,
            Position.closed_at >= start_date
        )
    )
    
    result = await db.execute(query)
    positions = result.scalars().all()
    
    # Group by strategy
    from collections import defaultdict
    strategy_stats = defaultdict(lambda: {
        "trades": 0,
        "winners": 0,
        "total_pnl": 0,
        "total_credit": 0
    })
    
    for p in positions:
        stats = strategy_stats[p.strategy_name]
        stats["trades"] += 1
        stats["total_pnl"] += p.realized_pnl
        stats["total_credit"] += p.entry_credit
        if p.realized_pnl > 0:
            stats["winners"] += 1
    
    # Calculate derived metrics
    for name, stats in strategy_stats.items():
        stats["win_rate"] = stats["winners"] / stats["trades"] if stats["trades"] > 0 else 0
        stats["avg_pnl"] = stats["total_pnl"] / stats["trades"] if stats["trades"] > 0 else 0
        stats["roi"] = (stats["total_pnl"] / stats["total_credit"] * 100) if stats["total_credit"] > 0 else 0
    
    return dict(strategy_stats)


# Import timedelta for stats endpoint
from datetime import timedelta
