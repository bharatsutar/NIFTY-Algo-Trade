"""
NIFTY Algo Trader - Streamlit Web Dashboard
Real-time trading performance dashboard

Run with:
    streamlit run web_dashboard/app.py
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
import subprocess

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import settings
from src.analytics.performance import PerformanceAnalyzer

# Page config
st.set_page_config(
    page_title="NIFTY Algo Trader Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main > div {padding-top: 2rem;}
    .stMetric {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
    }
    .stMetric label {color: white !important;}
    .stMetric .metric-value {color: white !important;}
    h1 {color: #2c3e50;}
</style>
""", unsafe_allow_html=True)

# Helper functions
@st.cache_data(ttl=10)
def get_bot_status():
    """Check if bot is running"""
    try:
        result = subprocess.run(['pgrep', '-f', 'main.py'], 
                              capture_output=True, timeout=5)
        return "🟢 Running" if result.returncode == 0 else "🔴 Stopped"
    except subprocess.TimeoutExpired:
        return "⚠️ Timeout checking status"
    except (OSError, Exception) as e:
        return "⚠️ Status unavailable"

@st.cache_data(ttl=30)
def load_trades():
    """Load trades from JSON with fallback handling"""
    # Ensure directory exists
    settings.create_directories()
    
    if not settings.TRADES_LOG.exists():
        return pd.DataFrame()
    
    try:
        with open(settings.TRADES_LOG, 'r') as f:
            trades = json.load(f)
        
        if not trades or not isinstance(trades, list):
            return pd.DataFrame()
        
        df = pd.DataFrame(trades)
        if 'entry_time' in df.columns:
            df['entry_time'] = pd.to_datetime(df['entry_time'])
        if 'exit_time' in df.columns:
            df['exit_time'] = pd.to_datetime(df['exit_time'])
        
        return df
    except json.JSONDecodeError:
        st.warning("⚠️ Trades file is corrupted. Backend may have issues.")
        return pd.DataFrame()
    except (IOError, OSError) as e:
        st.warning(f"⚠️ Could not read trades file: {e}")
        return pd.DataFrame()

def calculate_metrics(df):
    """Calculate trading metrics"""
    if df.empty:
        return {
            'total_trades': 0,
            'win_rate': 0,
            'total_pnl': 0,
            'profit_factor': 0
        }
    
    wins = df[df['pnl'] > 0]
    losses = df[df['pnl'] <= 0]
    
    total_wins = wins['pnl'].sum() if not wins.empty else 0
    total_losses = abs(losses['pnl'].sum()) if not losses.empty else 0
    
    # Calculate expectancy
    win_rate = (len(wins) / len(df)) if len(df) > 0 else 0
    avg_win = wins['pnl'].mean() if not wins.empty else 0
    avg_loss = losses['pnl'].mean() if not losses.empty else 0
    expectancy = (win_rate * avg_win) + ((1 - win_rate) * avg_loss)
    
    return {
        'total_trades': len(df),
        'winners': len(wins),
        'losers': len(losses),
        'win_rate': (len(wins) / len(df) * 100) if len(df) > 0 else 0,
        'total_pnl': df['pnl'].sum(),
        'profit_factor': (total_wins / total_losses) if total_losses > 0 else 0,
        'avg_win': avg_win,
        'avg_loss': avg_loss,
        'expectancy': expectancy,
        'largest_win': df['pnl'].max() if not df.empty else 0,
        'largest_loss': df['pnl'].min() if not df.empty else 0,
    }

def create_equity_curve(df):
    """Create equity curve"""
    if df.empty:
        return pd.DataFrame()
    
    df_sorted = df.sort_values('entry_time')
    df_sorted['cumulative_pnl'] = df_sorted['pnl'].cumsum()
    df_sorted['capital'] = 100000 + df_sorted['cumulative_pnl']
    
    return df_sorted[['entry_time', 'capital']]

