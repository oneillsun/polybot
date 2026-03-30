"""PoliMarket API Client"""
import aiohttp
import asyncio
import os
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv
import logging

load_dotenv()

logger = logging.getLogger(__name__)


class PoliMarketClient:
    """Client for interacting with PoliMarket API"""
    
    def __init__(self):
        self.api_key = os.getenv("POLIMARKET_API_KEY")
        self.api_secret = os.getenv("POLIMARKET_API_SECRET")
        self.base_url = os.getenv("POLIMARKET_API_BASE_URL", "https://api.polimarket.com")
        self.session: Optional[aiohttp.ClientSession] = None
        
        if not self.api_key or not self.api_secret:
            logger.warning("API credentials not configured. Some features will be limited.")
    
    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
    
    def _get_headers(self) -> Dict[str, str]:
        """Get request headers with authentication"""
        return {
            "Content-Type": "application/json",
            "X-API-Key": self.api_key,
            "X-API-Secret": self.api_secret,
        }
    
    async def get_markets(self) -> List[Dict[str, Any]]:
        """Get list of available markets"""
        try:
            url = f"{self.base_url}/v1/markets"
            async with self.session.get(url, headers=self._get_headers()) as resp:
                if resp.status == 200:
                    return await resp.json()
                logger.error(f"Error fetching markets: {resp.status}")
                return []
        except Exception as e:
            logger.error(f"Exception in get_markets: {e}")
            return []
    
    async def get_market_ticker(self, market_id: str) -> Optional[Dict[str, Any]]:
        """Get current market data for a specific market"""
        try:
            url = f"{self.base_url}/v1/markets/{market_id}/ticker"
            async with self.session.get(url, headers=self._get_headers()) as resp:
                if resp.status == 200:
                    return await resp.json()
                logger.error(f"Error fetching ticker for {market_id}: {resp.status}")
                return None
        except Exception as e:
            logger.error(f"Exception in get_market_ticker: {e}")
            return None
    
    async def get_order_book(self, market_id: str, depth: int = 20) -> Optional[Dict[str, Any]]:
        """Get order book for a market"""
        try:
            url = f"{self.base_url}/v1/markets/{market_id}/orderbook"
            params = {"depth": depth}
            async with self.session.get(url, headers=self._get_headers(), params=params) as resp:
                if resp.status == 200:
                    return await resp.json()
                logger.error(f"Error fetching orderbook for {market_id}: {resp.status}")
                return None
        except Exception as e:
            logger.error(f"Exception in get_order_book: {e}")
            return None
    
    async def place_order(self, market_id: str, side: str, price: float, quantity: float) -> Optional[Dict[str, Any]]:
        """Place an order on the market"""
        try:
            url = f"{self.base_url}/v1/orders"
            payload = {
                "market_id": market_id,
                "side": side.upper(),  # "BUY" or "SELL"
                "price": price,
                "quantity": quantity
            }
            async with self.session.post(url, headers=self._get_headers(), json=payload) as resp:
                if resp.status in [200, 201]:
                    result = await resp.json()
                    logger.info(f"Order placed: {market_id} {side} {quantity} @ {price}")
                    return result
                logger.error(f"Error placing order: {resp.status}")
                return None
        except Exception as e:
            logger.error(f"Exception in place_order: {e}")
            return None
    
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an existing order"""
        try:
            url = f"{self.base_url}/v1/orders/{order_id}/cancel"
            async with self.session.post(url, headers=self._get_headers()) as resp:
                if resp.status in [200, 204]:
                    logger.info(f"Order cancelled: {order_id}")
                    return True
                logger.error(f"Error cancelling order: {resp.status}")
                return False
        except Exception as e:
            logger.error(f"Exception in cancel_order: {e}")
            return False
    
    async def get_orders(self, market_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get list of open orders"""
        try:
            url = f"{self.base_url}/v1/orders"
            params = {}
            if market_id:
                params["market_id"] = market_id
            async with self.session.get(url, headers=self._get_headers(), params=params) as resp:
                if resp.status == 200:
                    return await resp.json()
                logger.error(f"Error fetching orders: {resp.status}")
                return []
        except Exception as e:
            logger.error(f"Exception in get_orders: {e}")
            return []
    
    async def get_portfolio(self) -> Optional[Dict[str, Any]]:
        """Get current portfolio information"""
        try:
            url = f"{self.base_url}/v1/portfolio"
            async with self.session.get(url, headers=self._get_headers()) as resp:
                if resp.status == 200:
                    return await resp.json()
                logger.error(f"Error fetching portfolio: {resp.status}")
                return None
        except Exception as e:
            logger.error(f"Exception in get_portfolio: {e}")
            return None


# Synchronous wrapper for easier use
class PoliMarketSyncClient:
    """Synchronous wrapper for PoliMarket API client"""
    
    def __init__(self):
        self.client = PoliMarketClient()
    
    def _run_async(self, coro):
        """Run async function in sync context"""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Create new event loop in thread
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    return pool.submit(asyncio.run, coro).result()
            return loop.run_until_complete(coro)
        except RuntimeError:
            return asyncio.run(coro)
    
    async def _async_init(self):
        """Initialize async session"""
        self.client.session = aiohttp.ClientSession()
    
    async def _async_close(self):
        """Close async session"""
        if self.client.session:
            await self.client.session.close()
    
    def __enter__(self):
        """Context manager entry"""
        self._run_async(self._async_init())
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self._run_async(self._async_close())
    
    def get_markets(self) -> List[Dict[str, Any]]:
        """Get list of available markets"""
        return self._run_async(self.client.get_markets())
    
    def get_market_ticker(self, market_id: str) -> Optional[Dict[str, Any]]:
        """Get current market data"""
        return self._run_async(self.client.get_market_ticker(market_id))
    
    def get_order_book(self, market_id: str, depth: int = 20) -> Optional[Dict[str, Any]]:
        """Get order book"""
        return self._run_async(self.client.get_order_book(market_id, depth))
    
    def place_order(self, market_id: str, side: str, price: float, quantity: float) -> Optional[Dict[str, Any]]:
        """Place an order"""
        return self._run_async(self.client.place_order(market_id, side, price, quantity))
    
    def cancel_order(self, order_id: str) -> bool:
        """Cancel an order"""
        return self._run_async(self.client.cancel_order(order_id))
    
    def get_orders(self, market_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get open orders"""
        return self._run_async(self.client.get_orders(market_id))
    
    def get_portfolio(self) -> Optional[Dict[str, Any]]:
        """Get portfolio information"""
        return self._run_async(self.client.get_portfolio())
