#!/usr/bin/env python
"""
Run Script for SPX 0DTE Trading System
======================================
Start the FastAPI backend server
"""

import uvicorn
from loguru import logger

if __name__ == "__main__":
    logger.info("Starting SPX 0DTE Trading System...")
    logger.info("Backend API: http://localhost:8000")
    logger.info("API Docs: http://localhost:8000/docs")
    logger.info("WebSocket: ws://localhost:8000/ws")
    
    uvicorn.run(
        "backend.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
