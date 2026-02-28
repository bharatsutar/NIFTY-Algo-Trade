#!/usr/bin/env python3
"""
NIFTY Algo Trader - Complete Code Generator
Generates all Python source files for the trading bot

Run this to create the entire codebase:
    python generate_complete_code.py
"""

from pathlib import Path

def create_file(path: Path, content: str):
    """Create a file with given content"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w') as f:
        f.write(content)
    print(f"✅ Created: {path}")

def generate_all_code():
    """Generate all source code files"""
    
    base = Path(".")
    
    print("="*70)
    print("NIFTY ALGO TRADER - Complete Code Generator")
    print("="*70)
    print()
    
    # ==================== SRC/DATA ====================
    
    print("📦 Creating data modules...")
    
    create_file(base / "src/data/data_fetcher.py", '''"""
Market data fetching from Angel One API
"""
import pandas as pd
import pyotp
from smartapi import SmartConnect
from datetime import datetime, timedelta
import logging
from config.settings import settings

logger = logging.getLogger(__name__)

class DataFetcher:
    """Fetch market data from Angel One"""
    
    def __init__(self):
        self.api = SmartConnect(api_key=settings.ANGEL_API_KEY)
        self.access_token = None
        self.login()
    
    def login(self):
        """Login to Angel One API"""
        try:
            totp = pyotp.TOTP(settings.ANGEL_TOTP_SECRET).now()
            
            data = self.api.generateSession(
                settings.ANGEL_CLIENT_ID,
                settings.ANGEL_PASSWORD,
                totp
            )
            
            if data['status']:
                self.access_token = data['data']['jwtToken']
                logger.info("✅ Logged in to Angel One")
                return True
            else:
                logger.error(f"❌ Login failed: {data['message']}")
                return False
        except Exception as e:
            logger.error(f"❌ Login error: {e}")
            return False
    
    def get_ltp(self):
        """Get Last Traded Price of NIFTY"""
        try:
            ltp_data = self.api.ltpData(
                settings.EXCHANGE,
                settings.SYMBOL,
                settings.INSTRUMENT_TOKEN
            )
            
            if ltp_data['status']:
                return float(ltp_data['data']['ltp'])
            return None
        except Exception as e:
            logger.error(f"Error getting LTP: {e}")
            return None
    
    def get_historical_data(self, interval="FIFTEEN_MINUTE", days=5):
        """Get historical candlestick data"""
        try:
            to_date = datetime.now()
            from_date = to_date - timedelta(days=days)
            
            params = {
                "exchange": settings.EXCHANGE,
                "symboltoken": settings.INSTRUMENT_TOKEN,
                "interval": interval,
                "fromdate": from_date.strftime("%Y-%m-%d %H:%M"),
                "todate": to_date.strftime("%Y-%m-%d %H:%M")
            }
            
            data = self.api.getCandleData(params)
            
            if data['status']:
                df = pd.DataFrame(
                    data['data'],
                    columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
                )
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                for col in ['open', 'high', 'low', 'close', 'volume']:
                    df[col] = pd.to_numeric(df[col])
                
                return df
            return None
        except Exception as e:
            logger.error(f"Error getting historical data: {e}")
            return None
''')
    
    create_file(base / "src/data/indicators.py", '''"""
Technical indicators calculation
"""
import pandas as pd
import pandas_ta as ta
import numpy as np

class Indicators:
    """Calculate technical indicators"""
    
    @staticmethod
    def calculate_all(df):
        """Calculate all indicators"""
        df = df.copy()
        
        # EMAs
        df['ema_20'] = ta.ema(df['close'], length=20)
        df['ema_50'] = ta.ema(df['close'], length=50)
        
        # ADX
        adx_df = ta.adx(df['high'], df['low'], df['close'], length=14)
        df['adx'] = adx_df['ADX_14']
        
        # VWAP
        df['vwap'] = Indicators.calculate_vwap(df)
        
        # Volume MA
        df['volume_ma'] = df['volume'].rolling(20).mean()
        
        # PDH/PDL
        df['pdh'] = Indicators.get_previous_day_high(df)
        df['pdl'] = Indicators.get_previous_day_low(df)
        
        return df.dropna()
    
    @staticmethod
    def calculate_vwap(df):
        """Calculate VWAP"""
        df = df.copy()
        df['date'] = df['timestamp'].dt.date
        df['typical_price'] = (df['high'] + df['low'] + df['close']) / 3
        df['tp_volume'] = df['typical_price'] * df['volume']
        
        df['cumsum_tp_vol'] = df.groupby('date')['tp_volume'].cumsum()
        df['cumsum_vol'] = df.groupby('date')['volume'].cumsum()
        
        df['vwap'] = df['cumsum_tp_vol'] / df['cumsum_vol']
        return df['vwap']
    
    @staticmethod
    def get_previous_day_high(df):
        """Get previous day high"""
        df = df.copy()
        df['date'] = df['timestamp'].dt.date
        daily_high = df.groupby('date')['high'].max().shift(1)
        df['pdh'] = df['date'].map(daily_high)
        return df['pdh']
    
    @staticmethod
    def get_previous_day_low(df):
        """Get previous day low"""
        df = df.copy()
        df['date'] = df['timestamp'].dt.date
        daily_low = df.groupby('date')['low'].min().shift(1)
        df['pdl'] = df['date'].map(daily_low)
        return df['pdl']
''')
    
    # ==================== SRC/STRATEGY ====================
    
    print("📦 Creating strategy modules...")
    
    create_file(base / "src/strategy/nifty_strategy.py", '''"""
