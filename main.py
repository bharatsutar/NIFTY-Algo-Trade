"""
NIFTY Algo Trader - Main Entry Point

Usage:
    python main.py --mode paper
    python main.py --mode live
"""
import argparse
import logging
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/bot.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description='NIFTY Algo Trading Bot')
    parser.add_argument('--mode', choices=['paper', 'live'], default='paper',
                       help='Trading mode: paper or live')
    parser.add_argument('--report', action='store_true',
                       help='Generate performance report from trades')
    parser.add_argument('--backtest', action='store_true',
                       help='Run backtest on historical data')
    args = parser.parse_args()
    
    # Validate configuration
    from config.settings import settings
    settings.validate()
    
    # Handle report generation
    if args.report:
        from src.analytics.performance import PerformanceAnalyzer
        logger.info("Generating performance report...")
        analyzer = PerformanceAnalyzer(settings.TRADES_LOG)
        analyzer.generate_report()
        analyzer.save_report()
        return
    
    # Handle backtesting
    if args.backtest:
        from src.backtest.backtester import Backtester
        from src.data.data_fetcher import DataFetcher
        import pandas as pd
        
        logger.info("Running backtest...")
        
        # Fetch historical data
        data_fetcher = DataFetcher()
        df = data_fetcher.get_historical_data(days=30)
        
        if df is None or df.empty:
            logger.error("❌ Failed to fetch historical data")
            return
        
        # Run backtest
        backtester = Backtester(capital=settings.CAPITAL)
        results = backtester.run(df)
        
        # Display results
        backtester.print_results(results)
        backtester.save_results(results)
        return
    
    # Live trading warning
    if args.mode == 'live':
        logger.warning("="*70)
        logger.warning("⚠️  LIVE TRADING MODE - REAL MONEY AT RISK!")
        logger.warning("="*70)
        confirmation = input("Type 'CONFIRM' to proceed with LIVE trading: ")
        if confirmation != 'CONFIRM':
            logger.info("Live trading cancelled")
            return
    
    logger.info("="*70)
    logger.info(f"NIFTY ALGO TRADER - {args.mode.upper()} MODE")
    logger.info("="*70)
    
    # Import and run bot
    try:
        from src.bot.trader_bot import TradingBot
        
        bot = TradingBot(mode=args.mode, capital=settings.CAPITAL)
        bot.run()
        
    except KeyboardInterrupt:
        logger.info("\n🛑 Bot stopped by user")
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")

if __name__ == "__main__":
    main()