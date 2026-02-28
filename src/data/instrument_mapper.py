"""
Instrument Token Mapper for Angel One
Maps NIFTY option symbols to Angel One instrument tokens
"""
import requests
import pandas as pd
from pathlib import Path
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class InstrumentMapper:
    """
    Download and cache instrument tokens from Angel One
    Required for placing orders and fetching market data
    """
    
    CACHE_FILE = Path("data/cache/instruments.csv")
    INSTRUMENTS_URL = "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"
    
    def __init__(self):
        """Initialize and load instrument mappings"""
        self.instruments = self.load_instruments()
    
    def load_instruments(self):
        """
        Load instrument list from cache or download from Angel One
        
        Returns:
            DataFrame with instrument details
        """
        try:
            # Check if cache exists and is recent (less than 1 day old)
            if self.CACHE_FILE.exists():
                modified_time = datetime.fromtimestamp(self.CACHE_FILE.stat().st_mtime)
                age_hours = (datetime.now() - modified_time).total_seconds() / 3600
                
                if age_hours < 24:
                    logger.info("Loading instruments from cache")
                    return pd.read_csv(self.CACHE_FILE)
                else:
                    logger.info("Cache is old, refreshing instruments")
            
            # Download fresh data
            return self.download_instruments()
            
        except Exception as e:
            logger.error(f"Error loading instruments: {e}")
            return pd.DataFrame()
    
    def download_instruments(self):
        """
        Download instrument master from Angel One
        
        Returns:
            DataFrame with instrument details
        """
        try:
            logger.info("Downloading instruments from Angel One...")
            
            response = requests.get(self.INSTRUMENTS_URL, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            df = pd.DataFrame(data)
            
            logger.info(f"Downloaded {len(df)} instruments")
            
            # Save to cache
            self.CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(self.CACHE_FILE, index=False)
            logger.info(f"Cached instruments to {self.CACHE_FILE}")
            
            return df
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to download instruments: {e}")
            # Try to load old cache as fallback
            if self.CACHE_FILE.exists():
                logger.warning("Using old cache as fallback")
                return pd.read_csv(self.CACHE_FILE)
            return pd.DataFrame()
        
        except Exception as e:
            logger.error(f"Error downloading instruments: {e}", exc_info=True)
            return pd.DataFrame()
    
    def get_option_token(self, strike, option_type, expiry):
        """
        Get instrument token for a NIFTY option
        
        Args:
            strike: Strike price (e.g., 20000)
            option_type: 'CE' for Call or 'PE' for Put
            expiry: Expiry date in format 'DDMMMYYYY' (e.g., '28DEC2023')
        
        Returns:
            Instrument token (string) or None if not found
        """
        try:
            if self.instruments.empty:
                logger.error("Instrument list is empty")
                return None
            
            # Format symbol: NIFTY + DDMMMYY + Strike + CE/PE
            # Note: Angel One uses 2-digit year
            expiry_short = expiry[:7]  # DDMMMYY
            symbol = f"NIFTY{expiry_short}{int(strike)}{option_type}"
            
            # Search in instruments DataFrame
            result = self.instruments[
                (self.instruments['name'] == 'NIFTY') &
                (self.instruments['exch_seg'] == 'NFO') &
                (self.instruments['symbol'] == symbol)
            ]
            
            if not result.empty:
                token = str(result.iloc[0]['token'])
                logger.debug(f"Found token for {symbol}: {token}")
                return token
            
            # If not found, log available similar symbols for debugging
            logger.warning(f"Token not found for {symbol}")
            self._log_similar_symbols(symbol)
            return None
            
        except Exception as e:
            logger.error(f"Error getting option token: {e}", exc_info=True)
            return None
    
    def get_nifty_spot_token(self):
        """
        Get instrument token for NIFTY spot index
        
        Returns:
            Token for NIFTY 50 index
        """
        try:
            result = self.instruments[
                (self.instruments['name'] == 'NIFTY 50') |
                (self.instruments['symbol'] == 'Nifty 50')
            ]
            
            if not result.empty:
                return str(result.iloc[0]['token'])
            
            # Fallback: Known NIFTY token
            logger.warning("Using fallback NIFTY token")
            return "99926000"  # Standard NIFTY 50 token
            
        except Exception as e:
            logger.error(f"Error getting NIFTY token: {e}")
            return "99926000"
    
    def _log_similar_symbols(self, target_symbol):
        """
        Log similar symbols to help debug token lookup issues
        
        Args:
            target_symbol: The symbol that wasn't found
        """
        try:
            # Extract components
            prefix = target_symbol[:10]  # e.g., "NIFTY28DEC"
            
            # Find symbols with same prefix
            nifty_options = self.instruments[
                (self.instruments['name'] == 'NIFTY') &
                (self.instruments['exch_seg'] == 'NFO') &
                (self.instruments['symbol'].str.startswith(prefix, na=False))
            ]
            
            if not nifty_options.empty:
                logger.debug(f"Similar symbols found: {nifty_options['symbol'].head(3).tolist()}")
            
        except Exception as e:
            logger.debug(f"Could not log similar symbols: {e}")
    
    def refresh_cache(self):
        """
        Force refresh of instrument cache
        Deletes existing cache and downloads fresh data
        """
        try:
            if self.CACHE_FILE.exists():
                self.CACHE_FILE.unlink()
                logger.info("Deleted old cache")
            
            self.instruments = self.download_instruments()
            logger.info("Cache refreshed successfully")
            
        except Exception as e:
            logger.error(f"Error refreshing cache: {e}")
    
    def search_instruments(self, name=None, symbol=None, exchange=None):
        """
        Search instruments by criteria
        
        Args:
            name: Instrument name (e.g., 'NIFTY')
            symbol: Trading symbol
            exchange: Exchange segment (e.g., 'NFO', 'NSE')
        
        Returns:
            Filtered DataFrame
        """
        try:
            result = self.instruments.copy()
            
            if name:
                result = result[result['name'].str.contains(name, case=False, na=False)]
            
            if symbol:
                result = result[result['symbol'].str.contains(symbol, case=False, na=False)]
            
            if exchange:
                result = result[result['exch_seg'] == exchange]
            
            return result
            
        except Exception as e:
            logger.error(f"Error searching instruments: {e}")
            return pd.DataFrame()
    
    def get_all_nifty_expiries(self):
        """
        Get all available NIFTY option expiry dates
        
        Returns:
            List of expiry dates
        """
        try:
            nifty_options = self.instruments[
                (self.instruments['name'] == 'NIFTY') &
                (self.instruments['exch_seg'] == 'NFO')
            ]
            
            # Extract expiry from symbol (format: NIFTYDDMMMYYSTRIKECE/PE)
            expiries = nifty_options['symbol'].str.extract(r'NIFTY(\d{2}[A-Z]{3}\d{2})')[0].unique()
            expiries = sorted(expiries.dropna().tolist())
            
            logger.info(f"Found {len(expiries)} NIFTY expiries")
            return expiries
            
        except Exception as e:
            logger.error(f"Error getting expiries: {e}")
            return []
