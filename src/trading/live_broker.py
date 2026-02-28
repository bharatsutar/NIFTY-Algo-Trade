"""
Live Trading Broker
Executes REAL trades via Angel One API

⚠️ WARNING: This module places REAL orders with REAL money!
Only use after thorough testing in paper trading mode.
"""
import logging
from datetime import datetime
from config.settings import settings
from src.data.instrument_mapper import InstrumentMapper
from src.data.option_chain import OptionChainFetcher

logger = logging.getLogger(__name__)


class LiveBroker:
    """
    Execute real trades via Angel One
    
    ⚠️ DANGER: Places REAL orders with REAL money
    """
    
    def __init__(self, data_fetcher):
        """
        Initialize live broker
        
        Args:
            data_fetcher: DataFetcher instance with authenticated API
        """
        self.api = data_fetcher.api
        self.data_fetcher = data_fetcher
        self.mapper = InstrumentMapper()
        self.option_chain = OptionChainFetcher(data_fetcher)
        
        self.positions = []
        self.orders = []
        self.capital = self.get_account_balance()
        self.max_risk_per_trade = self.capital * 0.02  # 2% max risk
        
        logger.warning("🚨 LIVE BROKER INITIALIZED - REAL MONEY MODE 🚨")
        logger.warning(f"💰 Available Capital: ₹{self.capital:,.2f}")
        logger.warning(f"⚠️ Max Risk Per Trade: ₹{self.max_risk_per_trade:,.2f}")
    
    def get_account_balance(self):
        """
        Fetch current account balance from broker
        
        Returns:
            Available margin/balance
        """
        try:
            response = self.api.rmsLimit()
            
            if response and response.get('status'):
                # Extract available margin
                data = response.get('data', {})
                available = float(data.get('availablecash', 0))
                logger.info(f"Account Balance: ₹{available:,.2f}")
                return available
            else:
                logger.error(f"Failed to get account balance: {response}")
                return 0
                
        except Exception as e:
            logger.error(f"Error fetching account balance: {e}")
            return 0
    
    def buy_option(self, option_type, strike, quantity, spot_price):
        """
        Place REAL BUY order for option
        
        ⚠️ WARNING: This executes a REAL order!
        
        Args:
            option_type: 'CE' or 'PE'
            strike: Strike price
            quantity: Number of lots
            spot_price: Current NIFTY spot price
        
        Returns:
            Position dict or None if failed
        """
        try:
            # Get current market premium first
            expiry = self.option_chain.get_current_expiry()
            current_premium = self.option_chain.get_option_premium(option_type, strike, expiry)
            
            if not current_premium or current_premium <= 0:
                logger.error(f"Could not fetch valid premium for {strike}{option_type}")
                return None
            
            # Calculate order cost
            order_quantity = quantity * settings.LOT_SIZE
            total_cost = current_premium * order_quantity
            
            # Get refreshed account balance
            available_capital = self.get_account_balance()
            
            # VALIDATION CHECKS
            if total_cost > available_capital:
                logger.error(f"❌ INSUFFICIENT CAPITAL: Need ₹{total_cost:,.2f}, Have ₹{available_capital:,.2f}")
                return None
            
            # Check risk per trade (max 2%)
            if (current_premium * order_quantity) > self.max_risk_per_trade:
                logger.warning(f"⚠️ Position size exceeds risk limit")
                logger.warning(f"   Risk per trade: ₹{self.max_risk_per_trade:,.2f}")
                logger.warning(f"   Position cost: ₹{total_cost:,.2f}")
                return None
            
            # Check max open positions (limit to 3)
            open_positions = [p for p in self.positions if p['status'] == 'OPEN']
            if len(open_positions) >= 3:
                logger.error(f"❌ Maximum open positions (3) reached")
                return None
            
            # Get instrument token
            token = self.mapper.get_option_token(strike, option_type, expiry)
            
            if not token:
                logger.error(f"Could not get instrument token for {strike}{option_type}")
                return None
            
            # Construct symbol
            expiry_short = expiry[:7]
            symbol = f"NIFTY{expiry_short}{int(strike)}{option_type}"
            
            # Prepare order parameters
            order_params = {
                "variety": "NORMAL",
                "tradingsymbol": symbol,
                "symboltoken": token,
                "transactiontype": "BUY",
                "exchange": "NFO",
                "ordertype": "MARKET",
                "producttype": "INTRADAY",
                "duration": "DAY",
                "quantity": str(order_quantity)
            }
            
            # LOG WARNING BEFORE PLACING ORDER
            logger.warning("=" * 70)
            logger.warning("🚨 PLACING REAL ORDER 🚨")
            logger.warning(f"Symbol: {symbol}")
            logger.warning(f"Type: {option_type}")
            logger.warning(f"Strike: {strike}")
            logger.warning(f"Quantity: {order_quantity} ({quantity} lots)")
            logger.warning(f"Premium: ₹{current_premium:.2f}")
            logger.warning(f"Total Cost: ₹{total_cost:,.2f}")
            logger.warning(f"Available Capital: ₹{available_capital:,.2f}")
            logger.warning("=" * 70)
            
            # PLACE THE ORDER
            response = self.api.placeOrder(order_params)
            
            if response and response.get('status'):
                order_id = response['data']['orderid']
                logger.info(f"✅ ORDER PLACED SUCCESSFULLY - Order ID: {order_id}")
                
                # Wait briefly and fetch order details
                order_details = self._get_order_details(order_id)
                
                position = {
                    'order_id': order_id,
                    'symbol': symbol,
                    'token': token,
                    'type': option_type,
                    'strike': strike,
                    'quantity': quantity,
                    'lot_size': settings.LOT_SIZE,
                    'total_quantity': order_quantity,
                    'entry_time': datetime.now(),
                    'entry_price': order_details.get('averageprice', current_premium) if order_details else current_premium,
                    'status': 'OPEN',
                    'expiry': expiry
                }
                
                self.positions.append(position)
                self.orders.append({'order_id': order_id, 'type': 'BUY', 'details': order_params})
                
                return position
                
            else:
                error_msg = response.get('message', 'Unknown error') if response else 'No response'
                logger.error(f"❌ ORDER FAILED: {error_msg}")
                return None
                
        except Exception as e:
            logger.error(f"❌ ERROR PLACING ORDER: {e}", exc_info=True)
            return None
    
    def sell_option(self, position, reason="TARGET"):
        """
        Place REAL SELL order to close position
        
        ⚠️ WARNING: This executes a REAL order!
        
        Args:
            position: Position dict from buy_option
            reason: Exit reason (TARGET, STOP_LOSS, EOD, etc.)
        
        Returns:
            True if successful, False otherwise
        """
        try:
            order_params = {
                "variety": "NORMAL",
                "tradingsymbol": position['symbol'],
                "symboltoken": position['token'],
                "transactiontype": "SELL",
                "exchange": "NFO",
                "ordertype": "MARKET",
                "producttype": "INTRADAY",
                "duration": "DAY",
                "quantity": str(position['total_quantity'])
            }
            
            # LOG WARNING
            logger.warning("=" * 70)
            logger.warning("🚨 CLOSING POSITION 🚨")
            logger.warning(f"Symbol: {position['symbol']}")
            logger.warning(f"Quantity: {position['total_quantity']}")
            logger.warning(f"Entry Price: ₹{position.get('entry_price', 0):.2f}")
            logger.warning(f"Reason: {reason}")
            logger.warning("=" * 70)
            
            # PLACE SELL ORDER with timeout handling
            response = self.api.placeOrder(order_params)
            
            if response and response.get('status'):
                order_id = response['data']['orderid']
                logger.info(f"✅ POSITION CLOSED - Order ID: {order_id}")
                
                # Update position
                position['exit_time'] = datetime.now()
                position['exit_reason'] = reason
                position['exit_order_id'] = order_id
                position['status'] = 'CLOSED'
                
                # Get exit price with retry logic
                for attempt in range(3):
                    try:
                        order_details = self._get_order_details(order_id)
                        if order_details:
                            position['exit_price'] = float(order_details.get('averageprice', 0))
                            break
                    except:
                        if attempt < 2:
                            import time
                            time.sleep(1)
                
                # Calculate P&L if we have both prices
                if position.get('entry_price') and position.get('exit_price'):
                    pnl_per_unit = position['exit_price'] - position['entry_price']
                    position['pnl'] = pnl_per_unit * position['total_quantity']
                    logger.info(f"P&L: ₹{position['pnl']:,.2f}")
                
                self.orders.append({'order_id': order_id, 'type': 'SELL', 'details': order_params})
                
                return True
                
            else:
                error_msg = response.get('message', 'Unknown error') if response else 'No response'
                logger.error(f"❌ EXIT ORDER FAILED: {error_msg}")
                
                # Attempt retry for certain error types
                if "busy" in str(error_msg).lower() or "timeout" in str(error_msg).lower():
                    logger.warning("Retrying exit order...")
                    import time
                    time.sleep(2)
                    return self.sell_option(position, reason)  # Recursive retry
                
                return False
                
        except Exception as e:
            logger.error(f"❌ ERROR CLOSING POSITION: {e}", exc_info=True)
            return False
    
    def _get_order_details(self, order_id):
        """
        Fetch order details by order ID
        
        Args:
            order_id: Order ID from placeOrder response
        
        Returns:
            Order details dict or None
        """
        try:
            import time
            time.sleep(1)  # Wait for order to be processed
            
            response = self.api.orderBook()
            
            if response and response.get('status'):
                orders = response.get('data', [])
                
                for order in orders:
                    if order.get('orderid') == order_id:
                        return order
                
                logger.warning(f"Order {order_id} not found in order book")
                return None
            else:
                logger.error(f"Failed to fetch order book: {response}")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching order details: {e}")
            return None
    
    def get_position_pnl(self, position):
        """
        Get current P&L for an open position
        
        Args:
            position: Position dict
        
        Returns:
            Current P&L (float)
        """
        try:
            # Get current market price
            current_premium = self.option_chain.get_option_premium(
                position['type'],
                position['strike'],
                position['expiry']
            )
            
            if current_premium and position.get('entry_price'):
                pnl_per_unit = current_premium - position['entry_price']
                total_pnl = pnl_per_unit * position['total_quantity']
                return total_pnl
            
            return 0
            
        except Exception as e:
            logger.error(f"Error calculating P&L: {e}")
            return 0
    
    def get_all_positions(self):
        """
        Fetch all positions from broker
        
        Returns:
            List of position dicts
        """
        try:
            response = self.api.position()
            
            if response and response.get('status'):
                positions = response.get('data', [])
                logger.info(f"Fetched {len(positions)} positions from broker")
                return positions
            else:
                logger.error(f"Failed to fetch positions: {response}")
                return []
                
        except Exception as e:
            logger.error(f"Error fetching positions: {e}")
            return []
    
    def close_all_positions(self, reason="MANUAL"):
        """
        Emergency: Close all open positions
        
        Args:
            reason: Reason for closing all positions
        """
        logger.warning(f"🚨 CLOSING ALL POSITIONS - Reason: {reason} 🚨")
        
        open_positions = [p for p in self.positions if p['status'] == 'OPEN']
        
        for position in open_positions:
            self.sell_option(position, reason=reason)
        
        logger.info(f"Closed {len(open_positions)} positions")
    
    def cancel_order(self, order_id):
        """
        Cancel a pending order
        
        Args:
            order_id: Order ID to cancel
        
        Returns:
            True if successful
        """
        try:
            response = self.api.cancelOrder(order_id, "NORMAL")
            
            if response and response.get('status'):
                logger.info(f"✅ Order {order_id} cancelled")
                return True
            else:
                logger.error(f"Failed to cancel order: {response}")
                return False
                
        except Exception as e:
            logger.error(f"Error cancelling order: {e}")
            return False
    
    def get_order_history(self):
        """
        Get all orders placed in this session
        
        Returns:
            List of order dicts
        """
        return self.orders
    
    def get_open_positions(self):
        """
        Get only open positions
        
        Returns:
            List of open position dicts
        """
        return [p for p in self.positions if p['status'] == 'OPEN']
