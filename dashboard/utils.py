"""Dashboard utilities"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta


def calculate_sharpe_ratio(returns: pd.Series, risk_free_rate: float = 0.02) -> float:
    """Calculate Sharpe ratio"""
    if len(returns) < 2:
        return 0.0
    
    excess_returns = returns - (risk_free_rate / 252)
    return np.sqrt(252) * (excess_returns.mean() / excess_returns.std())


def calculate_max_drawdown(values: pd.Series) -> float:
    """Calculate maximum drawdown"""
    if len(values) < 2:
        return 0.0
    
    running_max = values.expanding().max()
    drawdown = (values - running_max) / running_max
    return drawdown.min()


def format_currency(value: float) -> str:
    """Format value as currency"""
    return f"${value:,.2f}"


def format_percentage(value: float) -> str:
    """Format value as percentage"""
    return f"{value:.2f}%"


def get_color_for_value(value: float, reverse: bool = False) -> str:
    """Get color based on value (green for positive, red for negative)"""
    if reverse:
        return "#dc3545" if value > 0 else "#28a745"
    return "#28a745" if value > 0 else "#dc3545"
