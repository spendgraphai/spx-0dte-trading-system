"""
Database Models
===============
SQLAlchemy models for the trading system
"""

from datetime import datetime
from typing import Optional, List
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, JSON, Enum, Text
from sqlalchemy.orm import relationship, declarative_base
from sqlalchemy.ext.asyncio import AsyncAttrs
import enum

Base = declarative_base()


class PositionStatus(enum.Enum):
    PENDING = "pending"
    OPEN = "open"
    CLOSED = "closed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class OrderStatus(enum.Enum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    FILLED = "filled"
    PARTIAL = "partial"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class TradeDirection(enum.Enum):
    LONG = "long"
    SHORT = "short"


# ============================================
# USER & ACCOUNT MODELS
# ============================================

class User(AsyncAttrs, Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255))
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Settings
    settings = Column(JSON, default={})
    notification_preferences = Column(JSON, default={})
    
    # Relationships
    accounts = relationship("TradingAccount", back_populates="user")


class TradingAccount(AsyncAttrs, Base):
    __tablename__ = "trading_accounts"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    account_id = Column(String(50), unique=True, nullable=False)  # TradeStation account ID
    account_name = Column(String(100))
    account_type = Column(String(50))  # margin, cash, etc.
    is_paper = Column(Boolean, default=True)
    is_active = Column(Boolean, default=True)
    
    # OAuth tokens (encrypted in production)
    access_token = Column(Text)
    refresh_token = Column(Text)
    token_expires_at = Column(DateTime)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="accounts")
    positions = relationship("Position", back_populates="account")
    orders = relationship("Order", back_populates="account")
    daily_stats = relationship("DailyStats", back_populates="account")


# ============================================
# TRADING MODELS
# ============================================

class Position(AsyncAttrs, Base):
    __tablename__ = "positions"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("trading_accounts.id"), nullable=False)
    
    # Position identification
    position_id = Column(String(50), unique=True, index=True)  # Internal ID
    strategy_name = Column(String(100), nullable=False)
    
    # Position details
    underlying = Column(String(20), default="SPX")
    status = Column(Enum(PositionStatus), default=PositionStatus.PENDING)
    
    # Entry details
    entry_time = Column(DateTime)
    entry_price = Column(Float)  # Net credit/debit
    entry_credit = Column(Float)  # Positive for credit strategies
    
    # Exit details
    exit_time = Column(DateTime)
    exit_price = Column(Float)
    exit_reason = Column(String(50))
    
    # P&L
    realized_pnl = Column(Float, default=0.0)
    unrealized_pnl = Column(Float, default=0.0)
    max_profit = Column(Float)
    max_loss = Column(Float)
    
    # Risk metrics
    current_delta = Column(Float, default=0.0)
    current_gamma = Column(Float, default=0.0)
    current_theta = Column(Float, default=0.0)
    current_vega = Column(Float, default=0.0)
    
    # Legs stored as JSON for flexibility
    legs = Column(JSON)  # List of option legs
    
    # Metadata
    notes = Column(Text)
    tags = Column(JSON, default=[])
    ai_analysis = Column(Text)  # AI agent's analysis
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    account = relationship("TradingAccount", back_populates="positions")
    orders = relationship("Order", back_populates="position")


class Order(AsyncAttrs, Base):
    __tablename__ = "orders"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("trading_accounts.id"), nullable=False)
    position_id = Column(Integer, ForeignKey("positions.id"))
    
    # Order identification
    order_id = Column(String(50), unique=True, index=True)  # Internal ID
    broker_order_id = Column(String(50))  # TradeStation order ID
    
    # Order details
    symbol = Column(String(50), nullable=False)
    order_type = Column(String(20))  # limit, market, stop
    action = Column(String(20))  # buy, sell, buy_to_open, sell_to_close, etc.
    quantity = Column(Integer, nullable=False)
    limit_price = Column(Float)
    stop_price = Column(Float)
    
    # Status
    status = Column(Enum(OrderStatus), default=OrderStatus.PENDING)
    filled_quantity = Column(Integer, default=0)
    filled_price = Column(Float)
    
    # Timestamps
    submitted_at = Column(DateTime)
    filled_at = Column(DateTime)
    cancelled_at = Column(DateTime)
    
    # Legs for multi-leg orders
    legs = Column(JSON)
    
    # Response from broker
    broker_response = Column(JSON)
    error_message = Column(Text)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    account = relationship("TradingAccount", back_populates="orders")
    position = relationship("Position", back_populates="orders")


