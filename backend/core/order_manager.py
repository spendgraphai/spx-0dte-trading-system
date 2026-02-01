"""
Order Manager
=============
Handles order creation, execution, and lifecycle management
"""

import asyncio
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger

from backend.core.tradestation_api import api_client
from backend.config.settings import settings
from backend.database import Order, OrderStatus, get_db_context


class OrderType(Enum):
    MARKET = "Market"
    LIMIT = "Limit"
    STOP = "Stop"
    STOP_LIMIT = "StopLimit"


class TimeInForce(Enum):
    DAY = "Day"
    GTC = "GTC"
    IOC = "IOC"
    FOK = "FOK"


@dataclass
class OrderLeg:
    """Single leg of an option order"""
    symbol: str
    quantity: int
    action: str  # BUYTOOPEN, SELLTOOPEN, BUYTOCLOSE, SELLTOCLOSE
    
    def to_dict(self) -> Dict:
        return {
            "Symbol": self.symbol,
            "Quantity": str(self.quantity),
            "TradeAction": self.action
        }


@dataclass
class SpreadOrder:
    """Multi-leg spread order"""
    order_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    legs: List[OrderLeg] = field(default_factory=list)
    order_type: OrderType = OrderType.LIMIT
    limit_price: Optional[float] = None
    time_in_force: TimeInForce = TimeInForce.DAY
    
    # Status tracking
    broker_order_id: Optional[str] = None
    status: OrderStatus = OrderStatus.PENDING
    filled_price: Optional[float] = None
    filled_time: Optional[datetime] = None
    error_message: Optional[str] = None
    
    def to_api_payload(self, account_id: str) -> Dict:
        """Convert to TradeStation API payload"""
        payload = {
            "AccountID": account_id,
            "OrderType": self.order_type.value,
            "TimeInForce": {"Duration": self.time_in_force.value},
            "Legs": [leg.to_dict() for leg in self.legs]
        }
        
        if self.limit_price is not None and self.order_type == OrderType.LIMIT:
            payload["LimitPrice"] = str(abs(self.limit_price))
        
        return payload