Main NIFTY trading strategy
"""
import logging
from config.strategy_params import params

logger = logging.getLogger(__name__)

class NiftyStrategy:
    """NIFTY 50 options trading strategy"""
    
    def __init__(self):
        self.name = "Multi-Timeframe Confluence Strategy"
    
    def check_trend(self, df):
        """Determine market trend"""
        last = df.iloc[-1]
        
        if (last['close'] > last['ema_20'] and 
            last['close'] > last['ema_50'] and
            last['ema_20'] > last['ema_50']):
            return 'BULL'
        elif (last['close'] < last['ema_20'] and 
              last['close'] < last['ema_50'] and
              last['ema_20'] < last['ema_50']):
            return 'BEAR'
        else:
            return 'NEUTRAL'
    
    def check_filters(self, df):
        """Check all entry filters"""
        last = df.iloc[-1]
        prev = df.iloc[-2]
        
        filters = {}
        
        # ADX filter
        adx_threshold = params.get_effective_adx_threshold()
        filters['adx'] = last['adx'] > adx_threshold
        
        # Volume filter
        vol_mult = params.get_effective_volume_multiplier()
        filters['volume'] = last['volume'] > (last['volume_ma'] * vol_mult)
        
        # VWAP filter
        trend = self.check_trend(df)
        if trend == 'BULL':
            filters['vwap'] = last['close'] > last['vwap']
        elif trend == 'BEAR':
            filters['vwap'] = last['close'] < last['vwap']
        else:
            filters['vwap'] = False
        
        # Breakout filters
        filters['pdh_break'] = prev['close'] < last['pdh'] and last['close'] > last['pdh']
        filters['pdl_break'] = prev['close'] > last['pdl'] and last['close'] < last['pdl']
        
        # Time filter
        hour = last['timestamp'].hour
        minute = last['timestamp'].minute
        trade_end_hour, trade_end_min = params.get_effective_trade_end()
        
        start_ok = (hour > params.TRADE_START_HOUR or 
                    (hour == params.TRADE_START_HOUR and minute >= params.TRADE_START_MIN))
        end_ok = (hour < trade_end_hour or 
                  (hour == trade_end_hour and minute <= trade_end_min))
        
        filters['time'] = start_ok and end_ok
        
        return filters
    
    def calculate_confluence(self, filters, trend):
        """Calculate confluence score 0-10"""
        score = 0
        
        if filters['adx']:
            score += 2
        if filters['volume']:
            score += 2
        if filters['vwap']:
            score += 2
        if trend in ['BULL', 'BEAR']:
            score += 2
        if filters['time']:
            score += 1
        if filters['pdh_break'] or filters['pdl_break']:
            score += 1
        
        return score
    
    def generate_signal(self, df):
        """Generate trading signal"""
        trend = self.check_trend(df)
        
        if trend == 'NEUTRAL':
            logger.info("⚠️ Market is neutral/choppy - No trade")
            return None, {}
        
        filters = self.check_filters(df)
        confluence = self.calculate_confluence(filters, trend)
        
        if confluence < params.MIN_CONFLUENCE_SCORE:
            logger.info(f"⚠️ Low confluence ({confluence}/10) - No trade")
            return None, {'confluence': confluence}
        
        signal = None
        
        # BUY CALL
        if (trend == 'BULL' and filters['pdh_break'] and
            filters['adx'] and filters['volume'] and 
            filters['vwap'] and filters['time']):
            signal = 'BUY_CE'
        
        # BUY PUT
        elif (trend == 'BEAR' and filters['pdl_break'] and
              filters['adx'] and filters['volume'] and
              filters['vwap'] and filters['time']):
            signal = 'BUY_PE'
        
        return signal, {
            'trend': trend,
            'confluence': confluence,
            'filters': filters
        }
''')
    
    # ==================== SRC/TRADING ====================
    
    print("📦 Creating trading modules...")
    
    create_file(base / "src/trading/paper_broker.py", '''"""
