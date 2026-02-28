# SETUP GUIDE - NIFTY Algo Trader

## Complete Installation in 5 Minutes

### Step 1: Extract Project

```bash
# If you have the .tar.gz file
tar -xzf nifty-algo-trader.tar.gz
cd nifty-algo-trader

# OR if you cloned from GitHub
cd nifty-algo-trader
```

### Step 2: Create Virtual Environment

```bash
python -m venv venv

# Activate (Mac/Linux)
source venv/bin/activate

# Activate (Windows)
venv\Scripts\activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Credentials

```bash
# Copy template
cp .env.example .env

# Edit file
nano .env  # or use any text editor
```

Add your Angel One credentials:
```
ANGEL_API_KEY=your_api_key_here
ANGEL_CLIENT_ID=your_client_id_here
ANGEL_PASSWORD=your_password_here
ANGEL_TOTP_SECRET=your_totp_secret_here
```

### Step 5: Test Setup

```bash
python -c "from config.settings import settings; settings.validate()"
```

Should print: `True`

### Step 6: Run Bot

```bash
python main.py --mode paper
```

You're now running! 🎉

## Getting Angel One API Credentials

1. Open Angel One account
2. Go to https://smartapi.angelbroking.com
3. Register for API access
4. Get:
   - API Key
   - Client ID (your Angel One client code)
   - Password (your trading password)
   - TOTP Secret (for 2FA)

## Troubleshooting

**Issue: Module not found**
```bash
pip install -r requirements.txt
```

**Issue: Can't connect to Angel One**
- Verify credentials in `.env`
- Check TOTP secret is correct
- Ensure API access is approved

**Issue: No trades**
- Market must be open (9:15 AM - 3:30 PM)
- Trading window: 10:00 AM - 1:30 PM
- Market must be trending (not choppy)

## Next Steps

1. Let it run during market hours
2. Check `logs/bot.log` for activity
3. Review `logs/trades/trades.json` for results
4. Paper trade for 4 months
5. Analyze performance
6. Optimize if needed
7. Go live only after validation

Happy Trading! 🚀
