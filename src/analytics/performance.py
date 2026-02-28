"""
Performance Analytics Module
Analyze trading performance and generate reports
"""
import pandas as pd
import json
from pathlib import Path
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class PerformanceAnalyzer:
    """Analyze trading performance and generate detailed reports"""
    
    def __init__(self, trades_file):
        """
        Initialize performance analyzer
        
        Args:
            trades_file: Path to trades JSON file
        """
        self.trades_file = Path(trades_file)
        self.trades = self.load_trades()
    
    def load_trades(self):
        """
        Load trades from JSON file
        
        Returns:
            List of trade dicts
        """
        try:
            if not self.trades_file.exists():
                logger.warning(f"Trades file not found: {self.trades_file}")
                return []
            
            with open(self.trades_file, 'r') as f:
                trades = json.load(f)
            
            logger.info(f"Loaded {len(trades)} trades from {self.trades_file}")
            return trades
            
        except Exception as e:
            logger.error(f"Error loading trades: {e}")
            return []
    
    def calculate_metrics(self):
        """
        Calculate comprehensive performance metrics
        
        Returns:
            Dict with all performance metrics
        """
        if not self.trades:
            logger.warning("No trades to analyze")
            return {}
        
        try:
            df = pd.DataFrame(self.trades)
            
            # Basic metrics
            total_trades = len(df)
            
            # P&L analysis
            wins = df[df['pnl'] > 0]
            losses = df[df['pnl'] <= 0]
            
            num_wins = len(wins)
            num_losses = len(losses)
            
            win_rate = (num_wins / total_trades * 100) if total_trades > 0 else 0
            
            # P&L calculations
            total_pnl = df['pnl'].sum()
            avg_pnl = df['pnl'].mean()
            
            avg_win = wins['pnl'].mean() if num_wins > 0 else 0
            avg_loss = losses['pnl'].mean() if num_losses > 0 else 0
            
            largest_win = df['pnl'].max()
            largest_loss = df['pnl'].min()
            
            # Profit factor (gross profit / gross loss)
            gross_profit = wins['pnl'].sum() if num_wins > 0 else 0
            gross_loss = abs(losses['pnl'].sum()) if num_losses > 0 else 1
            profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
            
            # Expectancy (average profit per trade)
            expectancy = (win_rate / 100 * avg_win) + ((1 - win_rate / 100) * avg_loss)
            
            # Risk-reward ratio
            risk_reward = abs(avg_win / avg_loss) if avg_loss != 0 else 0
            
            # Consecutive wins/losses
            max_consecutive_wins = self._calculate_max_consecutive(df['pnl'] > 0)
            max_consecutive_losses = self._calculate_max_consecutive(df['pnl'] <= 0)
            
            # Drawdown analysis
            df['cumulative_pnl'] = df['pnl'].cumsum()
            df['running_max'] = df['cumulative_pnl'].cummax()
            df['drawdown'] = df['cumulative_pnl'] - df['running_max']
            
            max_drawdown = df['drawdown'].min()
            max_drawdown_pct = (max_drawdown / df['running_max'].max() * 100) if df['running_max'].max() > 0 else 0
            
            # Trade duration analysis (if timestamps available)
            if 'entry_time' in df.columns and 'exit_time' in df.columns:
                df['entry_time'] = pd.to_datetime(df['entry_time'])
                df['exit_time'] = pd.to_datetime(df['exit_time'])
                df['duration_minutes'] = (df['exit_time'] - df['entry_time']).dt.total_seconds() / 60
                avg_duration = df['duration_minutes'].mean()
            else:
                avg_duration = 0
            
            # Exit reason analysis
            if 'exit_reason' in df.columns:
                exit_reasons = df['exit_reason'].value_counts().to_dict()
            else:
                exit_reasons = {}
            
            return {
                'total_trades': total_trades,
                'winners': num_wins,
                'losers': num_losses,
                'win_rate': win_rate,
                'total_pnl': total_pnl,
                'avg_pnl': avg_pnl,
                'avg_win': avg_win,
                'avg_loss': avg_loss,
                'largest_win': largest_win,
                'largest_loss': largest_loss,
                'gross_profit': gross_profit,
                'gross_loss': gross_loss,
                'profit_factor': profit_factor,
                'expectancy': expectancy,
                'risk_reward': risk_reward,
                'max_consecutive_wins': max_consecutive_wins,
                'max_consecutive_losses': max_consecutive_losses,
                'max_drawdown': max_drawdown,
                'max_drawdown_pct': max_drawdown_pct,
                'avg_duration_minutes': avg_duration,
                'exit_reasons': exit_reasons
            }
            
        except Exception as e:
            logger.error(f"Error calculating metrics: {e}", exc_info=True)
            return {}
    
    def _calculate_max_consecutive(self, condition_series):
        """
        Calculate maximum consecutive True values
        
        Args:
            condition_series: Boolean series
        
        Returns:
            Max consecutive count
        """
        max_count = 0
        current_count = 0
        
        for value in condition_series:
            if value:
                current_count += 1
                max_count = max(max_count, current_count)
            else:
                current_count = 0
        
        return max_count
    
    def generate_report(self):
        """Generate and print comprehensive performance report"""
        metrics = self.calculate_metrics()
        
        if not metrics:
            print("\n❌ No trades to analyze\n")
            return
        
        print("\n" + "=" * 80)
        print("📊 TRADING PERFORMANCE REPORT")
        print("=" * 80)
        
        print("\n📈 TRADE STATISTICS")
        print("-" * 80)
        print(f"Total Trades:        {metrics['total_trades']}")
        print(f"Winners:             {metrics['winners']} ({metrics['win_rate']:.2f}%)")
        print(f"Losers:              {metrics['losers']} ({100-metrics['win_rate']:.2f}%)")
        print(f"Max Consecutive Wins:    {metrics['max_consecutive_wins']}")
        print(f"Max Consecutive Losses:  {metrics['max_consecutive_losses']}")
        
        print("\n💰 PROFIT & LOSS")
        print("-" * 80)
        print(f"Total P&L:           ₹{metrics['total_pnl']:,.2f}")
        print(f"Average P&L/Trade:   ₹{metrics['avg_pnl']:,.2f}")
        print(f"Gross Profit:        ₹{metrics['gross_profit']:,.2f}")
        print(f"Gross Loss:          ₹{metrics['gross_loss']:,.2f}")
        
        print("\n📊 AVERAGE TRADES")
        print("-" * 80)
        print(f"Average Winner:      ₹{metrics['avg_win']:,.2f}")
        print(f"Average Loser:       ₹{metrics['avg_loss']:,.2f}")
        print(f"Largest Win:         ₹{metrics['largest_win']:,.2f}")
        print(f"Largest Loss:        ₹{metrics['largest_loss']:,.2f}")
        
        print("\n📐 PERFORMANCE RATIOS")
        print("-" * 80)
        print(f"Profit Factor:       {metrics['profit_factor']:.2f}")
        print(f"Expectancy:          ₹{metrics['expectancy']:,.2f}")
        print(f"Risk/Reward:         1:{metrics['risk_reward']:.2f}")
        
        print("\n📉 RISK METRICS")
        print("-" * 80)
        print(f"Max Drawdown:        ₹{metrics['max_drawdown']:,.2f} ({metrics['max_drawdown_pct']:.2f}%)")
        
        if metrics['avg_duration_minutes'] > 0:
            print("\n⏱️ TIME ANALYSIS")
            print("-" * 80)
            print(f"Avg Trade Duration:  {metrics['avg_duration_minutes']:.1f} minutes")
        
        if metrics['exit_reasons']:
            print("\n🚪 EXIT REASONS")
            print("-" * 80)
            for reason, count in metrics['exit_reasons'].items():
                pct = count / metrics['total_trades'] * 100
                print(f"{reason:20s}  {count} ({pct:.1f}%)")
        
        print("\n" + "=" * 80)
        
        # Performance assessment
        self._print_assessment(metrics)
        
        print()
    
    def _print_assessment(self, metrics):
        """
        Print performance assessment
        
        Args:
            metrics: Metrics dict
        """
        print("\n🎯 PERFORMANCE ASSESSMENT")
        print("-" * 80)
        
        assessments = []
        
        # Win rate
        if metrics['win_rate'] >= 60:
            assessments.append("✅ Excellent win rate")
        elif metrics['win_rate'] >= 50:
            assessments.append("⚠️ Acceptable win rate")
        else:
            assessments.append("❌ Low win rate - needs improvement")
        
        # Profit factor
        if metrics['profit_factor'] >= 2.0:
            assessments.append("✅ Excellent profit factor")
        elif metrics['profit_factor'] >= 1.5:
            assessments.append("⚠️ Good profit factor")
        elif metrics['profit_factor'] >= 1.0:
            assessments.append("⚠️ Marginal profit factor")
        else:
            assessments.append("❌ Negative profit factor - losing strategy")
        
        # Expectancy
        if metrics['expectancy'] > 0:
            assessments.append("✅ Positive expectancy")
        else:
            assessments.append("❌ Negative expectancy - review strategy")
        
        # Risk/Reward
        if metrics['risk_reward'] >= 2.0:
            assessments.append("✅ Excellent risk/reward ratio")
        elif metrics['risk_reward'] >= 1.5:
            assessments.append("⚠️ Good risk/reward ratio")
        else:
            assessments.append("⚠️ Low risk/reward - consider tighter stops")
        
        for assessment in assessments:
            print(f"  {assessment}")
    
    def get_daily_summary(self):
        """
        Get day-by-day performance summary
        
        Returns:
            DataFrame with daily performance
        """
        if not self.trades:
            return pd.DataFrame()
        
        try:
            df = pd.DataFrame(self.trades)
            
            if 'exit_time' not in df.columns:
                return pd.DataFrame()
            
            df['exit_time'] = pd.to_datetime(df['exit_time'])
            df['date'] = df['exit_time'].dt.date
            
            daily = df.groupby('date').agg({
                'pnl': ['sum', 'count'],
            }).reset_index()
            
            daily.columns = ['date', 'pnl', 'trades']
            daily['cumulative_pnl'] = daily['pnl'].cumsum()
            
            return daily
            
        except Exception as e:
            logger.error(f"Error generating daily summary: {e}")
            return pd.DataFrame()
    
    def save_report(self, output_file=None):
        """
        Save performance report to file
        
        Args:
            output_file: Path to save report (default: reports/performance_report.json)
        """
        if output_file is None:
            output_file = Path("reports") / f"performance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        try:
            metrics = self.calculate_metrics()
            
            output_file = Path(output_file)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_file, 'w') as f:
                json.dump(metrics, f, indent=2, default=str)
            
            logger.info(f"Performance report saved to {output_file}")
            print(f"\n📄 Report saved to: {output_file}")
            
        except Exception as e:
            logger.error(f"Error saving report: {e}")