@st.cache_data(ttl=60)
def load_backtest_results():
    """Load latest backtest results"""
    backtest_dir = Path("data/backtest_results")
    if not backtest_dir.exists():
        return None
    
    files = list(backtest_dir.glob("backtest_*.json"))
    if not files:
        return None
    
    # Get most recent
    latest = max(files, key=lambda x: x.stat().st_mtime)
    
    try:
        with open(latest, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        return None

def load_performance_report():
    """Load performance metrics using analyzer"""
    try:
        if not settings.TRADES_LOG.exists():
            return None
        analyzer = PerformanceAnalyzer(settings.TRADES_LOG)
        return analyzer.calculate_metrics()
    except (FileNotFoundError, ValueError, KeyError) as e:
        return None

# Sidebar
with st.sidebar:
    st.markdown("### 📊 NIFTY Algo Trader")
    st.markdown("Real-time Dashboard")
    st.markdown("---")
    
    # Bot status
    bot_status = get_bot_status()
    st.markdown(f"**Bot Status:** {bot_status}")
    
    st.markdown("---")
    
    # Time filter
    time_filter = st.selectbox(
        "📅 Time Period",
        ["Today", "This Week", "This Month", "All Time"]
    )
    
    st.markdown("---")
    
    # Refresh
    if st.button("🔄 Refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# Main content
st.title("📈 NIFTY Algo Trader Dashboard")
st.markdown("Real-time Performance Analytics")

# Load data
trades_df = load_trades()

# Filter by time
if not trades_df.empty and 'entry_time' in trades_df.columns:
    if time_filter == "Today":
        trades_df = trades_df[trades_df['entry_time'].dt.date == datetime.now().date()]
    elif time_filter == "This Week":
        week_ago = datetime.now() - timedelta(days=7)
        trades_df = trades_df[trades_df['entry_time'] >= week_ago]
    elif time_filter == "This Month":
        month_ago = datetime.now() - timedelta(days=30)
        trades_df = trades_df[trades_df['entry_time'] >= month_ago]

# Calculate metrics
metrics = calculate_metrics(trades_df)

st.markdown("---")

# Create tabs
tab1, tab2, tab3, tab4 = st.tabs(["📊 Overview", "📈 Performance", "🔬 Backtest", "⚙️ Settings"])

with tab1:
    st.header("Trading Overview")

with tab1:
    st.header("Trading Overview")
    
    # Top metrics
    if metrics['total_trades'] > 0:
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("📊 Total Trades", f"{metrics['total_trades']}", 
                     f"{metrics['winners']} wins")
        
        with col2:
            st.metric("🎯 Win Rate", f"{metrics['win_rate']:.1f}%",
                     f"+{metrics['win_rate']-50:.1f}%" if metrics['win_rate'] > 50 else f"{metrics['win_rate']-50:.1f}%")
        
        with col3:
            st.metric("💰 Total P&L", f"₹{metrics['total_pnl']:,.0f}",
                     f"{(metrics['total_pnl']/100000)*100:.1f}%")
        
        with col4:
            st.metric("📈 Profit Factor", f"{metrics['profit_factor']:.2f}",
                     "Good" if metrics['profit_factor'] > 1.5 else "Low")
        
        st.markdown("---")
        
        # Additional metrics row
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("💚 Average Win", f"₹{metrics['avg_win']:,.0f}")
        
        with col2:
            st.metric("❤️ Average Loss", f"₹{metrics['avg_loss']:,.0f}")
        
        with col3:
            st.metric("🎯 Expectancy", f"₹{metrics['expectancy']:,.0f}")
        
        with col4:
            st.metric("📊 Largest Win", f"₹{metrics['largest_win']:,.0f}")
        
        st.markdown("---")
        
        # Charts
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📈 Equity Curve")
            equity_data = create_equity_curve(trades_df)
            
            if not equity_data.empty:
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=equity_data['entry_time'],
                    y=equity_data['capital'],
                    mode='lines',
                    line=dict(color='#00c853', width=3),
                    fill='tozeroy',
                    fillcolor='rgba(0, 200, 83, 0.1)'
                ))
                fig.update_layout(height=350, margin=dict(l=0, r=0, t=0, b=0))
                st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("📊 Win/Loss Distribution")
            fig = go.Figure(data=[
                go.Bar(x=['Winners', 'Losers'],
                      y=[metrics['winners'], metrics['losers']],
                      marker_color=['#00c853', '#ff1744'])
            ])
            fig.update_layout(height=350, margin=dict(l=0, r=0, t=0, b=0))
            st.plotly_chart(fig, use_container_width=True)
        
        st.markdown("---")
        
        # Trade table
        st.subheader("📝 Recent Trades")
        
        if not trades_df.empty:
            display_cols = []
            for col in ['entry_time', 'type', 'strike', 'entry_premium', 'exit_premium', 'pnl', 'exit_reason']:
                if col in trades_df.columns:
                    display_cols.append(col)
            
            display_df = trades_df[display_cols].copy()
            display_df['entry_time'] = display_df['entry_time'].dt.strftime('%Y-%m-%d %H:%M')
            
            st.dataframe(display_df, use_container_width=True, height=300)
            
            # Download
            csv = display_df.to_csv(index=False)
            st.download_button(
                "📥 Download CSV",
                data=csv,
                file_name=f"trades_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv"
            )
    
    else:
        st.info("""
        📭 **No Trading Data Available**
        
        Start your bot to see results:
        ```bash
        python main.py --mode paper
        ```
        """)

