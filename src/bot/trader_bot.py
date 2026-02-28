"""
Main Trading Bot - Orchestrates the entire trading system
"""
import time
import logging
from datetime import datetime
from config.settings import settings
from config.strategy_params import params
from src.data.data_fetcher import DataFetcher
from src.data.indicators import Indicators
from src.strategy.nifty_strategy import InstitutionalFlowStrategy
from src.trading.paper_broker import PaperBroker
from src.trading.live_broker import LiveBroker
from src.risk.position_sizer import PositionSizer

logger = logging.getLogger(__name__)

class TradingBot:
    """Main trading bot orchestrator"""
    
    def __init__(self, mode='paper', capital=100000):
        self.mode = mode
        self.capital = capital
        
        # Validate credentials before anything else
        logger.info("🔐 Validating credentials...")
        try:
            settings.validate()
            logger.info("✅ Credentials validated")
        except ValueError as e:
            logger.error(f"❌ Credential validation failed: {e}")
            raise
        
        # Initialize components
        logger.info("📡 Connecting to Angel One API...")
        self.data_fetcher = DataFetcher()
        
        # Check if API connection successful
        if not self.data_fetcher.access_token:
            logger.error("❌ Failed to connect to Angel One. Check your credentials and internet connection.")
            raise ConnectionError("Could not authenticate with Angel One API")
        
        logger.info("✅ API connection successful")
        
        self.strategy = InstitutionalFlowStrategy()
        
        # Initialize broker based on mode
        if mode == 'paper':
            settings.create_directories()  # Ensure log directories exist
            self.broker = PaperBroker(capital, self.data_fetcher)
            logger.info("✅ Paper trading mode - Using simulated trades")
        elif mode == 'live':
            logger.warning("⚠️⚠️⚠️ LIVE MODE ACTIVATED - USING REAL MONEY ⚠️⚠️⚠️")
            confirmation = input("Type 'CONFIRM' to proceed with LIVE trading: ")
            if confirmation != 'CONFIRM':
                raise ValueError("Live trading not confirmed. Exiting.")
            self.broker = LiveBroker(self.data_fetcher)
            logger.warning("🚨 LIVE BROKER INITIALIZED - REAL MONEY MODE 🚨")
        else:
            raise ValueError(f"Invalid mode: {mode}. Must be 'paper' or 'live'")
        
        # State
        self.is_running = False
        self.current_position = None
        self.last_date = None
        
        logger.info(f"✅ Trading Bot initialized in {mode.upper()} mode")
        logger.info(f"💰 Starting capital: ₹{capital:,.0f}")
    
    def get_market_data_safe(self, interval="FIFTEEN_MINUTE", days=5, max_retries=3):
        """
        Fetch market data with retry logic
        
        Args:
            interval: Candle interval
            days: Number of days to fetch
            max_retries: Number of retry attempts
            
        Returns:
            DataFrame or None if failed after retries
        """
        for attempt in range(max_retries):
            try:
                df = self.data_fetcher.get_historical_data(interval=interval, days=days)
                if df is not None and len(df) > 0:
                    return df
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1}/{max_retries} failed: {e}")
                if attempt < max_retries - 1:
                    time.sleep(5)  # Wait before retry
        
        return None
    
    def get_spot_price_safe(self, max_retries=3):
        """
        Get spot price with retry logic
        
        Returns:
            float or None if failed after retries
        """
        for attempt in range(max_retries):
            try:
                ltp = self.data_fetcher.get_ltp()
                if ltp and ltp > 0:
                    return ltp
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1}/{max_retries} to fetch spot: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)
        
        return None
    
    def is_market_open(self):
        """Check if market is currently open"""
        now = datetime.now()
        hour = now.hour
        minute = now.minute
        day_of_week = now.weekday()
        
        # Weekend check
        if day_of_week >= 5:  # Saturday=5, Sunday=6
            return False
        
        # Market hours: 9:15 AM - 3:30 PM
        if hour < 9 or hour > 15:
            return False
        if hour == 9 and minute < 15:
            return False
        if hour == 15 and minute > 30:
            return False
        
        return True
    
    def should_exit_all_positions(self):
        """Check if mandatory exit time (2 PM)"""
        now = datetime.now()
        return now.hour >= params.MANDATORY_EXIT_HOUR
    
    def check_daily_limits(self):
        """Check if daily trading limits reached"""
        stats = self.broker.get_stats()
        if not stats:
            return True
        
        # Check daily loss limit
        if stats['daily_pnl'] < -(self.capital * params.DAILY_LOSS_LIMIT):
            logger.warning(f"⚠️ Daily loss limit reached: ₹{stats['daily_pnl']:,.2f}")
            return False
        
        # Check max trades per day
        if stats['trades_today'] >= params.MAX_TRADES_PER_DAY:
            logger.warning(f"⚠️ Max trades per day reached: {stats['trades_today']}")
            return False
        
        return True
    
    def get_realistic_premium(self, spot_price, option_type, strike):
        """Calculate realistic option premium for paper trading"""
        try:
            # Try real option chain first
            if self.broker.option_chain:
                real_premium = self.broker.option_chain.get_option_premium(option_type, strike)
                if real_premium and real_premium > 0:
                    return real_premium
        except Exception as e:
            logger.debug(f"Could not fetch real premium: {e}")
        
        # Fallback: Use volatility-based estimation (Black-Scholes approximation)
        # ATM options typically worth 0.6-0.8% of spot for short-dated options
        distance_pct = abs(spot_price - strike) / spot_price
        
        # Base premium: 0.7% for ATM
        base_premium = spot_price * 0.007
        
        # Adjusted for distance from ATM
        adjusted_premium = base_premium * (1 - (distance_pct * 2))
        
        # Minimum premium Rs. 1, Maximum 5% of spot
        adjusted_premium = max(min(adjusted_premium, spot_price * 0.05), 1.0)
        
        logger.debug(f"Using estimated premium for {strike}{option_type}: ₹{adjusted_premium:.2f}")
        return adjusted_premium

    def execute_trade(self, signal, spot_price, size_multiplier=1.0):
        """Execute a trade based on signal"""
        try:
            # Get ATM strike
            strike = self.broker.get_atm_strike(spot_price)
            
            # Determine option type
            option_type = 'CE' if signal == 'BUY_CE' else 'PE'
            
            # Get realistic premium (real or estimated)
            premium = self.get_realistic_premium(spot_price, option_type, strike)
            
            # Calculate position size — size_multiplier adjusts lots
            # based on bonus flags (absorption, divergence, fake move)
            quantity = PositionSizer.calculate_position_size(
                self.broker.capital,
                params.RISK_PER_TRADE,
                premium,
                size_multiplier=size_multiplier
            )
            
            # Execute buy
            position = self.broker.buy_option(
                option_type=option_type,
                strike=strike,
                premium=premium,
                quantity=quantity,
                spot_price=spot_price
            )
            
            if position:
                self.current_position = position
                
                # Calculate and log targets
                targets = PositionSizer.calculate_targets(premium)
                
                logger.info(f"🚀 TRADE EXECUTED: {option_type} {strike}")
                logger.info(f"   Entry: ₹{premium:.2f}")
                logger.info(f"   SL: ₹{targets['stop_loss']:.2f} (-{params.STOP_LOSS_PERCENT*100:.0f}%)")
                logger.info(f"   T1: ₹{targets['target_1']:.2f} (+{params.TARGET_1_PERCENT*100:.0f}%)")
                logger.info(f"   T2: ₹{targets['target_2']:.2f} (+{params.TARGET_2_PERCENT*100:.0f}%)")
            
            return position
            
        except Exception as e:
            logger.error(f"❌ Error executing trade: {e}")
            return None
    
    def close_position(self, position, exit_premium, spot_price, reason="TARGET"):
        """
        Close a position - works with both PaperBroker and LiveBroker
        
        Args:
            position: Position dict
            exit_premium: Exit premium price
            spot_price: Current spot price
            reason: Exit reason
        """
        try:
            if self.mode == 'paper':
                # PaperBroker uses position_id
                self.broker.sell_option(
                    position['id'],
                    exit_premium,
                    spot_price,
                    reason=reason
                )
            elif self.mode == 'live':
                # LiveBroker uses position dict
                self.broker.sell_option(position, reason=reason)
            else:
                logger.error(f"Unknown broker mode: {self.mode}")
        except Exception as e:
            logger.error(f"Error closing position: {e}")
    
    def manage_position(self, spot_price):
        """Manage open position - check SL and targets"""
        if not self.current_position:
            return
        
        # Get realistic current premium
        entry_premium = self.current_position['entry_premium']
        option_type = self.current_position['type']
        strike = self.current_position['strike']
        current_premium = self.get_realistic_premium(spot_price, option_type, strike)
        
        # Calculate P&L percentage
        pnl_pct = ((current_premium - entry_premium) / entry_premium)
        
        # Check stop-loss
        if pnl_pct <= -params.STOP_LOSS_PERCENT:
            logger.warning(f"⚠️ STOP-LOSS HIT! P&L: {pnl_pct*100:.1f}%")
            self.close_position(
                self.current_position,
                current_premium,
                spot_price,
                reason="STOP_LOSS"
            )
            self.current_position = None
            return
        
        # Check target 1
        if pnl_pct >= params.TARGET_1_PERCENT:
            logger.info(f"🎯 TARGET 1 HIT! P&L: {pnl_pct*100:.1f}%")
            self.close_position(
                self.current_position,
                current_premium,
                spot_price,
                reason="TARGET_1"
            )
            self.current_position = None
            return
        
        # Check target 2
        if pnl_pct >= params.TARGET_2_PERCENT:
            logger.info(f"🎯🎯 TARGET 2 HIT! P&L: {pnl_pct*100:.1f}%")
            self.close_position(
                self.current_position,
                current_premium,
                spot_price,
                reason="TARGET_2"
            )
            self.current_position = None
            return
    
    def run_trading_loop(self):
        """Main trading loop"""
        logger.info("🔄 Starting trading loop...")
        
        while self.is_running:
            try:
                # Check if new day (reset daily counters)
                today = datetime.now().date()
                if self.last_date != today:
                    self.broker.reset_daily_counters()
                    self.last_date = today
                
                # Check if market is open
                if not self.is_market_open():
                    logger.info("⏸️  Market is closed. Waiting...")
                    time.sleep(60)
                    continue
                
                # Check mandatory exit time
                if self.should_exit_all_positions():
                    if self.current_position:
                        logger.warning("⏰ MANDATORY EXIT TIME - Closing all positions")
                        spot_price = self.get_spot_price_safe()
                        if spot_price:
                            option_type = self.current_position['type']
                            strike = self.current_position['strike']
                            current_premium = self.get_realistic_premium(spot_price, option_type, strike)
                            self.close_position(
                                self.current_position,
                                current_premium,
                                spot_price,
                                reason="MANDATORY_EXIT"
                            )
                        self.current_position = None
                    
                    logger.info("✅ Trading stopped for today")
                    time.sleep(3600)  # Sleep for 1 hour
                    continue
                
                # Check daily limits
                if not self.check_daily_limits():
                    logger.warning("⚠️ Daily limits reached. Stopping for today.")
                    time.sleep(3600)
                    continue
                
                # Fetch 15m primary data
                df = self.get_market_data_safe(
                    interval="FIFTEEN_MINUTE",
                    days=5
                )

                if df is None or len(df) < 50:
                    logger.warning("⚠️ Insufficient data, waiting...")
                    time.sleep(60)
                    continue

                # Fetch 1m data for accurate buy/sell volume split
                df_1m = self.get_market_data_safe(
                    interval="ONE_MINUTE",
                    days=2,
                    max_retries=1
                )
                if df_1m is None or len(df_1m) == 0:
                    logger.debug("1m data unavailable — using bar colour approximation")
                
                # Get current spot price
                spot_price = self.get_spot_price_safe()
                
                if spot_price is None:
                    logger.warning("⚠️ Could not fetch spot price")
                    time.sleep(30)
                    continue
                
                # Calculate all Institutional Flow Suite indicators
                df = Indicators.calculate_all(
                    df,
                    df_1m    = df_1m,
                    vp_bins  = params.VP_BINS,
                    va_pct   = params.VA_PCT,
                    rel_len  = params.REL_LEN,
                    z_len    = params.Z_LEN,
                    abs_v_z  = params.ABS_VOL_ZSCORE,
                    abs_p_z  = params.ABS_PRICE_ZSCORE,
                    fake_v_z = params.FAKE_VOL_ZSCORE,
                    fake_p_z = params.FAKE_PRICE_ZSCORE,
                    div_look = params.DIV_LOOKBACK,
                    div_cool = params.DIV_COOLDOWN,
                )
                
                # Manage existing position
                if self.current_position:
                    self.manage_position(spot_price)
                    time.sleep(30)  # Check every 30 seconds when in position
                    continue
                
                # Generate signal (only if no open position)
                signal, details = self.strategy.generate_signal(df)
                
                if signal:
                    logger.info(f"🚨 SIGNAL DETECTED: {signal}")
                    logger.info(f"   VP Level  : {details.get('nearest_vp')}")
                    logger.info(f"   POC       : {details.get('poc')}")
                    logger.info(f"   VWAP      : {'ABOVE' if details.get('above_vwap') else 'BELOW'}")
                    logger.info(f"   RVOL      : {details.get('rvol')}x")
                    logger.info(f"   Delta     : {details.get('delta'):+.0f}")
                    logger.info(f"   Size      : {details.get('size_multiplier', 1.0):.0%} ({PositionSizer.describe_size(details.get('size_multiplier', 1.0))})")
                    logger.info(f"   Absorption: {'YES' if details.get('is_abs') else 'no'}")
                    logger.info(f"   CVD Div   : {'BULL' if details.get('bull_div') else 'BEAR' if details.get('bear_div') else 'none'}")

                    # Execute trade — pass size_multiplier from strategy
                    self.execute_trade(
                        signal,
                        spot_price,
                        size_multiplier=details.get('size_multiplier', 1.0)
                    )
                
                # Wait before next iteration
                time.sleep(60)  # Check every 1 minute when not in position
                
            except KeyboardInterrupt:
                logger.info("🛑 Bot stopped by user")
                self.is_running = False
                break
            except Exception as e:
                logger.error(f"❌ Error in trading loop: {e}")
                time.sleep(60)
    
    def run(self):
        """Start the bot"""
        self.is_running = True
        
        logger.info("="*70)
        logger.info("🤖 TRADING BOT STARTED")
        logger.info("="*70)
        logger.info(f"Mode: {self.mode.upper()}")
        logger.info(f"Strategy: {self.strategy.name}")
        logger.info(f"Capital: ₹{self.capital:,.0f}")
        logger.info("="*70)
        
        try:
            self.run_trading_loop()
        except Exception as e:
            logger.error(f"❌ Fatal error: {e}")
        finally:
            # Save trades
            self.broker.save_trades()
            
            # Print final stats
            stats = self.broker.get_stats()
            if stats:
                logger.info("="*70)
                logger.info("📊 SESSION STATISTICS")
                logger.info("="*70)
                logger.info(f"Total Trades: {stats['total_trades']}")
                logger.info(f"Winners: {stats['winners']} | Losers: {stats['losers']}")
                logger.info(f"Win Rate: {stats['win_rate']:.1f}%")
                logger.info(f"Total P&L: ₹{stats['total_pnl']:,.2f}")
                logger.info(f"Final Capital: ₹{stats['current_capital']:,.2f}")
                logger.info(f"Return: {stats['return_pct']:+.2f}%")
                logger.info(f"Profit Factor: {stats['profit_factor']:.2f}")
                logger.info(f"Sharpe Ratio: {stats['sharpe_ratio']:.2f}")
                logger.info("="*70)
            
            logger.info("✅ Bot stopped gracefully")