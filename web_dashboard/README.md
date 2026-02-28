# 📊 NIFTY Algo Trader - Web Dashboard

Interactive web dashboard for monitoring and analyzing your NIFTY option trading bot performance.

## 🚀 Features

### 📈 Overview Tab
- **Real-time Metrics**: Total trades, win rate, P&L, profit factor
- **Performance Stats**: Average win/loss, expectancy, largest trades
- **Live Charts**: Equity curve and win/loss distribution
- **Trade History**: Detailed table with downloadable CSV

### 📊 Performance Tab
- **Comprehensive Analytics**: All metrics from PerformanceAnalyzer
- **Trade Statistics**: Consecutive wins/losses, exit reason breakdown
- **Financial Metrics**: Gross profit/loss, profit factor, expectancy
- **Risk Analysis**: Max drawdown, risk/reward ratios
- **Visual Reports**: Interactive pie charts for exit reasons

### 🔬 Backtest Tab
- **Historical Performance**: View backtest results
- **Capital Progression**: Interactive equity curve
- **Detailed Metrics**: Win rate, profit factor, drawdown
- **Risk Assessment**: Largest wins/losses, max drawdown %

### ⚙️ Settings Tab
- **Configuration Details**: View current bot settings
- **File Paths**: Access logs and data directories
- **Bot Controls**: Quick commands for common operations

## 📋 Prerequisites

```bash
# Install dashboard dependencies
pip install streamlit>=1.28.0 plotly>=5.17.0
```

Or install all requirements:
```bash
pip install -r requirements.txt
```

## 🎯 Quick Start

### 1. Start the Dashboard

**Windows (PowerShell):**
```powershell
streamlit run web_dashboard\app.py
```

**Linux/Mac:**
```bash
streamlit run web_dashboard/app.py
```

### 2. Access in Browser

The dashboard will automatically open at:
```
http://localhost:8501
```

## 📊 Using the Dashboard

### Sidebar Controls

**📅 Time Period Filter**
- Today
- This Week
- This Month
- All Time

**🔄 Refresh Button**
- Reload latest data
- Updates every 10-30 seconds automatically

**🤖 Bot Status**
- Shows if bot is running (green) or stopped (red)

### Navigation Tabs

#### Overview Tab
View real-time trading metrics and charts. Download trade history as CSV.

#### Performance Tab
Deep dive into performance analytics with:
- Win/loss statistics
- Profit/loss metrics
- Risk analysis
- Exit reason breakdown

#### Backtest Tab
Review historical backtest results:
- Capital progression
- Performance vs risk metrics
- Trade distribution

#### Settings Tab
View configuration and quick access to bot commands.

## 🎨 Customization

### Custom CSS Styling

The dashboard uses custom CSS for enhanced visuals. Modify in `app.py`:

```python
st.markdown("""
<style>
    /* Your custom styles here */
</style>
""", unsafe_allow_html=True)
```

### Cache Settings

Adjust data refresh rates by modifying `@st.cache_data(ttl=X)` decorators:

```python
@st.cache_data(ttl=10)  # Cache for 10 seconds
def get_bot_status():
    ...
```

## 📁 Data Sources

The dashboard reads from:

- **Trades**: `logs/trades/trades.json`
- **Backtests**: `data/backtest_results/*.json`
- **Settings**: `config/settings.py`

## 🔧 Troubleshooting

### Dashboard Won't Start

```bash
# Check if streamlit is installed
pip show streamlit

# Reinstall if needed
pip install --upgrade streamlit
```

### No Data Showing

1. Ensure the bot has run and generated trades
2. Check that `logs/trades/trades.json` exists
3. Verify file paths in `config/settings.py`

### Import Errors

```bash
# Install missing dependencies
pip install -r requirements.txt
```

### Port Already in Use

```bash
# Use a different port
streamlit run web_dashboard/app.py --server.port 8502
```

## 🌐 Deployment Options

### Local Network Access

```bash
streamlit run web_dashboard/app.py --server.address 0.0.0.0
```

Access from other devices: `http://<your-ip>:8501`

### Streamlit Cloud (Free)

1. Push code to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Deploy your repository
4. Add secrets for API keys

### Docker Deployment

```dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8501
CMD ["streamlit", "run", "web_dashboard/app.py"]
```

## 📝 Features Roadmap

- [ ] Live trade notifications
- [ ] Strategy parameter adjustment
- [ ] Multi-strategy comparison
- [ ] Real-time option chain viewer
- [ ] WebSocket for live updates
- [ ] Mobile-responsive design
- [ ] Dark/light theme toggle

## 🤝 Support

For issues or questions:
1. Check the main project README
2. Review logs in `logs/errors/`
3. Verify configuration in `config/settings.py`

## 📄 License

Same as main project license.