class OrderManager:
    """
    Order Management System
    
    Responsibilities:
    - Create and validate orders
    - Submit orders to broker
    - Track order status
    - Handle fills and cancellations
    - Manage order lifecycle
    """
    
    def __init__(self):
        self.api = api_client
        self.pending_orders: Dict[str, SpreadOrder] = {}
        self.filled_orders: Dict[str, SpreadOrder] = {}
        self._order_callbacks: List = []
        
    async def create_spread_order(
        self,
        legs: List[Dict],
        limit_price: float = None,
        order_type: OrderType = OrderType.LIMIT,
        time_in_force: TimeInForce = TimeInForce.DAY
    ) -> SpreadOrder:
        """
        Create a new spread order
        
        Args:
            legs: List of leg definitions
                [{"symbol": "SPXW 260201C5000", "quantity": 1, "action": "SELLTOOPEN"}, ...]
            limit_price: Limit price (positive for credit orders)
            order_type: Order type
            time_in_force: Time in force
        """
        order_legs = [
            OrderLeg(
                symbol=leg["symbol"],
                quantity=leg["quantity"],
                action=leg["action"].upper()
            )
            for leg in legs
        ]
        
        order = SpreadOrder(
            legs=order_legs,
            order_type=order_type,
            limit_price=limit_price,
            time_in_force=time_in_force
        )
        
        self.pending_orders[order.order_id] = order
        logger.debug(f"Created order {order.order_id}: {len(legs)} legs, price={limit_price}")
        
        return order
    
    async def submit_order(self, order: SpreadOrder, 
                          account_id: str = None) -> Tuple[bool, str]:
        """
        Submit order to broker
        
        Returns:
            (success, message)
        """
        account_id = account_id or settings.tradestation.account_id
        
        try:
            # Validate order
            is_valid, validation_msg = self._validate_order(order)
            if not is_valid:
                order.status = OrderStatus.REJECTED
                order.error_message = validation_msg
                return False, validation_msg
            
            # Check if in simulation mode
            if settings.trading.simulation_mode:
                return await self._simulate_order(order)
            
            # Submit to broker
            payload = order.to_api_payload(account_id)
            response = await self.api.place_spread_order(
                legs=[leg.to_dict() for leg in order.legs],
                limit_price=order.limit_price,
                order_type=order.order_type.value,
                time_in_force=order.time_in_force.value,
                account_id=account_id
            )
            
            # Process response
            if "OrderID" in response or "Orders" in response:
                orders = response.get("Orders", [response])
                if orders:
                    order.broker_order_id = orders[0].get("OrderID")
                    order.status = OrderStatus.SUBMITTED
                    logger.info(f"Order submitted: {order.broker_order_id}")
                    
                    # Save to database
                    await self._save_order_to_db(order)
                    
                    return True, f"Order submitted: {order.broker_order_id}"
            
            order.status = OrderStatus.REJECTED
            order.error_message = str(response)
            return False, f"Order rejected: {response}"
            
        except Exception as e:
            order.status = OrderStatus.REJECTED
            order.error_message = str(e)
            logger.error(f"Order submission failed: {e}")
            return False, str(e)
    
    async def _simulate_order(self, order: SpreadOrder) -> Tuple[bool, str]:
        """Simulate order fill for paper trading"""
        # Simulate a small delay
        await asyncio.sleep(0.5)
        
        order.broker_order_id = f"SIM-{order.order_id[:8]}"
        order.status = OrderStatus.FILLED
        order.filled_price = order.limit_price
        order.filled_time = datetime.now()
        
        self.filled_orders[order.order_id] = order
        if order.order_id in self.pending_orders:
            del self.pending_orders[order.order_id]
        
        logger.info(f"[SIMULATION] Order filled: {order.broker_order_id} @ {order.filled_price}")
        
        # Save to database
        await self._save_order_to_db(order)
        
        return True, f"[SIMULATION] Order filled at {order.filled_price}"
    
    def _validate_order(self, order: SpreadOrder) -> Tuple[bool, str]:
        """Validate order before submission"""
        # Check for legs
        if not order.legs:
            return False, "Order has no legs"
        
        # Check quantities are balanced for defined-risk spreads
        buy_qty = sum(leg.quantity for leg in order.legs if "BUY" in leg.action)
        sell_qty = sum(leg.quantity for leg in order.legs if "SELL" in leg.action)
        
        # For most spreads, quantities should match
        # (Exception: ratio spreads)
        
        # Check limit price for limit orders
        if order.order_type == OrderType.LIMIT and order.limit_price is None:
            return False, "Limit order requires limit price"
        
        return True, "Valid"
    
    async def cancel_order(self, order_id: str, 
                          account_id: str = None) -> Tuple[bool, str]:
        """Cancel a pending order"""
        order = self.pending_orders.get(order_id)
        if not order:
            return False, "Order not found"
        
        if not order.broker_order_id:
            # Not yet submitted
            order.status = OrderStatus.CANCELLED
            return True, "Order cancelled (not yet submitted)"
        
        try:
            if settings.trading.simulation_mode:
                order.status = OrderStatus.CANCELLED
                return True, "[SIMULATION] Order cancelled"
            
            account_id = account_id or settings.tradestation.account_id
            await self.api.cancel_order(order.broker_order_id, account_id)
            order.status = OrderStatus.CANCELLED
            
            return True, f"Order {order.broker_order_id} cancelled"
            
        except Exception as e:
            logger.error(f"Failed to cancel order: {e}")
            return False, str(e)
    
    async def modify_order_price(self, order_id: str, new_price: float,
                                account_id: str = None) -> Tuple[bool, str]:
        """Modify limit price of pending order"""
        order = self.pending_orders.get(order_id)
        if not order:
            return False, "Order not found"
        
        if not order.broker_order_id:
            # Not yet submitted, just update local
            order.limit_price = new_price
            return True, "Order price updated"
        
        try:
            if settings.trading.simulation_mode:
                order.limit_price = new_price
                return True, f"[SIMULATION] Order price updated to {new_price}"
            
            account_id = account_id or settings.tradestation.account_id
            await self.api.replace_order(order.broker_order_id, new_price, account_id)
            order.limit_price = new_price
            
            return True, f"Order price updated to {new_price}"
            
        except Exception as e:
            logger.error(f"Failed to modify order: {e}")
            return False, str(e)
    
    async def check_order_status(self, order_id: str,
                                account_id: str = None) -> Optional[SpreadOrder]:
        """Check and update order status from broker"""
        order = self.pending_orders.get(order_id)
        if not order or not order.broker_order_id:
            return order
        
        if settings.trading.simulation_mode:
            return order
        
        try:
            account_id = account_id or settings.tradestation.account_id
            orders = await self.api.get_orders(account_id)
            
            for broker_order in orders:
                if broker_order.get("OrderID") == order.broker_order_id:
                    status = broker_order.get("Status", "").upper()
                    
                    if status in ["FLL", "FILLED"]:
                        order.status = OrderStatus.FILLED
                        order.filled_price = float(broker_order.get("FilledPrice", order.limit_price))
                        order.filled_time = datetime.now()
                        
                        self.filled_orders[order_id] = order
                        del self.pending_orders[order_id]
                        
                    elif status in ["CAN", "CANCELLED"]:
                        order.status = OrderStatus.CANCELLED
                        
                    elif status in ["REJ", "REJECTED"]:
                        order.status = OrderStatus.REJECTED
                        order.error_message = broker_order.get("RejectReason", "")
                    
                    break
            
            return order
            
        except Exception as e:
            logger.error(f"Failed to check order status: {e}")
            return order
    
    async def sync_orders(self, account_id: str = None):
        """Sync all pending orders with broker"""
        for order_id in list(self.pending_orders.keys()):
            await self.check_order_status(order_id, account_id)
    
    async def _save_order_to_db(self, order: SpreadOrder):
        """Save order to database"""
        try:
            async with get_db_context() as session:
                db_order = Order(
                    order_id=order.order_id,
                    broker_order_id=order.broker_order_id,
                    symbol=order.legs[0].symbol if order.legs else "",
                    order_type=order.order_type.value,
                    action="SPREAD",
                    quantity=order.legs[0].quantity if order.legs else 0,
                    limit_price=order.limit_price,
                    status=order.status,
                    filled_price=order.filled_price,
                    filled_at=order.filled_time,
                    legs=[leg.to_dict() for leg in order.legs],
                    error_message=order.error_message
                )
                session.add(db_order)
                
        except Exception as e:
            logger.error(f"Failed to save order to database: {e}")
    
    def get_pending_orders(self) -> List[SpreadOrder]:
        """Get all pending orders"""
        return list(self.pending_orders.values())
    
    def get_filled_orders(self) -> List[SpreadOrder]:
        """Get all filled orders"""
        return list(self.filled_orders.values())


# Singleton instance
order_manager = OrderManager()
