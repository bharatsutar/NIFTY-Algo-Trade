"""
Backtesting Engine
Run strategy on historical data to evaluate performance
"""
import pandas as pd
import logging
import json
from pathlib import Path
from datetime import datetime
from src.strategy.nifty_strategy import NiftyStrategy
from src.data.indicators import Indicators
from config.strategy_params import params

logger = logging.getLogger(__name__)


class Backtester:
    """Run strategy backtest on historical data"""
    
    def __init__(self, capital=100000):
        """
        Initialize backtester
        
        Args:
            capital: Starting capital for backtest
        """
        self.capital = capital
        self.initial_capital = capital
        self.strategy = NiftyStrategy()
        self.trades = []
        self.equity_curve = []
    
    def run(self, df, start_date=None, end_date=None):
        """
        Run backtest on historical data
        
        Args:
            df: DataFrame with OHLCV data (columns: timestamp, open, high, low, close, volume)
            start_date: Start date for backtest (optional)
            end_date: End date for backtest (optional)
        
        Returns:
            Dict with backtest results
        """
        try:
            logger.info(f"Starting backtest with {len(df)} candles")
            logger.info(f"Initial capital: ₹{self.capital:,.2f}")
            
            # Filter by date range if provided
            if start_date or end_date:
                df = df.copy()
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                if start_date:
                    df = df[df['timestamp'] >= start_date]
                if end_date:
                    df = df[df['timestamp'] <= end_date]
            
            # Calculate all indicators
            logger.info("Calculating indicators...")
            df = Indicators.calculate_all(df)
            
            # Initialize tracking
            position = None
            daily_trades = 0
            last_trade_date = None
            
            # Iterate through candles
            for i in range(50, len(df)):  # Start after indicators stabilize
                current_df = df.iloc[:i+1].copy()
                current = current_df.iloc[-1]
                current_date = pd.to_datetime(current['timestamp']).date()
                
                # Reset daily trade counter
                if last_trade_date != current_date:
                    daily_trades = 0
                    last_trade_date = current_date
                
                # Check if in position
                if position:
                    # Calculate current P&L
                    current_price = current['close']
                    pnl_pct = (current_price - position['entry_price']) / position['entry_price'] * 100
                    
                    exit_reason = None
                    
                    # Check exit conditions
                    if pnl_pct >= params.TARGET_1_PERCENT:
                        exit_reason = 'TARGET_1'
                    elif pnl_pct >= params.TARGET_2_PERCENT:
                        exit_reason = 'TARGET_2'
                    elif pnl_pct <= -params.STOP_LOSS_PERCENT:
                        exit_reason = 'STOP_LOSS'
                    elif current['timestamp'].hour >= 15 and current['timestamp'].minute >= 15:
                        exit_reason = 'EOD_EXIT'
                    
                    # Exit if condition met
                    if exit_reason:
                        self._close_position(position, current, exit_reason)
                        position = None
                
                else:
                    # Check if we can take new position
                    if daily_trades >= params.MAX_TRADES_PER_DAY:
                        continue
                    
                    # Check trading time window
                    hour = current['timestamp'].hour
                    minute = current['timestamp'].minute
                    time_minutes = hour * 60 + minute
                    
                    entry_time_minutes = 9 * 60 + 30  # 09:30
                    exit_time_minutes = 15 * 60  # 15:00
                    
                    if time_minutes < entry_time_minutes or time_minutes > exit_time_minutes:
                        continue
                    
                    # Generate signal
                    signal, details = self.strategy.generate_signal(current_df)
                    
                    if signal in ['BUY_CALL', 'BUY_PUT']:
                        # Open new position
                        position = self._open_position(signal, current, details)
                        daily_trades += 1
                
                # Track equity
                current_equity = self.capital
                if position:
                    # Add unrealized P&L
                    unrealized_pnl = (current['close'] - position['entry_price']) / position['entry_price'] * position['cost']
                    current_equity += unrealized_pnl
                
                self.equity_curve.append({
                    'timestamp': current['timestamp'],
                    'equity': current_equity
                })
            
            # Close any remaining position at end
            if position:
                last_candle = df.iloc[-1]
                self._close_position(position, last_candle, 'BACKTEST_END')
            
            # Generate results
            results = self._generate_results()
            
            logger.info("Backtest completed")
            logger.info(f"Total trades: {len(self.trades)}")
            logger.info(f"Final capital: ₹{self.capital:,.2f}")
            
            return results
            
        except Exception as e:
            logger.error(f"Error running backtest: {e}", exc_info=True)
            return {}
    
    def _open_position(self, signal, candle, details):
        """
        Open a new position
        
        Args:
            signal: 'BUY_CALL' or 'BUY_PUT'
            candle: Current candle data
            details: Signal details
        
        Returns:
            Position dict
        """
        entry_price = candle['close']
        
        # Calculate position size (simplified)
        # In reality, this would be based on option premium
        risk_per_trade = self.capital * (params.RISK_PER_TRADE_PERCENT / 100)
        quantity = 1  # Simplified for backtest
        
        cost = entry_price * 0.01  # Simplified cost calculation
        
        position = {
            'signal': signal,
            'entry_time': candle['timestamp'],
            'entry_price': entry_price,
            'quantity': quantity,
            'cost': cost,
            'confluence': details.get('confluence', 0)
        }
        
        logger.debug(f"OPEN: {signal} at ₹{entry_price:.2f} | Confluence: {position['confluence']}")
        
        return position
    
    def _close_position(self, position, candle, reason):
        """
        Close an existing position
        
        Args:
            position: Position dict
            candle: Current candle data
            reason: Exit reason
        """
        exit_price = candle['close']
        
        # Calculate P&L (simplified)
        pnl_pct = (exit_price - position['entry_price']) / position['entry_price'] * 100
        pnl = pnl_pct * position['cost']
        
        # Update capital
        self.capital += pnl
        
        # Record trade
        trade = {
            'entry_time': position['entry_time'],
            'exit_time': candle['timestamp'],
            'signal': position['signal'],
            'entry_price': position['entry_price'],
            'exit_price': exit_price,
            'quantity': position['quantity'],
            'pnl': pnl,
            'pnl_pct': pnl_pct,
            'exit_reason': reason,
            'confluence': position['confluence']
        }
        
        self.trades.append(trade)
        
        logger.debug(f"CLOSE: {reason} | P&L: ₹{pnl:.2f} ({pnl_pct:.2f}%)")
    
    def _generate_results(self):
        """
        Generate backtest results summary
        
        Returns:
            Dict with results
        """
        if not self.trades:
            return {
                'total_trades': 0,
                'final_capital': self.capital,
                'total_return': 0,
                'message': 'No trades executed'
            }
        
        df = pd.DataFrame(self.trades)
        
        # Calculate metrics
        total_trades = len(df)
        wins = df[df['pnl'] > 0]
        losses = df[df['pnl'] <= 0]
        
        win_rate = len(wins) / total_trades * 100 if total_trades > 0 else 0
        
        total_pnl = df['pnl'].sum()
        total_return = (self.capital - self.initial_capital) / self.initial_capital * 100
        
        avg_win = wins['pnl'].mean() if len(wins) > 0 else 0
        avg_loss = losses['pnl'].mean() if len(losses) > 0 else 0
        
        largest_win = df['pnl'].max()
        largest_loss = df['pnl'].min()
        
        # Profit factor
        gross_profit = wins['pnl'].sum() if len(wins) > 0 else 0
        gross_loss = abs(losses['pnl'].sum()) if len(losses) > 0 else 1
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        # Drawdown
        equity_df = pd.DataFrame(self.equity_curve)
        equity_df['running_max'] = equity_df['equity'].cummax()
        equity_df['drawdown'] = equity_df['equity'] - equity_df['running_max']
        max_drawdown = equity_df['drawdown'].min()
        max_drawdown_pct = max_drawdown / equity_df['running_max'].max() * 100 if equity_df['running_max'].max() > 0 else 0
        
        results = {
            'initial_capital': self.initial_capital,
            'final_capital': self.capital,
            'total_pnl': total_pnl,
            'total_return': total_return,
            'total_trades': total_trades,
            'winners': len(wins),
            'losers': len(losses),
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'largest_win': largest_win,
            'largest_loss': largest_loss,
            'profit_factor': profit_factor,
            'max_drawdown': max_drawdown,
            'max_drawdown_pct': max_drawdown_pct,
            'trades': self.trades,
            'equity_curve': self.equity_curve
        }
        
        return results
    
    def print_results(self, results):
        """
        Print backtest results
        
        Args:
            results: Results dict from run()
        """
        print("\n" + "=" * 80)
        print("📊 BACKTEST RESULTS")
        print("=" * 80)
        
        print("\n💰 CAPITAL")
        print("-" * 80)
        print(f"Initial Capital:     ₹{results['initial_capital']:,.2f}")
        print(f"Final Capital:       ₹{results['final_capital']:,.2f}")
        print(f"Total P&L:           ₹{results['total_pnl']:,.2f}")
        print(f"Total Return:        {results['total_return']:.2f}%")
        
        print("\n📈 TRADES")
        print("-" * 80)
        print(f"Total Trades:        {results['total_trades']}")
        print(f"Winners:             {results['winners']} ({results['win_rate']:.2f}%)")
        print(f"Losers:              {results['losers']}")
        
        print("\n📊 PERFORMANCE")
        print("-" * 80)
        print(f"Average Win:         ₹{results['avg_win']:,.2f}")
        print(f"Average Loss:        ₹{results['avg_loss']:,.2f}")
        print(f"Largest Win:         ₹{results['largest_win']:,.2f}")
        print(f"Largest Loss:        ₹{results['largest_loss']:,.2f}")
        print(f"Profit Factor:       {results['profit_factor']:.2f}")
        
        print("\n📉 RISK")
        print("-" * 80)
        print(f"Max Drawdown:        ₹{results['max_drawdown']:,.2f} ({results['max_drawdown_pct']:.2f}%)")
        
        print("\n" + "=" * 80 + "\n")
    
    def save_results(self, results, output_file=None):
        """
        Save backtest results to file
        
        Args:
            results: Results dict
            output_file: Path to save results
        """
        if output_file is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_file = Path("data/backtest_results") / f"backtest_{timestamp}.json"
        
        try:
            output_file = Path(output_file)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_file, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            
            logger.info(f"Backtest results saved to {output_file}")
            print(f"📄 Results saved to: {output_file}")
            
        except Exception as e:
            logger.error(f"Error saving results: {e}")
