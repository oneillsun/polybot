"""Market making strategy for PoliBot"""
import os
import logging
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv
from datetime import datetime
from bot.api_client import PoliMarketSyncClient
from bot.portfolio import Portfolio
from bot.models import SessionLocal, Trade, Position, PortfolioMetric, MarketData

load_dotenv()

logger = logging.getLogger(__name__)


class MarketMaker:
    """Market making strategy implementation"""
    
    def __init__(self, portfolio: Portfolio, api_client: PoliMarketSyncClient):
        self.portfolio = portfolio
        self.api = api_client
        self.spread_percentage = float(os.getenv("BOT_SPREAD_PERCENTAGE", "0.5"))
        self.min_order_size = float(os.getenv("BOT_MIN_ORDER_SIZE", "1"))
        self.max_order_size = float(os.getenv("BOT_MAX_ORDER_SIZE", "100"))
        self.db = SessionLocal()
    
    def calculate_quotes(self, market_data: Dict[str, Any]) -> tuple[Optional[float], Optional[float]]:
        """Calculate bid/ask quotes based on market data"""
        try:
            if "mid_price" in market_data:
                mid_price = market_data["mid_price"]
            elif "bid" in market_data and "ask" in market_data:
                mid_price = (market_data["bid"] + market_data["ask"]) / 2
            else:
                logger.warning(f"Unable to calculate mid price from: {market_data}")
                return None, None
            
            spread = mid_price * (self.spread_percentage / 100)
            bid = mid_price - spread / 2
            ask = mid_price + spread / 2
            
            return bid, ask
        except Exception as e:
            logger.error(f"Error calculating quotes: {e}")
            return None, None
    
    def should_take_position(self, market_id: str, mid_price: float) -> bool:
        """Determine if we should take a position in this market"""
        # Check if we already have a position
        if market_id in self.portfolio.positions:
            current_pos = self.portfolio.positions[market_id]["quantity"]
            if abs(current_pos) >= self.max_order_size * 0.8:
                return False
        
        # Check cash availability
        cash_needed = self.min_order_size * mid_price
        if self.portfolio.cash_balance < cash_needed * 2:  # Keep 2x buffer
            return False
        
        return True
    
    def execute_market_making(self, market_id: str, bid: float, ask: float) -> bool:
        """Execute market making orders"""
        try:
            logger.info(f"Submitting quotes for {market_id}: bid={bid}, ask={ask}")
            
            # Place bid order (buy)
            bid_order = self.api.place_order(market_id, "BUY", bid, self.min_order_size)
            
            # Place ask order (sell)
            ask_order = self.api.place_order(market_id, "SELL", ask, self.min_order_size)
            
            if bid_order:
                self._record_order(market_id, "BUY", bid, self.min_order_size, bid_order)
            
            if ask_order:
                self._record_order(market_id, "SELL", ask, self.min_order_size, ask_order)
            
            return bid_order is not None or ask_order is not None
        except Exception as e:
            logger.error(f"Error executing market making: {e}")
            return False
    
    def process_market(self, market_id: str) -> bool:
        """Process a single market"""
        try:
            # Get current market data
            ticker = self.api.get_market_ticker(market_id)
            if not ticker:
                return False
            
            # Record market data
            mid_price = ticker.get("mid_price", (ticker.get("bid", 0) + ticker.get("ask", 0)) / 2)
            self._record_market_data(market_id, ticker.get("bid"), ticker.get("ask"), mid_price)
            
            # Update portfolio prices
            self.portfolio.update_market_price(market_id, mid_price)
            
            # Check if we should trade
            if not self.should_take_position(market_id, mid_price):
                logger.debug(f"Skipping {market_id}: position or cash limits")
                return False
            
            # Calculate quotes
            bid, ask = self.calculate_quotes(ticker)
            if bid is None or ask is None:
                return False
            
            # Execute market making
            return self.execute_market_making(market_id, bid, ask)
        except Exception as e:
            logger.error(f"Error processing market {market_id}: {e}")
            return False
    
    def process_all_markets(self) -> int:
        """Process all available markets"""
        try:
            markets = self.api.get_markets()
            if not markets:
                logger.warning("No markets available")
                return 0
            
            processed = 0
            for market in markets:
                market_id = market.get("id")
                if market_id and self.process_market(market_id):
                    processed += 1
            
            logger.info(f"Processed {processed}/{len(markets)} markets")
            return processed
        except Exception as e:
            logger.error(f"Error processing all markets: {e}")
            return 0
    
    def rebalance_portfolio(self):
        """Rebalance portfolio positions"""
        try:
            logger.info("Starting portfolio rebalance")
            # Close positions that have been open too long or are losing money
            for market_id in list(self.portfolio.positions.keys()):
                pos = self.portfolio.positions[market_id]
                current_price = pos["current_price"]
                
                # Simple rebalancing: close losing positions
                unrealized_pnl = pos["quantity"] * (current_price - pos["entry_price"])
                if unrealized_pnl < 0:
                    logger.info(f"Rebalancing: closing losing position {market_id} (pnl={unrealized_pnl})")
                    # In a real implementation, cancel/close orders
        except Exception as e:
            logger.error(f"Error rebalancing portfolio: {e}")
    
    def record_metrics(self):
        """Record portfolio metrics to database"""
        try:
            stats = self.portfolio.get_stats()
            metric = PortfolioMetric(
                timestamp=datetime.utcnow(),
                total_value=stats["total_value"],
                cash_balance=stats["cash_balance"],
                total_positions_value=stats["total_value"] - stats["cash_balance"],
                realized_pnl=stats["realized_pnl"],
                unrealized_pnl=stats["unrealized_pnl"],
                roi=stats["roi"],
                win_rate=stats["win_rate"],
                total_trades=stats["total_trades"],
                daily_pnl=stats["total_pnl"]
            )
            self.db.add(metric)
            self.db.commit()
            logger.debug(f"Metrics recorded: {metric.__dict__}")
        except Exception as e:
            logger.error(f"Error recording metrics: {e}")
            self.db.rollback()
    
    def _record_order(self, market_id: str, side: str, price: float, quantity: float, order_data: Dict):
        """Record an order to database"""
        try:
            trade = Trade(
                market_id=market_id,
                side=side,
                price=price,
                quantity=quantity,
                status="PENDING",
                order_id=order_data.get("id") if isinstance(order_data, dict) else None
            )
            self.db.add(trade)
            self.db.commit()
        except Exception as e:
            logger.error(f"Error recording order: {e}")
            self.db.rollback()
    
    def _record_market_data(self, market_id: str, bid: float, ask: float, mid_price: float):
        """Record market data to database"""
        try:
            market_data = MarketData(
                market_id=market_id,
                bid_price=bid,
                ask_price=ask,
                mid_price=mid_price
            )
            self.db.add(market_data)
            self.db.commit()
        except Exception as e:
            logger.error(f"Error recording market data: {e}")
            self.db.rollback()
    
    def close(self):
        """Clean up resources"""
        if self.db:
            self.db.close()
