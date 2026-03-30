"""Portfolio management for PoliBot"""
import os
from dotenv import load_dotenv
from typing import Dict, Optional
import logging
from datetime import datetime

load_dotenv()

logger = logging.getLogger(__name__)


class Portfolio:
    """Portfolio manager for tracking positions and performance"""
    
    def __init__(self, initial_capital: Optional[float] = None):
        self.initial_capital = initial_capital or float(os.getenv("BOT_INITIAL_CAPITAL", "10000"))
        self.cash_balance = self.initial_capital
        self.positions: Dict[str, Dict] = {}  # market_id -> {quantity, entry_price, current_price}
        self.realized_pnl = 0.0
        self.trades_completed = 0
        self.trades_profitable = 0
        self.max_position_size = float(os.getenv("BOT_MAX_ORDER_SIZE", "100"))
    
    def add_position(self, market_id: str, quantity: float, entry_price: float, cash_spent: float) -> bool:
        """Add or update a position"""
        if cash_spent > self.cash_balance:
            logger.warning(f"Insufficient cash. Required: {cash_spent}, Available: {self.cash_balance}")
            return False
        
        if abs(quantity) > self.max_position_size:
            logger.warning(f"Position size {abs(quantity)} exceeds max {self.max_position_size}")
            return False
        
        if market_id not in self.positions:
            self.positions[market_id] = {
                "quantity": 0,
                "entry_price": 0,
                "entry_time": datetime.utcnow(),
                "current_price": entry_price,
            }
        
        pos = self.positions[market_id]
        current_qty = pos["quantity"]
        
        # Update entry price (weighted average)
        if current_qty != 0 and quantity != 0:
            total_qty = current_qty + quantity
            pos["entry_price"] = (
                (pos["entry_price"] * abs(current_qty) + entry_price * abs(quantity)) / abs(total_qty)
            )
        else:
            pos["entry_price"] = entry_price
        
        pos["quantity"] += quantity
        self.cash_balance -= cash_spent
        
        logger.info(f"Position updated: {market_id} qty={pos['quantity']} entry_price={pos['entry_price']}")
        return True
    
    def close_position(self, market_id: str, exit_price: float) -> Optional[float]:
        """Close a position and record P&L"""
        if market_id not in self.positions:
            logger.warning(f"No position found for {market_id}")
            return None
        
        pos = self.positions[market_id]
        quantity = pos["quantity"]
        entry_price = pos["entry_price"]
        
        if quantity == 0:
            logger.warning(f"Position for {market_id} is already closed")
            return None
        
        # Calculate P&L
        pnl = quantity * (exit_price - entry_price)
        self.realized_pnl += pnl
        self.cash_balance += quantity * exit_price
        
        # Track metrics
        self.trades_completed += 1
        if pnl > 0:
            self.trades_profitable += 1
        
        logger.info(f"Position closed: {market_id} qty={quantity} entry={entry_price} exit={exit_price} pnl={pnl}")
        
        # Remove position
        del self.positions[market_id]
        return pnl
    
    def update_market_price(self, market_id: str, current_price: float):
        """Update current price for a market"""
        if market_id in self.positions:
            self.positions[market_id]["current_price"] = current_price
    
    def get_total_value(self) -> float:
        """Get total portfolio value including unrealized P&L"""
        positions_value = sum(
            pos["quantity"] * pos["current_price"]
            for pos in self.positions.values()
        )
        return self.cash_balance + positions_value
    
    def get_unrealized_pnl(self) -> float:
        """Get total unrealized P&L"""
        unrealized = 0.0
        for pos in self.positions.values():
            qty = pos["quantity"]
            entry = pos["entry_price"]
            current = pos["current_price"]
            unrealized += qty * (current - entry)
        return unrealized
    
    def get_roi(self) -> float:
        """Get return on investment percentage"""
        if self.initial_capital == 0:
            return 0.0
        total_pnl = self.realized_pnl + self.get_unrealized_pnl()
        return (total_pnl / self.initial_capital) * 100
    
    def get_win_rate(self) -> float:
        """Get winning trades percentage"""
        if self.trades_completed == 0:
            return 0.0
        return (self.trades_profitable / self.trades_completed) * 100
    
    def get_stats(self) -> Dict:
        """Get comprehensive portfolio statistics"""
        return {
            "total_value": self.get_total_value(),
            "cash_balance": self.cash_balance,
            "initial_capital": self.initial_capital,
            "realized_pnl": self.realized_pnl,
            "unrealized_pnl": self.get_unrealized_pnl(),
            "total_pnl": self.realized_pnl + self.get_unrealized_pnl(),
            "roi": self.get_roi(),
            "win_rate": self.get_win_rate(),
            "total_trades": self.trades_completed,
            "winning_trades": self.trades_profitable,
            "active_positions": len(self.positions),
            "positions": self.positions
        }
    
    def rebalance(self, target_allocation: Optional[Dict[str, float]] = None):
        """Rebalance portfolio to target allocation"""
        if not target_allocation:
            # Default: close all positions
            for market_id in list(self.positions.keys()):
                if self.positions[market_id]["quantity"] != 0:
                    logger.info(f"Rebalancing: closing position {market_id}")
        else:
            # TODO: Implement target allocation rebalancing
            logger.info(f"Rebalancing to target allocation: {target_allocation}")
