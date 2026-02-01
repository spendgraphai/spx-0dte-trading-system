"""
TradeStation API Client
=======================
Complete integration with TradeStation's REST and WebSocket APIs
"""

import asyncio
import json
import time
import webbrowser
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading

import httpx
import websockets
from loguru import logger

from backend.config.settings import settings


@dataclass
class Token:
    """OAuth token container"""
    access_token: str
    refresh_token: str
    expires_at: datetime
    token_type: str = "Bearer"


@dataclass
class Quote:
    """Market quote data"""
    symbol: str
    last: float
    bid: float
    ask: float
    bid_size: int
    ask_size: int
    volume: int
    timestamp: datetime
    change: float = 0.0
    change_pct: float = 0.0


@dataclass 
class OptionQuote(Quote):
    """Option-specific quote data"""
    strike: float = 0.0
    expiration: str = ""
    option_type: str = ""  # CALL or PUT
    delta: float = 0.0
    gamma: float = 0.0
    theta: float = 0.0
    vega: float = 0.0
    rho: float = 0.0
    iv: float = 0.0
    open_interest: int = 0
    underlying_price: float = 0.0


class TradeStationAPI:
    """
    TradeStation API Client
    
    Handles authentication, market data, account info, and order execution
    """
    
    def __init__(self):
        self.config = settings.tradestation
        self.token: Optional[Token] = None
        self._client: Optional[httpx.AsyncClient] = None
        self._ws_connection = None
        self._quote_callbacks: Dict[str, List[Callable]] = {}
        
    async def get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client with auth headers"""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.config.api_base_url,
                timeout=30.0
            )
        
        if self.token:
            self._client.headers["Authorization"] = f"Bearer {self.token.access_token}"
        
        return self._client
    
    # ==================== AUTHENTICATION ====================
    
    def authenticate_sync(self) -> bool:
        """
        Synchronous OAuth2 authentication flow
        Opens browser for user authorization
        """
        auth_params = {
            "response_type": "code",
            "client_id": self.config.api_key,
            "redirect_uri": self.config.redirect_uri,
            "audience": "https://api.tradestation.com",
            "scope": "openid profile MarketData ReadAccount Trade"
        }
        
        auth_url = f"{self.config.auth_url}?" + "&".join(
            f"{k}={v}" for k, v in auth_params.items()
        )
        
        logger.info("Opening browser for TradeStation authentication...")
        
        auth_code = self._get_auth_code_sync(auth_url)
        
        if auth_code:
            return self._exchange_code_sync(auth_code)
        return False
    
    def _get_auth_code_sync(self, auth_url: str) -> Optional[str]:
        """Handle OAuth callback synchronously"""
        auth_code = None
        server_ready = threading.Event()
        
        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                nonlocal auth_code
                query = parse_qs(urlparse(self.path).query)
                auth_code = query.get("code", [None])[0]
                
                self.send_response(200)
                self.send_header("Content-type", "text/html")
                self.end_headers()
                response = b"""
                <html>
                <head><title>Authentication Successful</title></head>
                <body style="font-family: Arial; text-align: center; padding-top: 50px;">
                    <h1 style="color: green;">&#10004; Authentication Successful!</h1>
                    <p>You can close this window and return to the application.</p>
                </body>
                </html>
                """
                self.wfile.write(response)
            
            def log_message(self, format, *args):
                pass
        
        server = HTTPServer(("localhost", 3000), CallbackHandler)
        server.timeout = 120
        
        webbrowser.open(auth_url)
        server.handle_request()
        
        return auth_code
    
    def _exchange_code_sync(self, code: str) -> bool:
        """Exchange auth code for tokens synchronously"""
        try:
            import requests
            response = requests.post(
                self.config.token_url,
                data={
                    "grant_type": "authorization_code",
                    "client_id": self.config.api_key,
                    "client_secret": self.config.api_secret,
                    "code": code,
                    "redirect_uri": self.config.redirect_uri
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                self.token = Token(
                    access_token=data["access_token"],
                    refresh_token=data["refresh_token"],
                    expires_at=datetime.now() + timedelta(seconds=data["expires_in"])
                )
                logger.success("Successfully authenticated with TradeStation")
                return True
            else:
                logger.error(f"Token exchange failed: {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return False
    
    async def refresh_token(self) -> bool:
        """Refresh access token"""
        if not self.token:
            return False
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.config.token_url,
                    data={
                        "grant_type": "refresh_token",
                        "client_id": self.config.api_key,
                        "client_secret": self.config.api_secret,
                        "refresh_token": self.token.refresh_token
                    }
                )
                
                if response.status_code == 200:
                    data = response.json()
                    self.token = Token(
                        access_token=data["access_token"],
                        refresh_token=data.get("refresh_token", self.token.refresh_token),
                        expires_at=datetime.now() + timedelta(seconds=data["expires_in"])
                    )
                    logger.info("Token refreshed successfully")
                    return True
                else:
                    logger.error(f"Token refresh failed: {response.text}")
                    return False
                    
        except Exception as e:
            logger.error(f"Token refresh error: {e}")
            return False
    
    async def ensure_authenticated(self):
        """Ensure we have valid authentication"""
        if not self.token:
            raise Exception("Not authenticated. Call authenticate_sync() first.")
        
        # Refresh if expiring within 5 minutes
        if datetime.now() >= self.token.expires_at - timedelta(minutes=5):
            await self.refresh_token()
    
    # ==================== MARKET DATA ====================
    
    async def get_quote(self, symbol: str) -> Dict:
        """Get current quote for a symbol"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        response = await client.get(f"/marketdata/quotes/{symbol}")
        response.raise_for_status()
        
        data = response.json()
        quotes = data.get("Quotes", [])
        return quotes[0] if quotes else {}
    
    async def get_quotes(self, symbols: List[str]) -> List[Dict]:
        """Get quotes for multiple symbols"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        symbols_str = ",".join(symbols)
        response = await client.get(f"/marketdata/quotes/{symbols_str}")
        response.raise_for_status()
        
        return response.json().get("Quotes", [])
    
    async def get_bars(self, symbol: str, interval: str = "5", 
                      unit: str = "Minute", bars_back: int = 100) -> List[Dict]:
        """
        Get historical bars
        
        Args:
            symbol: Symbol to get bars for
            interval: Bar interval (1, 5, 15, 30, 60, etc.)
            unit: Minute, Hour, Daily, Weekly, Monthly
            bars_back: Number of bars to retrieve
        """
        await self.ensure_authenticated()
        client = await self.get_client()
        
        response = await client.get(
            f"/marketdata/barcharts/{symbol}",
            params={
                "interval": interval,
                "unit": unit,
                "barsback": bars_back
            }
        )
        response.raise_for_status()
        
        return response.json().get("Bars", [])
    
    async def get_option_chain(self, underlying: str, 
                               expiration: str = None,
                               strike_range: int = 30,
                               option_type: str = None) -> Dict:
        """
        Get option chain for underlying
        
        Args:
            underlying: Underlying symbol ($SPX.X)
            expiration: Specific expiration date (YYYY-MM-DD)
            strike_range: Number of strikes above/below ATM
            option_type: "Call" or "Put" to filter
        """
        await self.ensure_authenticated()
        client = await self.get_client()
        
        params = {
            "strikeProximity": strike_range,
            "enableGreeks": "true"
        }
        
        if expiration:
            params["expiration"] = expiration
        if option_type:
            params["optionType"] = option_type
        
        response = await client.get(
            f"/marketdata/options/chains/{underlying}",
            params=params
        )
        response.raise_for_status()
        
        return response.json()
    
    async def get_option_expirations(self, underlying: str) -> List[Dict]:
        """Get available option expirations"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        response = await client.get(f"/marketdata/options/expirations/{underlying}")
        response.raise_for_status()
        
        return response.json().get("Expirations", [])
    
    async def get_option_strikes(self, underlying: str, expiration: str) -> List[float]:
        """Get available strikes for an expiration"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        response = await client.get(
            f"/marketdata/options/strikes/{underlying}",
            params={"expiration": expiration}
        )
        response.raise_for_status()
        
        return response.json().get("Strikes", [])
    
    # ==================== ACCOUNT DATA ====================
    
    async def get_accounts(self) -> List[Dict]:
        """Get all linked accounts"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        response = await client.get("/brokerage/accounts")
        response.raise_for_status()
        
        return response.json().get("Accounts", [])
    
    async def get_balances(self, account_id: str = None) -> Dict:
        """Get account balances"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        account_id = account_id or self.config.account_id
        response = await client.get(f"/brokerage/accounts/{account_id}/balances")
        response.raise_for_status()
        
        balances = response.json().get("Balances", [])
        return balances[0] if balances else {}
    
    async def get_positions(self, account_id: str = None) -> List[Dict]:
        """Get current positions"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        account_id = account_id or self.config.account_id
        response = await client.get(f"/brokerage/accounts/{account_id}/positions")
        response.raise_for_status()
        
        return response.json().get("Positions", [])
    
    async def get_orders(self, account_id: str = None) -> List[Dict]:
        """Get orders"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        account_id = account_id or self.config.account_id
        response = await client.get(f"/brokerage/accounts/{account_id}/orders")
        response.raise_for_status()
        
        return response.json().get("Orders", [])
    
    # ==================== ORDER EXECUTION ====================
    
    async def place_order(self, order: Dict, account_id: str = None) -> Dict:
        """Place a single order"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        account_id = account_id or self.config.account_id
        order["AccountID"] = account_id
        
        response = await client.post(
            f"/brokerage/accounts/{account_id}/orders",
            json=order
        )
        response.raise_for_status()
        
        return response.json()
    
    async def place_spread_order(self, legs: List[Dict], 
                                 limit_price: float = None,
                                 order_type: str = "Limit",
                                 time_in_force: str = "Day",
                                 account_id: str = None) -> Dict:
        """
        Place multi-leg option spread order
        
        Args:
            legs: List of leg definitions
                [{"Symbol": "SPXW 260201C5000", "Quantity": 1, "TradeAction": "SELLTOOPEN"}, ...]
            limit_price: Limit price (positive for credit, negative for debit)
            order_type: "Limit" or "Market"
            time_in_force: "Day", "GTC", etc.
        """
        await self.ensure_authenticated()
        client = await self.get_client()
        
        account_id = account_id or self.config.account_id
        
        order = {
            "AccountID": account_id,
            "OrderType": order_type,
            "TimeInForce": {"Duration": time_in_force},
            "Legs": legs
        }
        
        if limit_price is not None and order_type == "Limit":
            order["LimitPrice"] = str(abs(limit_price))
        
        response = await client.post(
            f"/brokerage/accounts/{account_id}/orders",
            json=order
        )
        response.raise_for_status()
        
        return response.json()
    
    async def cancel_order(self, order_id: str, account_id: str = None) -> Dict:
        """Cancel an order"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        account_id = account_id or self.config.account_id
        response = await client.delete(
            f"/brokerage/accounts/{account_id}/orders/{order_id}"
        )
        response.raise_for_status()
        
        return response.json()
    
    async def replace_order(self, order_id: str, new_price: float,
                           account_id: str = None) -> Dict:
        """Replace/modify an existing order"""
        await self.ensure_authenticated()
        client = await self.get_client()
        
        account_id = account_id or self.config.account_id
        response = await client.put(
            f"/brokerage/accounts/{account_id}/orders/{order_id}",
            json={"LimitPrice": str(new_price)}
        )
        response.raise_for_status()
        
        return response.json()
    
    # ==================== WEBSOCKET STREAMING ====================
    
    async def stream_quotes(self, symbols: List[str], 
                           callback: Callable[[Dict], None]):
        """
        Stream real-time quotes via WebSocket
        
        Args:
            symbols: List of symbols to stream
            callback: Function to call with each quote update
        """
        await self.ensure_authenticated()
        
        uri = f"{self.config.stream_url}/quotes/{','.join(symbols)}"
        headers = {"Authorization": f"Bearer {self.token.access_token}"}
        
        async with websockets.connect(uri, extra_headers=headers) as ws:
            self._ws_connection = ws
            
            async for message in ws:
                try:
                    data = json.loads(message)
                    await callback(data)
                except Exception as e:
                    logger.error(f"Error processing stream message: {e}")
    
    # ==================== HELPER METHODS ====================
    
    def build_option_symbol(self, underlying: str, expiration: str,
                           strike: float, option_type: str) -> str:
        """
        Build TradeStation option symbol
        
        Format: SPXW 260201C5000
        """
        exp_date = datetime.strptime(expiration, "%Y-%m-%d")
        exp_str = exp_date.strftime("%y%m%d")
        opt_char = "C" if option_type.upper() in ["CALL", "C"] else "P"
        strike_str = str(int(strike))
        
        return f"{underlying} {exp_str}{opt_char}{strike_str}"
    
    def parse_option_symbol(self, symbol: str) -> Dict:
        """Parse option symbol into components"""
        parts = symbol.split()
        if len(parts) != 2:
            return {}
        
        underlying = parts[0]
        details = parts[1]
        
        # Extract expiration (first 6 chars)
        exp_str = details[:6]
        expiration = datetime.strptime(exp_str, "%y%m%d").strftime("%Y-%m-%d")
        
        # Extract option type
        option_type = "CALL" if details[6] == "C" else "PUT"
        
        # Extract strike
        strike = float(details[7:])
        
        return {
            "underlying": underlying,
            "expiration": expiration,
            "option_type": option_type,
            "strike": strike
        }
    
    async def get_spx_price(self) -> float:
        """Get current SPX price"""
        quote = await self.get_quote("$SPX.X")
        return float(quote.get("Last", quote.get("Bid", 0)))
    
    async def get_vix(self) -> float:
        """Get current VIX level"""
        quote = await self.get_quote("$VIX.X")
        return float(quote.get("Last", 20))
    
    async def close(self):
        """Close connections"""
        if self._client:
            await self._client.aclose()
        if self._ws_connection:
            await self._ws_connection.close()


# Singleton instance
api_client = TradeStationAPI()
