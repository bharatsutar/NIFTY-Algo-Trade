"""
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
        self.refresh_token = None
        self.totp_secret = settings.ANGEL_TOTP_SECRET
        self.login_time = None
        self.login()
    
    def login(self):
        """Login to Angel One API with TOTP"""
        try:
            # Generate fresh TOTP (never cache it)
            totp = pyotp.TOTP(self.totp_secret).now()
            
            # Generate session
            data = self.api.generateSession(
                settings.ANGEL_CLIENT_ID,
                settings.ANGEL_PASSWORD,
                totp
            )
            
            if data['status']:
                self.access_token = data['data']['jwtToken']
                self.refresh_token = data['data']['refreshToken']
                self.login_time = datetime.now()
                logger.info("✅ Logged in to Angel One successfully")
                return True
            else:
                logger.error(f"❌ Login failed: {data['message']}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Login error: {str(e)}")
            return False
    
    def refresh_session(self):
        """Refresh session if expired"""
        try:
            if not self.refresh_token:
                logger.warning("No refresh token available, performing full login")
                return self.login()
            
            logger.info("Refreshing session token...")
            response = self.api.renewAccessToken(
                settings.ANGEL_CLIENT_ID,
                self.refresh_token
            )
            
            if response and response.get('status'):
                self.access_token = response['data']['jwtToken']
                self.login_time = datetime.now()
                logger.info("✅ Session refreshed successfully")
                return True
            else:
                logger.warning("Session refresh failed, logging in again")
                return self.login()
                
        except Exception as e:
            logger.error(f"Error refreshing session: {e}")
            return self.login()
    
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
            else:
                logger.error(f"Error fetching LTP: {ltp_data['message']}")
                # Try session refresh if auth error
                if "auth" in str(ltp_data.get('message', '')).lower():
                    logger.info("Auth error detected, refreshing session...")
                    if self.refresh_session():
                        return self.get_ltp()  # Retry
                return None
                
        except Exception as e:
            logger.error(f"Error in get_ltp: {str(e)}")
            # Retry once with session refresh
            if "auth" in str(e).lower():
                if self.refresh_session():
                    try:
                        ltp_data = self.api.ltpData(
                            settings.EXCHANGE,
                            settings.SYMBOL,
                            settings.INSTRUMENT_TOKEN
                        )
                        if ltp_data['status']:
                            return float(ltp_data['data']['ltp'])
                    except:
                        pass
            return None
    
    def get_historical_data(self, interval="FIFTEEN_MINUTE", days=5):
        """
        Fetch historical candlestick data
        
        Args:
            interval: Candle interval (FIFTEEN_MINUTE, ONE_HOUR, ONE_DAY, etc.)
            days: Number of days of history to fetch
        
        Returns:
            DataFrame with OHLCV data
        """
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
                
                logger.info(f"✅ Fetched {len(df)} candles for {settings.SYMBOL}")
                return df
            else:
                error_msg = data.get('message', 'Unknown error')
                logger.error(f"Error fetching historical data: {error_msg}")
                # Try session refresh if auth error
                if "auth" in str(error_msg).lower():
                    logger.info("Auth error detected, refreshing session...")
                    if self.refresh_session():
                        return self.get_historical_data(interval, days)  # Retry once
                return None
                
        except Exception as e:
            logger.error(f"Error in get_historical_data: {str(e)}")
            # Retry once with session refresh
            if "auth" in str(e).lower():
                if self.refresh_session():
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
                    except:
                        pass
            return None
    
    def close(self):
        """Close API connection"""
        try:
            self.api.terminateSession(settings.ANGEL_CLIENT_ID)
            logger.info("✅ API session terminated")
        except Exception as e:
            logger.error(f"Error closing API: {str(e)}")