with tab2:
    st.header("Performance Analytics")
    
    perf_metrics = load_performance_report()
    
    if perf_metrics and perf_metrics.get('total_trades', 0) > 0:
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📊 Trade Statistics")
            st.metric("Total Trades", perf_metrics['total_trades'])
            st.metric("Winners", f"{perf_metrics['winners']} ({perf_metrics['win_rate']:.1f}%)")
            st.metric("Losers", perf_metrics['losers'])
            st.metric("Max Consecutive Wins", perf_metrics.get('max_consecutive_wins', 0))
            st.metric("Max Consecutive Losses", perf_metrics.get('max_consecutive_losses', 0))
        
        with col2:
            st.subheader("💰 Financial Metrics")
            st.metric("Total P&L", f"₹{perf_metrics['total_pnl']:,.2f}")
            st.metric("Gross Profit", f"₹{perf_metrics['gross_profit']:,.2f}")
            st.metric("Gross Loss", f"₹{perf_metrics['gross_loss']:,.2f}")
            st.metric("Profit Factor", f"{perf_metrics['profit_factor']:.2f}")
            st.metric("Expectancy", f"₹{perf_metrics['expectancy']:,.2f}")
        
        st.markdown("---")
        
        # Risk metrics
        st.subheader("📉 Risk Analysis")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Max Drawdown", f"₹{perf_metrics['max_drawdown']:,.2f}")
        
        with col2:
            st.metric("Max DD %", f"{perf_metrics['max_drawdown_pct']:.2f}%")
        
        with col3:
            st.metric("Risk/Reward", f"1:{perf_metrics['risk_reward']:.2f}")
        
        st.markdown("---")
        
        # Exit reasons
        if perf_metrics.get('exit_reasons'):
            st.subheader("🚪 Exit Reasons Breakdown")
            
            exit_df = pd.DataFrame(list(perf_metrics['exit_reasons'].items()), 
                                  columns=['Reason', 'Count'])
            exit_df['Percentage'] = (exit_df['Count'] / exit_df['Count'].sum() * 100).round(1)
            
            fig = px.pie(exit_df, values='Count', names='Reason', 
                        title='Exit Reasons Distribution')
            st.plotly_chart(fig, use_container_width=True)
            
            st.dataframe(exit_df, use_container_width=True)
    
    else:
        st.info("No performance data available yet. Start trading to generate analytics.")

