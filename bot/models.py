"""Data models for PoliBot"""
from datetime import datetime
from typing import Optional
from sqlalchemy import create_engine, Column, Integer, Float, String, DateTime, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./polibot.db")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Trade(Base):
    """Trade record model"""
    __tablename__ = "trades"
    
    id = Column(Integer, primary_key=True, index=True)
    market_id = Column(String, index=True)
    side = Column(String)  # "BUY" or "SELL"
    price = Column(Float)
    quantity = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)
    status = Column(String)  # "PENDING", "FILLED", "CANCELLED"
    pnl = Column(Float, default=0.0)
    order_id = Column(String, unique=True, nullable=True)


class Position(Base):
    """Market position model"""
    __tablename__ = "positions"
    
    id = Column(Integer, primary_key=True, index=True)
    market_id = Column(String, unique=True, index=True)
    quantity = Column(Float)
    entry_price = Column(Float)
    current_price = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)
    unrealized_pnl = Column(Float, default=0.0)


class PortfolioMetric(Base):
    """Portfolio performance metrics"""
    __tablename__ = "portfolio_metrics"
    
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    total_value = Column(Float)
    cash_balance = Column(Float)
    total_positions_value = Column(Float)
    realized_pnl = Column(Float)
    unrealized_pnl = Column(Float)
    roi = Column(Float)
    sharpe_ratio = Column(Float, nullable=True)
    win_rate = Column(Float, nullable=True)
    total_trades = Column(Integer)
    daily_pnl = Column(Float)


class MarketData(Base):
    """Historical market data"""
    __tablename__ = "market_data"
    
    id = Column(Integer, primary_key=True, index=True)
    market_id = Column(String, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    bid_price = Column(Float)
    ask_price = Column(Float)
    mid_price = Column(Float)
    volume = Column(Float, nullable=True)


def init_db():
    """Initialize database tables"""
    Base.metadata.create_all(bind=engine)
    print("Database initialized successfully")


def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
