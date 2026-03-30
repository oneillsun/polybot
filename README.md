# PoliBot - PoliMarket Market Making Bot

A sophisticated market-making bot for PoliMarket with real-time trading capabilities and comprehensive efficiency reporting dashboard.

## Features

- **Automated Market Making**: Maintains bid-ask spreads on prediction markets
- **Risk Management**: Built-in position limits and portfolio rebalancing
- **Real-time Monitoring**: Streamlit dashboard for live trading metrics
- **Efficiency Reports**: Track ROI, Sharpe ratio, win rate, and other key metrics
- **Database Logging**: Persistent storage of all trades and performance metrics
- **Configurable Strategy**: Adjustable spreads, order sizes, and rebalancing intervals

## Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your PoliMarket API credentials
```

### 3. Initialize Database
```bash
python -m bot.database
```

## Usage

### Start the Bot
```bash
python -m bot.main
```

### View Dashboard
```bash
streamlit run dashboard/app.py
```

## Configuration

Edit `.env` file to customize:
- API credentials
- Initial capital and order sizes
- Spread percentage
- Rebalancing interval
- Database location

## Project Structure

```
polybot/
├── bot/
│   ├── __init__.py
│   ├── main.py                 # Main bot entry point
│   ├── api_client.py           # PoliMarket API wrapper
│   ├── market_maker.py         # Market making strategy
│   ├── portfolio.py            # Portfolio management
│   ├── database.py             # Database setup
│   └── models.py               # Data models
├── dashboard/
│   ├── app.py                  # Streamlit dashboard
│   ├── pages/
│   │   ├── trades.py          # Trade history
│   │   ├── performance.py      # Performance metrics
│   │   └── positions.py        # Current positions
│   └── utils.py               # Dashboard utilities
├── data/
│   └── polibot.db             # SQLite database
├── tests/
│   └── test_market_maker.py
├── requirements.txt
├── .env.example
└── README.md
```

## Efficiency Metrics

The dashboard tracks:
- **ROI**: Return on investment
- **Sharpe Ratio**: Risk-adjusted returns
- **Win Rate**: Percentage of profitable trades
- **Total Trades**: Volume of trading activity
- **Average Trade Size**: Mean order size
- **Daily P&L**: Profit/loss per day

## Safety Features

- Position limits to prevent excessive exposure
- Automatic rebalancing to maintain target allocation
- Order validation before execution
- Error handling and logging
- Rate limiting for API calls

## Development

### Run Tests
```bash
pytest tests/
```

### Add New Strategies
Extend `bot/market_maker.py` with your own strategy logic.

## License

MIT License
