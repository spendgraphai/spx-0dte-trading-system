"""
FastAPI Main Application
========================
REST API and WebSocket server for the trading system
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List, Dict, Optional

from fastapi import FastAPI, HTTPException, Depends, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger
import uvicorn

from backend.config.settings import settings
from backend.database import init_db, get_session
from backend.core import market_data, api_client
from backend.agent import trading_agent, risk_manager
from backend.api.routes import auth, trading, market, positions, backtest, settings as settings_routes


# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total: {len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        """Broadcast message to all connected clients"""
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Error broadcasting to WebSocket: {e}")


ws_manager = ConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - startup and shutdown"""
    # Startup
    logger.info("=" * 50)
    logger.info("SPX 0DTE Trading System Starting...")
    logger.info("=" * 50)
    
    # Initialize database
    await init_db()
    logger.info("Database initialized")
    
    # Initialize market data service
    await market_data.initialize()
    logger.info("Market data service initialized")
    
    # Register WebSocket broadcast callback
    async def broadcast_market_update(snapshot):
        await ws_manager.broadcast({
            "type": "market_update",
            "data": snapshot.to_dict()
        })
    
    market_data.register_callback(broadcast_market_update)
    
    # Start background market data streaming
    asyncio.create_task(market_data.start_streaming(interval_seconds=5))
    
    if settings.trading.simulation_mode:
        logger.warning("⚠️  SIMULATION MODE ENABLED - No real trades will be executed")
    elif settings.trading.paper_trading:
        logger.warning("⚠️  PAPER TRADING MODE ENABLED")
    else:
        logger.warning("🔴 LIVE TRADING MODE - Real money at risk!")
    
    logger.info("System ready for trading")
    
    yield
    
    # Shutdown
    logger.info("Shutting down trading system...")
    market_data.stop_streaming()
    await api_client.close()
    logger.info("Shutdown complete")


# Create FastAPI app
app = FastAPI(
    title="SPX 0DTE Trading System",
    description="Autonomous options trading system with AI-powered decision making",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.security.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(trading.router, prefix="/api/trading", tags=["Trading"])
app.include_router(market.router, prefix="/api/market", tags=["Market Data"])
app.include_router(positions.router, prefix="/api/positions", tags=["Positions"])
app.include_router(backtest.router, prefix="/api/backtest", tags=["Backtesting"])
app.include_router(settings_routes.router, prefix="/api/settings", tags=["Settings"])


# ==================== WebSocket Endpoints ====================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Main WebSocket endpoint for real-time updates"""
    await ws_manager.connect(websocket)
    
    try:
        # Send initial state
        await websocket.send_json({
            "type": "init",
            "data": {
                "market": market_data.snapshot.to_dict(),
                "positions": [p.to_dict() for p in risk_manager.get_open_positions()],
                "daily_summary": risk_manager.get_daily_summary(),
                "system_status": "running"
            }
        })
        
        # Keep connection alive and handle incoming messages
        while True:
            data = await websocket.receive_json()
            
            # Handle different message types
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
            
            elif data.get("type") == "subscribe":
                channel = data.get("channel")
                logger.debug(f"WebSocket subscribed to: {channel}")
            
            elif data.get("type") == "get_analysis":
                analysis = await trading_agent.analyze_market(market_data.snapshot)
                await websocket.send_json({
                    "type": "analysis",
                    "data": analysis.model_dump()
                })
            
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        ws_manager.disconnect(websocket)


# ==================== Health Check ====================

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0",
        "mode": "simulation" if settings.trading.simulation_mode else (
            "paper" if settings.trading.paper_trading else "live"
        )
    }


@app.get("/api/status")
async def system_status():
    """Get full system status"""
    return {
        "status": "running",
        "timestamp": datetime.now().isoformat(),
        "market": {
            "spx_price": market_data.snapshot.spx_price,
            "vix": market_data.snapshot.vix,
            "trend": market_data.snapshot.trend
        },
        "trading": {
            "mode": "simulation" if settings.trading.simulation_mode else (
                "paper" if settings.trading.paper_trading else "live"
            ),
            "open_positions": len(risk_manager.get_open_positions()),
            "daily_pnl": risk_manager.daily_stats.total_pnl,
            "trades_today": risk_manager.daily_stats.trades_taken
        },
        "ai_enabled": settings.ai.enabled
    }


# ==================== Error Handlers ====================

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail}
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"}
    )


def start_server():
    """Start the FastAPI server"""
    uvicorn.run(
        "backend.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )


if __name__ == "__main__":
    start_server()
