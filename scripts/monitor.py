"""
Bot health monitor
Check if bot is running properly
"""
import sys
import json
import subprocess
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import settings

def check_bot_health():
    """Check bot status and health"""
    
    print("\n" + "="*70)
    print("🏥 BOT HEALTH CHECK")
    print("="*70)
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Check 1: Process running
    print("1️⃣  Checking if bot is running...")
    try:
        result = subprocess.run(['pgrep', '-f', 'main.py'], 
                              capture_output=True, text=True)
        if result.returncode == 0:
            pid = result.stdout.strip()
            print(f"   ✅ Bot is RUNNING (PID: {pid})")
        else:
            print("   ❌ Bot is NOT running")
            print("   Start with: python main.py --mode paper")
    except Exception as e:
        print(f"   ⚠️  Could not check process: {e}")
    
    print()
    
    # Check 2: Log file activity
    print("2️⃣  Checking log activity...")
    if settings.BOT_LOG.exists():
        mod_time = datetime.fromtimestamp(settings.BOT_LOG.stat().st_mtime)
        seconds_ago = (datetime.now() - mod_time).total_seconds()
        
        if seconds_ago < 120:
            print(f"   ✅ Logs active (updated {int(seconds_ago)}s ago)")
        else:
            print(f"   ⚠️  Logs stale (updated {int(seconds_ago)}s ago)")
        
        # Show last 3 lines
        with open(settings.BOT_LOG, 'r') as f:
            lines = f.readlines()
            print("\n   Last 3 log entries:")
            for line in lines[-3:]:
                print(f"   {line.strip()}")
    else:
        print("   ⚠️  No log file found")
    
    print()
    
    # Check 3: Trades
    print("3️⃣  Checking trade activity...")
    if settings.TRADES_LOG.exists():
        with open(settings.TRADES_LOG, 'r') as f:
            try:
                trades = json.load(f)
                print(f"   ✅ {len(trades)} trades logged")
                
                if trades:
                    last_trade = trades[-1]
                    print(f"   Last trade: {last_trade.get('type')} {last_trade.get('strike')}")
                    print(f"   P&L: ₹{last_trade.get('pnl', 0):,.2f}")
                    print(f"   Time: {last_trade.get('entry_time')}")
            except Exception as e:
                print(f"   ⚠️  Could not read trades: {e}")
    else:
        print("   ℹ️  No trades yet (normal for new setup)")
    
    print()
    
    # Check 4: Disk space
    print("4️⃣  Checking system resources...")
    import shutil
    stat = shutil.disk_usage('.')
    free_gb = stat.free / (1024**3)
    print(f"   💾 Disk space: {free_gb:.2f} GB free")
    
    print()
    print("="*70)
    print()

if __name__ == "__main__":
    check_bot_health()