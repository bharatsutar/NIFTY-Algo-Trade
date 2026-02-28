"""
Institutional Flow Suite — Technical Indicators
Translates Pine Script logic to Python/pandas:
  - Session Volume Profile (POC / VAH / VAL) with range-expand rebuild
  - VWAP + SD1 / SD2 bands (daily anchor)
  - Buy / Sell volume split from 1-minute LTF data
  - Delta, Session CVD, Relative Volume
  - Absorption & Fake-Move detection (Z-score based)
  - CVD Divergence with direction gate (Fix #2)
"""

import numpy as np
import pandas as pd
import logging

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
#  HELPER UTILITIES
# ══════════════════════════════════════════════════════════════════════════════

def z_score(series: pd.Series, length: int) -> pd.Series:
    """Rolling Z-score: (x - mean) / std"""
    m = series.rolling(length).mean()
    s = series.rolling(length).std()
    return (series - m) / s.replace(0, np.nan)


def relative_volume(series: pd.Series, length: int) -> pd.Series:
    """RVOL: current bar / rolling SMA  (1.0 = average, 2.0 = twice average)"""
    avg = series.rolling(length).mean()
    return series / avg.replace(0, np.nan)


# ══════════════════════════════════════════════════════════════════════════════
#  VWAP + STANDARD DEVIATION BANDS  (anchored to daily session)
# ══════════════════════════════════════════════════════════════════════════════

def calculate_vwap_bands(df: pd.DataFrame) -> pd.DataFrame:
    """
    Daily-anchored VWAP with +/-1SD and +/-2SD bands.
    Resets at the start of each trading day.

    Requires columns: timestamp, high, low, close, volume
    Adds   columns : vwap, vwap_sd1u, vwap_sd1l, vwap_sd2u, vwap_sd2l
    """
    df = df.copy()
    df['_date'] = df['timestamp'].dt.date
    df['_tp']   = (df['high'] + df['low'] + df['close']) / 3

    def _daily_vwap(g):
        cum_tpv  = (g['_tp'] * g['volume']).cumsum()
        cum_vol  = g['volume'].cumsum()
        vwap     = cum_tpv / cum_vol
        cum_tp2v = ((g['_tp'] ** 2) * g['volume']).cumsum()
        variance = (cum_tp2v / cum_vol) - vwap ** 2
        sd       = np.sqrt(variance.clip(lower=0))
        return pd.DataFrame({
            'vwap':       vwap,
            'vwap_sd1u':  vwap + 1 * sd,
            'vwap_sd1l':  vwap - 1 * sd,
            'vwap_sd2u':  vwap + 2 * sd,
            'vwap_sd2l':  vwap - 2 * sd,
        }, index=g.index)

    bands = df.groupby('_date', group_keys=False).apply(_daily_vwap)
    df = pd.concat([df, bands], axis=1)
    df.drop(columns=['_date', '_tp'], inplace=True)
    return df


# ══════════════════════════════════════════════════════════════════════════════
#  BUY / SELL VOLUME SPLIT  (from 1-minute LTF data)
# ══════════════════════════════════════════════════════════════════════════════

