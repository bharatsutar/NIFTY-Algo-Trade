"""
Paper trading simulator
Simulates option trading without real money
"""
import json
from datetime import datetime
import logging
from pathlib import Path
from config.settings import settings
from src.data.option_chain import OptionChainFetcher

logger = logging.getLogger(__name__)

class PaperBroker:
    """Simulate paper trading with virtual capital"""
    
    def __init__(self, capital, data_fetcher=None):
        self.capital = capital
        self.initial_capital = capital
        self.positions = []
        self.trades = []
        self.daily_pnl = 0
        self.trades_today = 0
        
        # Initialize option chain fetcher for real premiums
        self.data_fetcher = data_fetcher
        self.option_chain = None
        if data_fetcher:
            try:
                self.option_chain = OptionChainFetcher(data_fetcher)
                logger.info("✅ Option chain fetcher initialized - using REAL premiums")
            except Exception as e:
                logger.warning(f"⚠️ Could not initialize option chain: {e}. Using fallback premiums")
        else:
            logger.warning("⚠️ No data_fetcher provided - using simulated premiums")
    
    def get_atm_strike(self, spot_price):
        """
        Get ATM (At The Money) strike price
        Rounds to nearest 50
        """
        return round(spot_price / 50) * 50
    
    def buy_option(self, option_type, strike, premium, quantity, spot_price):
        """
        Buy an option (paper trading)
        
        Args:
            option_type: 'CE' or 'PE'
            strike: Strike price
            premium: Option premium (can be overridden with real data)
            quantity: Number of lots
            spot_price: Current NIFTY spot price
        
        Returns:
            Position object or None if failed
        """
        # Try to get REAL premium from option chain
        if self.option_chain:
            try:
                real_premium = self.option_chain.get_option_premium(option_type, strike)
                if real_premium:
                    logger.info(f"Using REAL premium: ₹{real_premium:.2f} (provided: ₹{premium:.2f})")
                    premium = real_premium
                else:
                    logger.warning("Could not fetch real premium, using provided value")
            except Exception as e:
                logger.warning(f"Error fetching real premium: {e}. Using provided value")
        
        # Calculate cost
        cost = premium * quantity * settings.LOT_SIZE
        
        # Check if sufficient capital
        if cost > self.capital:
            logger.warning(f"❌ Insufficient capital: Need ₹{cost:,.0f}, Have ₹{self.capital:,.0f}")
            return None
        
        # Deduct capital
        self.capital -= cost
        
        # Create position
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
        self.trades_today += 1
        
        logger.info(f"✅ BOUGHT {quantity}x {strike}{option_type} @ ₹{premium:.2f}")
        logger.info(f"   Cost: ₹{cost:,.0f} | Remaining Capital: ₹{self.capital:,.0f}")
        
        return position
    
    def sell_option(self, position_id, exit_premium, spot_price, reason="TARGET"):
        """
        Sell an option (close position)
        
        Args:
            position_id: ID of position to close
            exit_premium: Exit premium
            spot_price: Current NIFTY spot price
            reason: Reason for exit (TARGET_1, STOP_LOSS, MANDATORY_EXIT, etc.)
        
        Returns:
            Updated position object or None
        """
        # Find the position
        position = next((p for p in self.positions 
                        if p['id'] == position_id and p['status'] == 'OPEN'), 
                       None)
        
        if not position:
            logger.warning(f"❌ Position {position_id} not found or already closed")
            return None
        
        # Calculate P&L
        entry_cost = position['entry_premium'] * position['quantity'] * settings.LOT_SIZE
        exit_value = exit_premium * position['quantity'] * settings.LOT_SIZE
        pnl = exit_value - entry_cost
        pnl_pct = (pnl / entry_cost) * 100
        
        # Add exit value to capital
        self.capital += exit_value
        
        # Update daily P&L
        self.daily_pnl += pnl
        
        # Update position
        position['exit_premium'] = exit_premium
        position['exit_time'] = datetime.now()
        position['exit_spot'] = spot_price
        position['pnl'] = pnl
        position['pnl_percent'] = pnl_pct
        position['status'] = 'CLOSED'
        position['exit_reason'] = reason
        
        # Move to trades history
        self.trades.append(position.copy())
        
        logger.info(f"✅ SOLD {position['quantity']}x {position['strike']}{position['type']} @ ₹{exit_premium:.2f}")
        logger.info(f"   P&L: ₹{pnl:,.2f} ({pnl_pct:+.1f}%) | Reason: {reason}")
        logger.info(f"   Current Capital: ₹{self.capital:,.0f}")
        
        return position
    
    def get_stats(self):
        """
        Calculate trading statistics
        
        Returns:
            Dictionary with performance metrics
        """
        if not self.trades:
            return None
        
        wins = [t for t in self.trades if t['pnl'] > 0]
        losses = [t for t in self.trades if t['pnl'] <= 0]
        
        total_pnl = sum(t['pnl'] for t in self.trades)
        total_wins = sum(t['pnl'] for t in wins) if wins else 0
        total_losses = abs(sum(t['pnl'] for t in losses)) if losses else 1
        
        win_rate = (len(wins) / len(self.trades) * 100) if self.trades else 0
        profit_factor = (total_wins / total_losses) if total_losses > 0 else 0
        
        # Calculate Sharpe Ratio (simplified)
        returns = [t['pnl_percent'] for t in self.trades]
        avg_return = sum(returns) / len(returns) if returns else 0
        std_return = (sum((r - avg_return) ** 2 for r in returns) / len(returns)) ** 0.5 if len(returns) > 1 else 1
        sharpe_ratio = (avg_return / std_return) if std_return > 0 else 0
        
        return {
            'total_trades': len(self.trades),
            'winners': len(wins),
            'losers': len(losses),
            'win_rate': win_rate,
            'total_pnl': total_pnl,
            'avg_win': (total_wins / len(wins)) if wins else 0,
            'avg_loss': (total_losses / len(losses)) if losses else 0,
            'profit_factor': profit_factor,
            'largest_win': max((t['pnl'] for t in self.trades), default=0),
            'largest_loss': min((t['pnl'] for t in self.trades), default=0),
            'current_capital': self.capital,
            'return_pct': ((self.capital - self.initial_capital) / self.initial_capital) * 100,
            'sharpe_ratio': sharpe_ratio,
            'daily_pnl': self.daily_pnl,
            'trades_today': self.trades_today
        }
    
    def save_trades(self):
        """Save trades to JSON file"""
        # Ensure directory exists
        settings.TRADES_LOG.parent.mkdir(parents=True, exist_ok=True)
        
        # Save trades
        with open(settings.TRADES_LOG, 'w') as f:
            json.dump(self.trades, f, indent=2, default=str)
        
        logger.info(f"✅ Saved {len(self.trades)} trades to {settings.TRADES_LOG}")
    
    def reset_daily_counters(self):
        """Reset daily counters (call at start of new day)"""
        self.daily_pnl = 0
        self.trades_today = 0
        logger.info("🔄 Daily counters reset")