with tab3:
    st.header("Backtest Results")
    
    backtest_data = load_backtest_results()
    
    if backtest_data:
        st.success(f"✅ Backtest loaded successfully")
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Initial Capital", f"₹{backtest_data['initial_capital']:,.0f}")
        
        with col2:
            st.metric("Final Capital", f"₹{backtest_data['final_capital']:,.0f}")
        
        with col3:
            st.metric("Total Return", f"{backtest_data['total_return']:.2f}%")
        
        with col4:
            st.metric("Total Trades", backtest_data['total_trades'])
        
        st.markdown("---")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Performance Metrics")
            st.metric("Win Rate", f"{backtest_data['win_rate']:.1f}%")
            st.metric("Profit Factor", f"{backtest_data['profit_factor']:.2f}")
            st.metric("Average Win", f"₹{backtest_data['avg_win']:,.2f}")
            st.metric("Average Loss", f"₹{backtest_data['avg_loss']:,.2f}")
        
        with col2:
            st.subheader("Risk Metrics")
            st.metric("Largest Win", f"₹{backtest_data['largest_win']:,.2f}")
            st.metric("Largest Loss", f"₹{backtest_data['largest_loss']:,.2f}")
            st.metric("Max Drawdown", f"₹{backtest_data['max_drawdown']:,.2f}")
            st.metric("Max DD %", f"{backtest_data['max_drawdown_pct']:.2f}%")
        
        st.markdown("---")
        
        # Equity curve from backtest
        if backtest_data.get('equity_curve'):
            st.subheader("📈 Backtest Equity Curve")
            equity_df = pd.DataFrame(backtest_data['equity_curve'])
            equity_df['timestamp'] = pd.to_datetime(equity_df['timestamp'])
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=equity_df['timestamp'],
                y=equity_df['equity'],
                mode='lines',
                line=dict(color='#2196f3', width=2),
                fill='tozeroy',
                fillcolor='rgba(33, 150, 243, 0.1)'
            ))
            fig.update_layout(
                title='Capital Progression',
                xaxis_title='Time',
                yaxis_title='Capital (₹)',
                height=400
            )
            st.plotly_chart(fig, use_container_width=True)
    
    else:
        st.info("""
        📊 **No Backtest Results Available**
        
        Run a backtest to see historical performance:
        ```bash
        python main.py --backtest
        ```
        """)

with tab4:
    st.header("Settings & Configuration")
    
    st.subheader("📁 File Paths")
    st.code(f"Trades Log: {settings.TRADES_LOG}")
    st.code(f"Signals Log: {settings.SIGNALS_LOG}")
    st.code(f"Data Directory: {settings.DATA_DIR}")
    
    st.markdown("---")
    
    st.subheader("⚙️ Trading Configuration")
    col1, col2 = st.columns(2)
    
    with col1:
        st.info(f"**Capital:** ₹{settings.CAPITAL:,.0f}")
        st.info(f"**Mode:** {settings.MODE.upper()}")
        st.info(f"**Lot Size:** {settings.LOT_SIZE}")
    
    with col2:
        st.info(f"**Symbol:** {settings.SYMBOL}")
        st.info(f"**Exchange:** {settings.EXCHANGE}")
        st.info(f"**Risk/Trade:** {settings.RISK_PER_TRADE*100:.1f}%")
    
    st.markdown("---")
    
    st.subheader("🤖 Bot Control")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("▶️ Start Bot (Paper)", use_container_width=True):
            st.info("Starting bot in paper mode...")
            st.code("python main.py --mode paper")
    
    with col2:
        if st.button("📊 Generate Report", use_container_width=True):
            st.info("Generating performance report...")
            st.code("python main.py --report")
    
    with col3:
        if st.button("🔬 Run Backtest", use_container_width=True):
            st.info("Running backtest...")
            st.code("python main.py --backtest")

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #95a5a6;'>
    NIFTY Algo Trader v1.0 | Built with Streamlit
</div>
""", unsafe_allow_html=True)