def aggregate_buy_sell_from_ltf(df_1m: pd.DataFrame,
                                 df_htf: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate 1-minute buy/sell volume into the higher timeframe bars.
    Doji bars split 50/50 (Pine Script fix #6 equivalent).

    df_1m  : 1-minute OHLCV — columns: timestamp, open, close, volume
    df_htf : higher-TF OHLCV — columns: timestamp (bar open time), ...

    Adds columns: buy_vol, sell_vol, delta, cvd_session
    """
    df_1m  = df_1m.copy().sort_values('timestamp').reset_index(drop=True)
    df_htf = df_htf.copy().sort_values('timestamp').reset_index(drop=True)

    # Doji bars split 50/50
    df_1m['_buy'] = np.where(
        df_1m['close'] > df_1m['open'],  df_1m['volume'],
        np.where(df_1m['close'] == df_1m['open'], df_1m['volume'] * 0.5, 0.0)
    )
    df_1m['_sell'] = np.where(
        df_1m['close'] < df_1m['open'],  df_1m['volume'],
        np.where(df_1m['close'] == df_1m['open'], df_1m['volume'] * 0.5, 0.0)
    )

    # Map each 1m bar into its HTF bucket via merge_asof
    df_1m_sorted  = df_1m.sort_values('timestamp')
    df_htf_sorted = df_htf[['timestamp']].sort_values('timestamp')

    merged = pd.merge_asof(
        df_1m_sorted[['timestamp', '_buy', '_sell']],
        df_htf_sorted.rename(columns={'timestamp': '_htf_ts'}),
        left_on='timestamp',
        right_on='_htf_ts',
        direction='backward'
    )

    agg = merged.groupby('_htf_ts').agg(
        buy_vol  = ('_buy',  'sum'),
        sell_vol = ('_sell', 'sum')
    ).reset_index().rename(columns={'_htf_ts': 'timestamp'})

    df_htf = df_htf.merge(agg, on='timestamp', how='left')
    df_htf['buy_vol']  = df_htf['buy_vol'].fillna(0)
    df_htf['sell_vol'] = df_htf['sell_vol'].fillna(0)

    # Fallback: approximate from bar colour if no 1m data matched
    no_data = (df_htf['buy_vol'] == 0) & (df_htf['sell_vol'] == 0)
    df_htf.loc[no_data & (df_htf['close'] >= df_htf['open']), 'buy_vol']  = \
        df_htf.loc[no_data & (df_htf['close'] >= df_htf['open']), 'volume']
    df_htf.loc[no_data & (df_htf['close'] <  df_htf['open']), 'sell_vol'] = \
        df_htf.loc[no_data & (df_htf['close'] <  df_htf['open']), 'volume']

    df_htf['delta'] = df_htf['buy_vol'] - df_htf['sell_vol']

    # Session CVD — resets daily
    df_htf['_date']       = df_htf['timestamp'].dt.date
    df_htf['cvd_session'] = df_htf.groupby('_date')['delta'].cumsum()
    df_htf.drop(columns=['_date'], inplace=True)

    return df_htf


# ══════════════════════════════════════════════════════════════════════════════
#  SESSION VOLUME PROFILE  (POC / VAH / VAL)
#  Full rebuild on range expansion — matches corrected Pine Script logic
# ══════════════════════════════════════════════════════════════════════════════

def _build_histogram(bar_lo: np.ndarray,
                     bar_hi: np.ndarray,
                     bar_vol: np.ndarray,
                     vp_lo: float,
                     vp_hi: float,
                     vp_bins: int) -> np.ndarray:
    """
    Distribute volume across bins using the full candle range.
    Identical logic to the corrected Pine Script VP block.
    """
    vols   = np.zeros(vp_bins)
    bin_sz = (vp_hi - vp_lo) / vp_bins
    if bin_sz <= 0:
        return vols

    for i in range(len(bar_lo)):
        b_lo = max(0, min(int(np.floor((bar_lo[i]  - vp_lo) / bin_sz)), vp_bins - 1))
        b_hi = max(0, min(int(np.floor((bar_hi[i]  - vp_lo) / bin_sz)), vp_bins - 1))
        n_b  = b_hi - b_lo + 1
        if n_b > 0:
            vols[b_lo: b_hi + 1] += bar_vol[i] / n_b

    return vols


def _value_area(vols: np.ndarray,
                poc_i: int,
                vp_bins: int,
                va_pct: float) -> tuple:
    """
    Expand from POC outward until va_pct% of volume is captured.
    Stops only when both array boundaries are reached (Fix #9).
    Returns (lo_i, hi_i) bin indices.
    """
    target = vols.sum() * (va_pct / 100.0)
    vasum  = vols[poc_i]
    lo_i   = poc_i
    hi_i   = poc_i

    for _ in range(vp_bins * 2):
        if vasum >= target:
            break
        if lo_i == 0 and hi_i == vp_bins - 1:
            break

        lo_add = vols[lo_i - 1] if lo_i > 0           else -1.0
        hi_add = vols[hi_i + 1] if hi_i < vp_bins - 1 else -1.0

        if lo_add < 0 and hi_add < 0:
            break
        elif lo_add < 0:
            hi_i  += 1;  vasum += hi_add
        elif hi_add < 0:
            lo_i  -= 1;  vasum += lo_add
        elif lo_add >= hi_add:
            lo_i  -= 1;  vasum += lo_add
        else:
            hi_i  += 1;  vasum += hi_add

    return lo_i, hi_i


def calculate_session_vp(df: pd.DataFrame,
                          vp_bins: int   = 24,
                          va_pct:  float = 70.0) -> pd.DataFrame:
    """
    Bar-by-bar session Volume Profile.
    Uses range-spread allocation + full rebuild when session range expands.

    Requires columns: timestamp, high, low, volume
    Adds    columns: vp_poc, vp_vah, vp_val
    """
    df = df.copy().sort_values('timestamp').reset_index(drop=True)

    poc_out = np.full(len(df), np.nan)
    vah_out = np.full(len(df), np.nan)
    val_out = np.full(len(df), np.nan)

    sess_lo   = None
    sess_hi   = None
    bars_lo   = []
    bars_hi   = []
    bars_vol  = []
    vols      = np.zeros(vp_bins)
    prev_lo   = None
    prev_hi   = None

    for i in range(len(df)):
        row  = df.iloc[i]
        date = row['timestamp'].date()

        is_new = (i == 0) or (df.iloc[i - 1]['timestamp'].date() != date)

        if is_new:
            sess_lo  = row['low']
            sess_hi  = row['high']
            bars_lo  = []
            bars_hi  = []
            bars_vol = []
            vols     = np.zeros(vp_bins)
            prev_lo  = sess_lo
            prev_hi  = sess_hi
        else:
            prev_lo  = sess_lo
            prev_hi  = sess_hi
            sess_lo  = min(sess_lo, row['low'])
            sess_hi  = max(sess_hi, row['high'])

        range_changed = (sess_lo != prev_lo) or (sess_hi != prev_hi)

        # Always store the current bar
        bars_lo.append(row['low'])
        bars_hi.append(row['high'])
        bars_vol.append(row['volume'])

        bin_sz = (sess_hi - sess_lo) / vp_bins if sess_hi > sess_lo else 0
        if bin_sz == 0:
            continue

        if range_changed:
            # Full rebuild — ensures accuracy after range expansion
            vols = _build_histogram(
                np.array(bars_lo), np.array(bars_hi),
                np.array(bars_vol), sess_lo, sess_hi, vp_bins
            )
        else:
            # Incremental — only add the current bar
            b_lo = max(0, min(int(np.floor((row['low']  - sess_lo) / bin_sz)), vp_bins - 1))
            b_hi = max(0, min(int(np.floor((row['high'] - sess_lo) / bin_sz)), vp_bins - 1))
            n_b  = b_hi - b_lo + 1
            if n_b > 0:
                vols[b_lo: b_hi + 1] += row['volume'] / n_b

        poc_i = int(np.argmax(vols))
        poc_p = sess_lo + (poc_i + 0.5) * bin_sz
        lo_i, hi_i = _value_area(vols, poc_i, vp_bins, va_pct)

        poc_out[i] = poc_p
        vah_out[i] = sess_lo + (hi_i + 1) * bin_sz
        val_out[i] = sess_lo + lo_i        * bin_sz

    df['vp_poc'] = poc_out
    df['vp_vah'] = vah_out
    df['vp_val'] = val_out
    return df


# ══════════════════════════════════════════════════════════════════════════════
#  PREVIOUS DAY STABLE LEVELS  (primary trade location reference)
# ══════════════════════════════════════════════════════════════════════════════

def add_previous_day_levels(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add previous day's final POC/VAH/VAL and PDH/PDL as stable columns.
    These are the primary reference levels — they do NOT move during the day.

    Adds columns: prev_poc, prev_vah, prev_val, pdh, pdl
    """
    df = df.copy()
    df['_date'] = df['timestamp'].dt.date

    eod = df.groupby('_date').last()[['vp_poc', 'vp_vah', 'vp_val']].shift(1)
    eod.columns = ['prev_poc', 'prev_vah', 'prev_val']

    hl = df.groupby('_date').agg(pdh=('high', 'max'), pdl=('low', 'min')).shift(1)

    df = df.join(eod, on='_date').join(hl, on='_date')
    df.drop(columns=['_date'], inplace=True)
    return df


# ══════════════════════════════════════════════════════════════════════════════
#  ABSORPTION & FAKE-MOVE DETECTION
# ══════════════════════════════════════════════════════════════════════════════

def detect_imbalances(df: pd.DataFrame,
                       z_len:    int   = 50,
                       abs_v_z:  float = 1.5,
                       abs_p_z:  float = 0.0,
                       fake_v_z: float = 0.0,
                       fake_p_z: float = 1.5) -> pd.DataFrame:
    """
    Absorption : high volume Z-score AND low price-range Z-score
                 = institutions hiding large orders
    Fake Move  : low  volume Z-score AND high price-range Z-score
                 = move has no institutional backing

    Adds columns: vol_z, price_z, is_abs, is_fake
    """
    df = df.copy()
    df['vol_z']   = z_score(df['volume'],           z_len)
    df['price_z'] = z_score(df['high'] - df['low'], z_len)
    df['is_abs']  = (df['vol_z'] > abs_v_z)  & (df['price_z'] < abs_p_z)
    df['is_fake'] = (df['vol_z'] < fake_v_z) & (df['price_z'] > fake_p_z)
    return df


# ══════════════════════════════════════════════════════════════════════════════
#  CVD DIVERGENCE  (with direction gate — Fix #2)
# ══════════════════════════════════════════════════════════════════════════════

def detect_cvd_divergence(df: pd.DataFrame,
                           look:     int = 10,
                           rel_len:  int = 20,
                           cooldown: int = 10) -> pd.DataFrame:
    """
    Bullish div : price at n-bar low  AND CVD rising   (hidden buying)
    Bearish div : price at n-bar high AND CVD falling  (hidden selling)
    Cooldown prevents consecutive signals on the same swing.

    Adds columns: bull_div, bear_div
    """
    df = df.copy()

    avg_vol      = df['volume'].rolling(rel_len).mean()
    pr_ll        = df['low']  < df['low'].shift(1).rolling(look).min()
    pr_hh        = df['high'] > df['high'].shift(1).rolling(look).max()
    cvd_rising   = df['cvd_session'] > df['cvd_session'].shift(1)
    cvd_falling  = df['cvd_session'] < df['cvd_session'].shift(1)

    cvd_noll = (df['cvd_session'] > df['cvd_session'].shift(1).rolling(look).min()) & cvd_rising
    cvd_nohh = (df['cvd_session'] < df['cvd_session'].shift(1).rolling(look).max()) & cvd_falling

    vol_ok       = df['volume'] >= avg_vol * 0.8
    bull_raw     = pr_ll & cvd_noll & vol_ok
    bear_raw     = pr_hh & cvd_nohh & vol_ok

    # Apply cooldown
    bull_div = [False] * len(df)
    bear_div = [False] * len(df)
    last_b   = -cooldown - 1
    last_br  = -cooldown - 1

    for i in range(len(df)):
        if bull_raw.iloc[i] and (i - last_b) > cooldown:
            bull_div[i] = True
            last_b = i
        if bear_raw.iloc[i] and (i - last_br) > cooldown:
            bear_div[i] = True
            last_br = i

    df['bull_div'] = bull_div
    df['bear_div'] = bear_div
    return df


# ══════════════════════════════════════════════════════════════════════════════
#  MASTER INDICATOR CALCULATION
# ══════════════════════════════════════════════════════════════════════════════

class Indicators:
    """Run all Institutional Flow Suite calculations on OHLCV data."""

    @staticmethod
    def calculate_all(df: pd.DataFrame,
                       df_1m:    pd.DataFrame = None,
                       vp_bins:  int   = 24,
                       va_pct:   float = 70.0,
                       rel_len:  int   = 20,
                       z_len:    int   = 50,
                       abs_v_z:  float = 1.5,
                       abs_p_z:  float = 0.0,
                       fake_v_z: float = 0.0,
                       fake_p_z: float = 1.5,
                       div_look: int   = 10,
                       div_cool: int   = 10) -> pd.DataFrame:
        """
        Full indicator pipeline.

        Parameters
        ----------
        df      : Higher timeframe OHLCV (15m recommended for Nifty/BankNifty)
        df_1m   : Optional 1-minute OHLCV for accurate buy/sell split

        Returns df with all institutional flow columns added.
        """
        df = df.copy().sort_values('timestamp').reset_index(drop=True)

        # 1 ── VWAP + SD bands
        logger.debug("Calculating VWAP bands...")
        df = calculate_vwap_bands(df)

        # 2 ── Buy/Sell delta + session CVD
        logger.debug("Calculating delta and session CVD...")
        if df_1m is not None and len(df_1m) > 0:
            df = aggregate_buy_sell_from_ltf(df_1m, df)
        else:
            # Fallback — bar colour approximation
            df['buy_vol']  = np.where(df['close'] >= df['open'], df['volume'], 0.0)
            df['sell_vol'] = np.where(df['close'] <  df['open'], df['volume'], 0.0)
            df['delta']    = df['buy_vol'] - df['sell_vol']
            df['_date']    = df['timestamp'].dt.date
            df['cvd_session'] = df.groupby('_date')['delta'].cumsum()
            df.drop(columns=['_date'], inplace=True)

        # 3 ── Relative Volume
        df['rvol'] = relative_volume(df['volume'], rel_len)

        # 4 ── Session Volume Profile
        logger.debug("Calculating session volume profile...")
        df = calculate_session_vp(df, vp_bins=vp_bins, va_pct=va_pct)

        # 5 ── Previous day stable reference levels
        df = add_previous_day_levels(df)

        # 6 ── Absorption & Fake Move
        df = detect_imbalances(df,
                                z_len    = z_len,
                                abs_v_z  = abs_v_z,
                                abs_p_z  = abs_p_z,
                                fake_v_z = fake_v_z,
                                fake_p_z = fake_p_z)

        # 7 ── CVD Divergence
        df = detect_cvd_divergence(df,
                                    look     = div_look,
                                    rel_len  = rel_len,
                                    cooldown = div_cool)

        # 8 ── Derived helpers
        df['above_vwap'] = df['close'] > df['vwap']
        df['bull']       = df['close'] >= df['open']
        df['atr14']      = Indicators._atr(df, 14)

        # Drop rows where core indicators are not yet ready
        df = df.dropna(subset=['vwap', 'rvol', 'vp_poc']).reset_index(drop=True)

        logger.debug(f"Indicators calculated. {len(df)} bars available.")
        return df

    @staticmethod
    def _atr(df: pd.DataFrame, period: int) -> pd.Series:
        """Average True Range"""
        hl = df['high'] - df['low']
        hc = (df['high'] - df['close'].shift(1)).abs()
        lc = (df['low']  - df['close'].shift(1)).abs()
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        return tr.rolling(period).mean()
