"""
Test Angel One API connection
Run this to verify your credentials work
"""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data.data_fetcher import DataFetcher
from src.utils.logger import setup_logger

logger = setup_logger()

def test_connection():
    """Test API connection and data fetching"""
    
    print("="*70)
    print("TESTING ANGEL ONE API CONNECTION")
    print("="*70)
    print()
    
    try:
        # Test 1: Login
        print("Test 1: Logging in...")
        fetcher = DataFetcher()
        print("✅ Login successful!")
        print()
        
        # Test 2: Get LTP
        print("Test 2: Fetching NIFTY spot price...")
        ltp = fetcher.get_ltp()
        
        if ltp:
            print(f"✅ NIFTY 50 LTP: ₹{ltp:,.2f}")
        else:
            print("❌ Could not fetch LTP")
            return False
        
        print()
        
        # Test 3: Get historical data
        print("Test 3: Fetching historical data...")
        df = fetcher.get_historical_data(interval="FIFTEEN_MINUTE", days=2)
        
        if df is not None and len(df) > 0:
            print(f"✅ Fetched {len(df)} candles")
            print(f"   Latest: {df.iloc[-1]['timestamp']}")
            print(f"   Close: ₹{df.iloc[-1]['close']:,.2f}")
            print(f"   Volume: {df.iloc[-1]['volume']:,.0f}")
        else:
            print("❌ Could not fetch historical data")
            return False
        
        print()
        print("="*70)
        print("✅ ALL TESTS PASSED!")
        print("="*70)
        print()
        print("Your API connection is working correctly.")
        print("You can now run: python main.py --mode paper")
        print()
        
        return True
        
    except Exception as e:
        print()
        print("="*70)
        print("❌ CONNECTION TEST FAILED")
        print("="*70)
        print(f"Error: {e}")
        print()
        print("Troubleshooting:")
        print("1. Check your .env file has correct credentials")
        print("2. Verify API access is enabled in Angel One account")
        print("3. Ensure TOTP secret is correct")
        print("4. Check internet connection")
        print()
        
        return False

if __name__ == "__main__":
    success = test_connection()
    sys.exit(0 if success else 1)