# ============================================
# ANALYTICS MODELS
# ============================================

class DailyStats(AsyncAttrs, Base):
    __tablename__ = "daily_stats"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("trading_accounts.id"), nullable=False)
    date = Column(DateTime, nullable=False, index=True)
    
    # Performance
    starting_balance = Column(Float)
    ending_balance = Column(Float)
    total_pnl = Column(Float, default=0.0)
    realized_pnl = Column(Float, default=0.0)
    unrealized_pnl = Column(Float, default=0.0)
    
    # Trade statistics
    trades_taken = Column(Integer, default=0)
    winning_trades = Column(Integer, default=0)
    losing_trades = Column(Integer, default=0)
    scratch_trades = Column(Integer, default=0)
    
    # Risk metrics
    max_drawdown = Column(Float, default=0.0)
    peak_pnl = Column(Float, default=0.0)
    sharpe_ratio = Column(Float)
    
    # Strategy breakdown
    strategy_pnl = Column(JSON)  # {strategy_name: pnl}
    
    # Market context
    spx_open = Column(Float)
    spx_close = Column(Float)
    spx_high = Column(Float)
    spx_low = Column(Float)
    vix_open = Column(Float)
    vix_close = Column(Float)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    account = relationship("TradingAccount", back_populates="daily_stats")


class BacktestResult(AsyncAttrs, Base):
    __tablename__ = "backtest_results"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Backtest identification
    name = Column(String(100), nullable=False)
    strategy_name = Column(String(100), nullable=False)
    
    # Date range
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    
    # Parameters used
    parameters = Column(JSON)
    
    # Results
    total_return = Column(Float)
    total_trades = Column(Integer)
    winning_trades = Column(Integer)
    losing_trades = Column(Integer)
    win_rate = Column(Float)
    profit_factor = Column(Float)
    max_drawdown = Column(Float)
    sharpe_ratio = Column(Float)
    sortino_ratio = Column(Float)
    
    # Detailed results
    equity_curve = Column(JSON)  # List of equity values
    trade_log = Column(JSON)  # List of all trades
    monthly_returns = Column(JSON)
    
    created_at = Column(DateTime, default=datetime.utcnow)


class MarketData(AsyncAttrs, Base):
    """Store historical market data for backtesting"""
    __tablename__ = "market_data"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    timeframe = Column(String(10), default="1min")  # 1min, 5min, 1hour, 1day
    
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    volume = Column(Float)
    
    # For options
    is_option = Column(Boolean, default=False)
    strike = Column(Float)
    expiration = Column(DateTime)
    option_type = Column(String(4))  # CALL, PUT
    bid = Column(Float)
    ask = Column(Float)
    delta = Column(Float)
    gamma = Column(Float)
    theta = Column(Float)
    vega = Column(Float)
    iv = Column(Float)
    
    class Meta:
        unique_together = [["symbol", "timestamp", "timeframe"]]


class AIDecision(AsyncAttrs, Base):
    """Log AI agent decisions for analysis"""
    __tablename__ = "ai_decisions"
    
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Context
    market_context = Column(JSON)  # SPX price, VIX, etc.
    technical_levels = Column(JSON)
    
    # Decision
    decision_type = Column(String(50))  # entry, exit, hold, adjust
    strategy_recommended = Column(String(100))
    confidence_score = Column(Float)
    reasoning = Column(Text)
    
    # Outcome (filled in later)
    was_executed = Column(Boolean, default=False)
    position_id = Column(Integer, ForeignKey("positions.id"))
    outcome_pnl = Column(Float)
    was_correct = Column(Boolean)
    
    created_at = Column(DateTime, default=datetime.utcnow)


class Alert(AsyncAttrs, Base):
    """Store alerts and notifications"""
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    
    alert_type = Column(String(50))  # trade, risk, system, market
    severity = Column(String(20))  # info, warning, critical
    title = Column(String(200))
    message = Column(Text)
    
    # Delivery status
    is_read = Column(Boolean, default=False)
    sent_discord = Column(Boolean, default=False)
    sent_slack = Column(Boolean, default=False)
    sent_sms = Column(Boolean, default=False)
    sent_email = Column(Boolean, default=False)
    
    # Related entities
    position_id = Column(Integer, ForeignKey("positions.id"))
    order_id = Column(Integer, ForeignKey("orders.id"))
    
    created_at = Column(DateTime, default=datetime.utcnow)
