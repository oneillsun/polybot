"""Unit tests for PoliBot"""
import pytest
from bot.portfolio import Portfolio
from bot.market_maker import MarketMaker
from bot.models import Trade, Position


class TestPortfolio:
    """Tests for Portfolio class"""
    
    def test_portfolio_initialization(self):
        """Test portfolio initialization"""
        portfolio = Portfolio(initial_capital=10000)
        assert portfolio.initial_capital == 10000
        assert portfolio.cash_balance == 10000
        assert len(portfolio.positions) == 0
    
    def test_add_position(self):
        """Test adding a position"""
        portfolio = Portfolio(initial_capital=10000)
        result = portfolio.add_position("MARKET_1", 10, 100.0, 1000.0)
        assert result is True
        assert "MARKET_1" in portfolio.positions
        assert portfolio.positions["MARKET_1"]["quantity"] == 10
        assert portfolio.cash_balance == 9000
    
    def test_insufficient_cash(self):
        """Test adding position with insufficient cash"""
        portfolio = Portfolio(initial_capital=100)
        result = portfolio.add_position("MARKET_1", 10, 100.0, 1100.0)
        assert result is False
    
    def test_close_position(self):
        """Test closing a position"""
        portfolio = Portfolio(initial_capital=10000)
        portfolio.add_position("MARKET_1", 10, 100.0, 1000.0)
        pnl = portfolio.close_position("MARKET_1", 110.0)
        assert pnl == 100.0  # (110 - 100) * 10
        assert portfolio.realized_pnl == 100.0
        assert "MARKET_1" not in portfolio.positions
    
    def test_roi_calculation(self):
        """Test ROI calculation"""
        portfolio = Portfolio(initial_capital=10000)
        portfolio.add_position("MARKET_1", 10, 100.0, 1000.0)
        portfolio.close_position("MARKET_1", 110.0)
        roi = portfolio.get_roi()
        assert roi == 1.0  # 100 / 10000 * 100
    
    def test_win_rate(self):
        """Test win rate calculation"""
        portfolio = Portfolio(initial_capital=10000)
        portfolio.add_position("MARKET_1", 10, 100.0, 1000.0)
        portfolio.close_position("MARKET_1", 110.0)  # Profitable
        
        portfolio.add_position("MARKET_2", 5, 50.0, 250.0)
        portfolio.close_position("MARKET_2", 40.0)  # Losing
        
        win_rate = portfolio.get_win_rate()
        assert win_rate == 50.0  # 1/2 * 100


class TestMarketMaker:
    """Tests for MarketMaker class"""
    
    def test_calculate_quotes(self):
        """Test quote calculation"""
        portfolio = Portfolio(initial_capital=10000)
        market_maker = MarketMaker(portfolio, None)
        
        market_data = {"mid_price": 100.0}
        bid, ask = market_maker.calculate_quotes(market_data)
        
        # With 0.5% spread
        expected_spread = 100.0 * 0.005 / 2
        assert abs(bid - (100.0 - expected_spread)) < 0.01
        assert abs(ask - (100.0 + expected_spread)) < 0.01


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
