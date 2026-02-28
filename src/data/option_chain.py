"""
Option Chain Data Fetcher
Fetch real-time option premiums from Angel One
"""
import logging
from datetime import datetime, timedelta
from config.settings import settings

logger = logging.getLogger(__name__)


class OptionChainFetcher:
    """Fetch real-time option chain data from Angel One"""
    
    def __init__(self, data_fetcher):
        """
        Initialize option chain fetcher
        
        Args:
            data_fetcher: DataFetcher instance with initialized API
        """
        self.api = data_fetcher.api
        self.data_fetcher = data_fetcher
    
    def get_current_expiry(self):
        """
        Get current week's NIFTY expiry date
        
        NIFTY options expire every Thursday
        
        Returns:
            Expiry date string in format 'DDMMMYYYY' (e.g., '28DEC2023')
        """
        today = datetime.now()
        
        # Find next Thursday (weekday 3)
        days_ahead = 3 - today.weekday()  # Thursday = 3
        
        if days_ahead <= 0:  # If today is Thursday or later in week
            days_ahead += 7
        
        next_thursday = today + timedelta(days=days_ahead)
        
        # Format as DDMMMYYYY (e.g., 28DEC2023)
        return next_thursday.strftime('%d%b%Y').upper()
    
    def get_option_premium(self, option_type, strike, expiry_date=None):
        """
        Get current premium (LTP) for an option
        
        Args:
            option_type: 'CE' for Call or 'PE' for Put
            strike: Strike price (e.g., 20000)
            expiry_date: Expiry date string 'DDMMMYYYY' (e.g., '28DEC2023')
                        If None, uses current week's expiry
        
        Returns:
            Premium price (float) or None if failed
        """
        try:
            if expiry_date is None:
                expiry_date = self.get_current_expiry()
            
            # Construct Angel One option symbol
            # Format: NIFTY + DDMMMYY + Strike + CE/PE
            # Example: NIFTY28DEC2320000CE
            expiry_short = expiry_date[:7]  # DDMMMYY (remove year's first 2 digits)
            symbol = f"NIFTY{expiry_short}{int(strike)}{option_type}"
            
            logger.debug(f"Fetching premium for {symbol}")
            
            # Need to get instrument token first
            from src.data.instrument_mapper import InstrumentMapper
            mapper = InstrumentMapper()
            token = mapper.get_option_token(strike, option_type, expiry_date)
            
            if not token:
                logger.warning(f"Could not find token for {symbol}")
                return None
            
            # Fetch LTP from Angel One
            response = self.api.ltpData(
                exchange="NFO",  # Options are traded on NFO
                tradingsymbol=symbol,
                symboltoken=token
            )
            
            if response and response.get('status'):
                ltp = float(response['data']['ltp'])
                logger.info(f"Premium for {symbol}: ₹{ltp}")
                return ltp
            else:
                error_msg = response.get('message', 'Unknown error') if response else 'No response'
                logger.error(f"Failed to get premium for {symbol}: {error_msg}")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching option premium: {e}", exc_info=True)
            return None
    
    def get_atm_strike(self, spot_price, strike_interval=50):
        """
        Get At-The-Money strike price
        
        Args:
            spot_price: Current spot price of NIFTY
            strike_interval: Strike price interval (default 50)
        
        Returns:
            Nearest ATM strike price
        """
        return round(spot_price / strike_interval) * strike_interval
    
    def get_option_chain(self, spot_price, num_strikes=5):
        """
        Get option chain data for multiple strikes
        
        Args:
            spot_price: Current NIFTY spot price
            num_strikes: Number of strikes above and below ATM
        
        Returns:
            Dict with call and put premiums for each strike
        """
        try:
            atm_strike = self.get_atm_strike(spot_price)
            expiry = self.get_current_expiry()
            
            chain = {}
            strike_interval = 50
            
            for i in range(-num_strikes, num_strikes + 1):
                strike = atm_strike + (i * strike_interval)
                
                ce_premium = self.get_option_premium('CE', strike, expiry)
                pe_premium = self.get_option_premium('PE', strike, expiry)
                
                chain[strike] = {
                    'strike': strike,
                    'ce_premium': ce_premium,
                    'pe_premium': pe_premium,
                    'moneyness': 'ATM' if strike == atm_strike else ('ITM' if strike < spot_price else 'OTM')
                }
            
            return chain
            
        except Exception as e:
            logger.error(f"Error fetching option chain: {e}")
            return {}
    
    def calculate_implied_premium(self, spot_price, strike, option_type, moneyness_factor=0.006):
        """
        Fallback: Calculate estimated premium when real data unavailable
        
        This is a simplified Black-Scholes approximation
        Only use when API fails
        
        Args:
            spot_price: Current NIFTY spot price
            strike: Strike price
            option_type: 'CE' or 'PE'
            moneyness_factor: Base premium factor (default 0.6%)
        
        Returns:
            Estimated premium
        """
        # Calculate moneyness
        if option_type == 'CE':
            intrinsic = max(0, spot_price - strike)
        else:  # PE
            intrinsic = max(0, strike - spot_price)
        
        # Time value (simplified)
        time_value = spot_price * moneyness_factor
        
        # Total premium
        premium = intrinsic + time_value
        
        logger.debug(f"Calculated fallback premium for {strike}{option_type}: ₹{premium:.2f}")
        return premium