Paper trading simulator
"""
import json
from datetime import datetime
import logging
from config.settings import settings

logger = logging.getLogger(__name__)

class PaperBroker:
    """Simulate paper trading"""
    
    def __init__(self, capital):
        self.capital = capital
        self.initial_capital = capital
        self.positions = []
        self.trades = []
    
    def get_atm_strike(self, spot_price):
        """Get ATM strike"""
        return round(spot_price / 50) * 50
    
    def buy_option(self, option_type, strike, premium, quantity, spot_price):
        """Buy option (paper)"""
        cost = premium * quantity * settings.LOT_SIZE
        
        if cost > self.capital:
            logger.warning(f"❌ Insufficient capital: {cost} > {self.capital}")
            return None
        
        self.capital -= cost
        
        position = {
            'id': len(self.positions) + 1,
            'type': option_type,
            'strike': strike,
            'entry_premium': premium,
            'quantity': quantity,
            'entry_time': datetime.now(),
            'entry_spot': spot_price,
            'status': 'OPEN'
        }
        
        self.positions.append(position)
        logger.info(f"✅ BOUGHT {quantity}x {strike}{option_type} @ ₹{premium}")
        
        return position
    
    def sell_option(self, position_id, exit_premium, spot_price, reason="TARGET"):
        """Sell option (paper)"""
        position = next((p for p in self.positions 
                        if p['id'] == position_id and p['status'] == 'OPEN'), None)
        
        if not position:
            return None
        
        entry_cost = position['entry_premium'] * position['quantity'] * settings.LOT_SIZE
        exit_value = exit_premium * position['quantity'] * settings.LOT_SIZE
        pnl = exit_value - entry_cost
        pnl_pct = (pnl / entry_cost) * 100
        
        self.capital += exit_value
        
        position['exit_premium'] = exit_premium
        position['exit_time'] = datetime.now()
        position['exit_spot'] = spot_price
        position['pnl'] = pnl
        position['pnl_percent'] = pnl_pct
        position['status'] = 'CLOSED'
        position['exit_reason'] = reason
        
        self.trades.append(position.copy())
        
        logger.info(f"✅ SOLD {position['quantity']}x {position['strike']}{position['type']} @ ₹{exit_premium}")
        logger.info(f"   P&L: ₹{pnl:.2f} ({pnl_pct:+.1f}%) | {reason}")
        
        return position
    
    def get_stats(self):
        """Get trading statistics"""
        if not self.trades:
            return None
        
        wins = [t for t in self.trades if t['pnl'] > 0]
        losses = [t for t in self.trades if t['pnl'] <= 0]
        
        total_pnl = sum(t['pnl'] for t in self.trades)
        win_rate = len(wins) / len(self.trades) * 100
        
        return {
            'total_trades': len(self.trades),
            'winners': len(wins),
            'losers': len(losses),
            'win_rate': win_rate,
            'total_pnl': total_pnl,
            'current_capital': self.capital,
            'return_pct': ((self.capital - self.initial_capital) / self.initial_capital) * 100
        }
    
    def save_trades(self):
        """Save trades to JSON"""
        settings.TRADES_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(settings.TRADES_LOG, 'w') as f:
            json.dump(self.trades, f, indent=2, default=str)
''')
    
    # ==================== MAIN.PY ====================
    
    print("📦 Creating main.py...")
    
    create_file(base / "main.py", '''"""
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
    args = parser.parse_args()
    
    # Validate configuration
    from config.settings import settings
    settings.validate()
    
    logger.info("="*70)
    logger.info(f"NIFTY ALGO TRADER - {args.mode.upper()} MODE")
    logger.info("="*70)
    
    # Import and run bot
    from src.bot.trader_bot import TradingBot
    
    bot = TradingBot(mode=args.mode, capital=settings.CAPITAL)
    bot.run()

if __name__ == "__main__":
    main()
''')
    
    print()
    print("="*70)
    print("✅ ALL PYTHON FILES GENERATED!")
    print("="*70)
    print()
    print("Next steps:")
    print("1. cp .env.example .env")
    print("2. Edit .env with your Angel One credentials")
    print("3. pip install -r requirements.txt")
    print("4. python main.py --mode paper")
    print()

if __name__ == "__main__":
    generate_all_code()
