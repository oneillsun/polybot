"""Main entry point for PoliBot"""
import os
import logging
import time
import asyncio
from datetime import datetime
from dotenv import load_dotenv

from bot.api_client import PoliMarketSyncClient
from bot.market_maker import MarketMaker
from bot.portfolio import Portfolio
from bot.models import init_db

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(os.getenv("LOG_FILE", "logs/bot.log")),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

load_dotenv()


def create_logs_dir():
    """Create logs directory if it doesn't exist"""
    log_dir = os.path.dirname(os.getenv("LOG_FILE", "logs/bot.log"))
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir)
        logger.info(f"Created logs directory: {log_dir}")


def main():
    """Main bot loop"""
    create_logs_dir()
    
    logger.info("=" * 50)
    logger.info("PoliBot Market Making Bot Starting")
    logger.info("=" * 50)
    
    # Initialize database
    try:
        init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        return
    
    # Initialize portfolio
    initial_capital = float(os.getenv("BOT_INITIAL_CAPITAL", "10000"))
    portfolio = Portfolio(initial_capital)
    logger.info(f"Portfolio initialized with capital: ${initial_capital}")
    
    # Initialize API client
    try:
        api_client = PoliMarketSyncClient()
    except Exception as e:
        logger.error(f"Failed to initialize API client: {e}")
        return
    
    # Initialize market maker
    with api_client:
        market_maker = MarketMaker(portfolio, api_client)
        logger.info("Market maker initialized")
        
        # Main bot loop
        rebalance_interval = int(os.getenv("BOT_REBALANCE_INTERVAL", "300"))
        last_rebalance = time.time()
        iteration = 0
        
        try:
            while True:
                iteration += 1
                loop_start = time.time()
                
                logger.info(f"\n--- Iteration {iteration} ---")
                logger.info(f"Time: {datetime.utcnow().isoformat()}")
                
                # Process markets
                processed = market_maker.process_all_markets()
                logger.info(f"Processed {processed} markets")
                
                # Record metrics
                market_maker.record_metrics()
                stats = portfolio.get_stats()
                logger.info(f"Portfolio: Value=${stats['total_value']:.2f}, "
                          f"Cash=${stats['cash_balance']:.2f}, "
                          f"ROI={stats['roi']:.2f}%, "
                          f"Win Rate={stats['win_rate']:.2f}%")
                
                # Rebalance if needed
                if time.time() - last_rebalance > rebalance_interval:
                    logger.info(f"Rebalancing portfolio (interval: {rebalance_interval}s)")
                    market_maker.rebalance_portfolio()
                    last_rebalance = time.time()
                
                # Log active positions
                if stats["positions"]:
                    logger.info(f"Active positions: {len(stats['positions'])}")
                    for market_id, pos in stats["positions"].items():
                        logger.info(f"  - {market_id}: qty={pos['quantity']}, "
                                  f"entry={pos['entry_price']:.4f}, "
                                  f"current={pos['current_price']:.4f}")
                
                # Wait before next iteration (min 1 second)
                elapsed = time.time() - loop_start
                sleep_time = max(1, 5 - elapsed)  # Target 5 second loop
                logger.debug(f"Iteration completed in {elapsed:.2f}s, sleeping for {sleep_time:.2f}s")
                time.sleep(sleep_time)
                
        except KeyboardInterrupt:
            logger.info("Shutdown signal received")
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {e}", exc_info=True)
        finally:
            logger.info("Closing market maker")
            market_maker.close()
            logger.info("PoliBot shutdown complete")


if __name__ == "__main__":
    main()
