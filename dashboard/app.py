"""Streamlit Dashboard for PoliBot"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
from bot.models import SessionLocal, PortfolioMetric, Trade, Position as DBPosition
import os

st.set_page_config(page_title="PoliBot Dashboard", layout="wide", initial_sidebar_state="expanded")

# Custom CSS
st.markdown("""
<style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 10px;
        margin: 10px 0;
    }
    .positive {
        color: #28a745;
    }
    .negative {
        color: #dc3545;
    }
</style>
""", unsafe_allow_html=True)


def get_db():
    """Get database session"""
    return SessionLocal()


def load_metrics_data(hours: int = 24) -> pd.DataFrame:
    """Load portfolio metrics from database"""
    db = get_db()
    try:
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        metrics = db.query(PortfolioMetric).filter(
            PortfolioMetric.timestamp >= cutoff_time
        ).order_by(PortfolioMetric.timestamp).all()
        
        if not metrics:
            return pd.DataFrame()
        
        df = pd.DataFrame([{
            "timestamp": m.timestamp,
            "total_value": m.total_value,
            "cash_balance": m.cash_balance,
            "positions_value": m.total_positions_value,
            "realized_pnl": m.realized_pnl,
            "unrealized_pnl": m.unrealized_pnl,
            "roi": m.roi,
            "daily_pnl": m.daily_pnl,
            "total_trades": m.total_trades,
            "win_rate": m.win_rate,
        } for m in metrics])
        
        return df
    finally:
        db.close()


def load_recent_trades(limit: int = 50) -> pd.DataFrame:
    """Load recent trades from database"""
    db = get_db()
    try:
        trades = db.query(Trade).order_by(Trade.timestamp.desc()).limit(limit).all()
        
        if not trades:
            return pd.DataFrame()
        
        df = pd.DataFrame([{
            "timestamp": t.timestamp,
            "market_id": t.market_id,
            "side": t.side,
            "price": t.price,
            "quantity": t.quantity,
            "status": t.status,
            "pnl": t.pnl,
        } for t in trades])
        
        return df.sort_values("timestamp", ascending=False)
    finally:
        db.close()


def load_current_positions() -> pd.DataFrame:
    """Load current positions from database"""
    db = get_db()
    try:
        positions = db.query(DBPosition).filter(DBPosition.quantity != 0).all()
        
        if not positions:
            return pd.DataFrame()
        
        df = pd.DataFrame([{
            "market_id": p.market_id,
            "quantity": p.quantity,
            "entry_price": p.entry_price,
            "current_price": p.current_price,
            "unrealized_pnl": p.unrealized_pnl,
        } for p in positions])
        
        return df
    finally:
        db.close()


# Sidebar
st.sidebar.title("📊 PoliBot Dashboard")
st.sidebar.markdown("---")

navigation = st.sidebar.radio(
    "Select Page",
    ["📈 Overview", "💹 Performance", "📋 Trades", "💼 Positions"]
)

time_range = st.sidebar.slider(
    "Time Range (hours)",
    min_value=1,
    max_value=720,
    value=24,
    step=1
)

if st.sidebar.button("🔄 Refresh Data"):
    st.rerun()

# Main content
st.title("🤖 PoliBot - Market Making Dashboard")

# Load data
metrics_df = load_metrics_data(hours=time_range)
recent_trades_df = load_recent_trades()
positions_df = load_current_positions()

if navigation == "📈 Overview":
    st.header("Portfolio Overview")
    
    if not metrics_df.empty:
        # Latest metrics
        latest = metrics_df.iloc[-1]
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                "Total Value",
                f"${latest['total_value']:,.2f}",
                delta=f"${latest['total_value'] - metrics_df.iloc[0]['total_value']:,.2f}" if len(metrics_df) > 1 else None
            )
        
        with col2:
            st.metric(
                "ROI",
                f"{latest['roi']:.2f}%",
                delta=f"{latest['roi'] - metrics_df.iloc[0]['roi']:.2f}%" if len(metrics_df) > 1 else None
            )
        
        with col3:
            st.metric(
                "Win Rate",
                f"{latest['win_rate']:.2f}%",
                delta=f"{latest['win_rate'] - metrics_df.iloc[0]['win_rate']:.2f}%" if len(metrics_df) > 1 else None
            )
        
        with col4:
            st.metric(
                "Total Trades",
                f"{int(latest['total_trades'])}",
                delta=int(latest['total_trades'] - metrics_df.iloc[0]['total_trades']) if len(metrics_df) > 1 else None
            )
        
        st.markdown("---")
        
        # Portfolio Value Over Time
        st.subheader("Portfolio Value Over Time")
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=metrics_df['timestamp'],
            y=metrics_df['total_value'],
            name='Total Value',
            mode='lines',
            fill='tozeroy'
        ))
        st.plotly_chart(fig, use_container_width=True)
        
        # Cash vs Positions
        st.subheader("Asset Allocation")
        col1, col2 = st.columns(2)
        
        with col1:
            fig_pie = go.Figure(data=[go.Pie(
                labels=['Cash', 'Positions'],
                values=[latest['cash_balance'], latest['positions_value']]
            )])
            st.plotly_chart(fig_pie, use_container_width=True)
        
        with col2:
            allocation_data = {
                'Category': ['Cash', 'Positions'],
                'Value': [latest['cash_balance'], latest['positions_value']]
            }
            st.dataframe(
                pd.DataFrame(allocation_data),
                use_container_width=True,
                hide_index=True
            )

elif navigation == "💹 Performance":
    st.header("Performance Metrics")
    
    if not metrics_df.empty:
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("ROI Over Time")
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=metrics_df['timestamp'],
                y=metrics_df['roi'],
                name='ROI %',
                mode='lines',
                line=dict(color='blue')
            ))
            fig.update_layout(yaxis_title="ROI %", xaxis_title="Time")
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Daily P&L")
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=metrics_df['timestamp'],
                y=metrics_df['daily_pnl'],
                name='Daily P&L',
                mode='lines',
                fill='tozeroy',
                line=dict(color='green')
            ))
            fig.update_layout(yaxis_title="P&L $", xaxis_title="Time")
            st.plotly_chart(fig, use_container_width=True)
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("P&L Distribution")
            if not recent_trades_df.empty:
                pnl_data = recent_trades_df[recent_trades_df['pnl'].notna()]
                if not pnl_data.empty:
                    fig = px.histogram(pnl_data, x='pnl', nbins=20, title='P&L Distribution')
                    st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Key Metrics")
            latest = metrics_df.iloc[-1]
            metrics_data = {
                'Metric': ['Total Realized P&L', 'Total Unrealized P&L', 'Win Rate', 'Total Trades'],
                'Value': [
                    f"${latest['realized_pnl']:,.2f}",
                    f"${latest['unrealized_pnl']:,.2f}",
                    f"{latest['win_rate']:.2f}%",
                    f"{int(latest['total_trades'])}"
                ]
            }
            st.dataframe(
                pd.DataFrame(metrics_data),
                use_container_width=True,
                hide_index=True
            )

elif navigation == "📋 Trades":
    st.header("Recent Trades")
    
    if not recent_trades_df.empty:
        # Summary stats
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Trades", len(recent_trades_df))
        
        with col2:
            buy_trades = len(recent_trades_df[recent_trades_df['side'] == 'BUY'])
            st.metric("Buy Orders", buy_trades)
        
        with col3:
            sell_trades = len(recent_trades_df[recent_trades_df['side'] == 'SELL'])
            st.metric("Sell Orders", sell_trades)
        
        with col4:
            profitable = len(recent_trades_df[recent_trades_df['pnl'] > 0])
            st.metric("Profitable Trades", profitable)
        
        st.markdown("---")
        
        # Trade table
        display_df = recent_trades_df.copy()
        display_df['timestamp'] = display_df['timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S')
        display_df['price'] = display_df['price'].round(4)
        display_df['quantity'] = display_df['quantity'].round(2)
        display_df['pnl'] = display_df['pnl'].round(2)
        
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No trades recorded yet")

elif navigation == "💼 Positions":
    st.header("Current Positions")
    
    if not positions_df.empty:
        st.metric("Active Positions", len(positions_df))
        
        st.markdown("---")
        
        # Positions table
        display_df = positions_df.copy()
        display_df['quantity'] = display_df['quantity'].round(2)
        display_df['entry_price'] = display_df['entry_price'].round(4)
        display_df['current_price'] = display_df['current_price'].round(4)
        display_df['unrealized_pnl'] = display_df['unrealized_pnl'].round(2)
        
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )
        
        # Position breakdown
        if not display_df.empty:
            st.subheader("Position P&L")
            fig = px.bar(
                display_df,
                x='market_id',
                y='unrealized_pnl',
                color='unrealized_pnl',
                color_continuous_scale=['red', 'green']
            )
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No active positions")

# Footer
st.markdown("---")
col1, col2, col3 = st.columns(3)
with col1:
    st.text(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
with col2:
    st.text("PoliBot v0.1.0")
with col3:
    st.text("Data Source: SQLite Database")
