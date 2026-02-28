"""
Institutional Flow Suite Strategy — Simplified 3-Layer System
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SIGNAL ENTRY — 3 Hard Gates (ALL must pass):
  Gate 1 — VP Location  : Price at POC / VAH / VAL     → WHERE
  Gate 2 — VWAP Side    : Strictly above/below VWAP     → DIRECTION
  Gate 3 — Volume NOW   : RVOL > threshold + delta      → WHEN

POSITION SIZING — Bonus Multipliers (independent of entry):
  +25%  if Absorption bar present   (institutions quietly loading)
  +25%  if CVD Divergence present   (hidden buying/selling)
  Base  = 75% of max size when no bonus flags
  Max   = 125% of base when both flags present

  This way a clean 3-layer signal always fires.
  Bonus flags make you size up, not block entry.

AUXILIARY ALERTS (logged but never block signal):
  - Fake move detected   → caution, reduce conviction
  - Absorption only      → watch for follow-through
  - Divergence only      → watch for follow-through
"""

import logging
import numpy as np
import pandas as pd
from config.strategy_params import params

logger = logging.getLogger(__name__)


class InstitutionalFlowStrategy:
    """
    Institutional Flow Suite — 3-Layer Signal System
    Designed for Nifty 50 Futures (NIFTY1!) and BankNifty Futures (BANKNIFTY1!)
    Primary timeframe: 15m | Entry confirmation: 5m
    """

    def __init__(self):
        self.name = "Institutional Flow Suite — VP + VWAP + Volume"

    # ══════════════════════════════════════════════════════════════════════════
    #  GATE 1 — WHERE : Is price at a key Volume Profile level?
    # ══════════════════════════════════════════════════════════════════════════

    def check_vp_location(self, row: pd.Series) -> dict:
        """
        Check whether price is within proximity of POC, VAH, or VAL.

        Uses PREVIOUS DAY levels (fixed, stable) as primary reference.
        These never move during the session — ideal for pre-planned trades.
        Falls back to today's session levels only if prev-day not available.

        Proximity = within VP_PROXIMITY_ATR_MULT × ATR14

        Returns
        -------
        at_support    : bool  — near VAL or below POC
        at_resistance : bool  — near VAH or above POC
        nearest_level : str   — 'POC' / 'VAH' / 'VAL' / 'NONE'
        poc / vah / val: float — level prices used
        """
        atr  = row.get('atr14', 0)
        prox = atr * params.VP_PROXIMITY_ATR_MULT

        # Primary: previous day stable levels
        poc = row.get('prev_poc', np.nan)
        vah = row.get('prev_vah', np.nan)
        val = row.get('prev_val', np.nan)

        # Fallback: today's developing session VP
        if np.isnan(poc):
            poc = row.get('vp_poc', np.nan)
            vah = row.get('vp_vah', np.nan)
            val = row.get('vp_val', np.nan)

        close = row['close']

        if np.isnan(poc) or atr == 0:
            return {
                'at_support': False, 'at_resistance': False,
                'nearest_level': 'NONE',
                'poc': np.nan, 'vah': np.nan, 'val': np.nan
            }

        near_poc = abs(close - poc) < prox
        near_vah = abs(close - vah) < prox
        near_val = abs(close - val) < prox

        at_support    = near_val or (near_poc and close < poc)
        at_resistance = near_vah or (near_poc and close > poc)

        distances     = {'POC': abs(close - poc),
                         'VAH': abs(close - vah),
                         'VAL': abs(close - val)}
        nearest       = min(distances, key=distances.get)

        return {
            'at_support':    at_support,
            'at_resistance': at_resistance,
            'nearest_level': nearest,
            'poc': poc, 'vah': vah, 'val': val
        }

    # ══════════════════════════════════════════════════════════════════════════
    #  GATE 2 — DIRECTION : Which side of VWAP is price on?
    # ══════════════════════════════════════════════════════════════════════════

    def check_vwap_direction(self, row: pd.Series) -> dict:
        """
        VWAP = institutional benchmark price for the session.
        Strictly above → bullish institutional bias.
        Strictly below → bearish institutional bias.

        No fallback to SD bands — strict gate only.

        Returns
        -------
        above_vwap : bool
        vwap       : float
        """
        return {
            'above_vwap': bool(row.get('above_vwap', False)),
            'vwap':       row.get('vwap',      np.nan),
            'sd1u':       row.get('vwap_sd1u', np.nan),
            'sd1l':       row.get('vwap_sd1l', np.nan),
        }

    # ══════════════════════════════════════════════════════════════════════════
    #  GATE 3 — WHEN : Is institutional volume present right now?
    # ══════════════════════════════════════════════════════════════════════════

    def check_volume_confirmation(self, row: pd.Series) -> dict:
        """
        RVOL above threshold = institutions are active this bar.
        Delta sign = which side is aggressing.
        Candle colour = final sanity check.

        Returns
        -------
        vol_confirmed : bool  — RVOL >= threshold
        rvol          : float
        delta         : float — positive = more buying, negative = more selling
        bull          : bool  — close >= open
        """
        rvol  = float(row.get('rvol',  1.0))
        delta = float(row.get('delta', 0.0))
        bull  = bool(row.get('bull',   False))

        return {
            'vol_confirmed': rvol >= params.RVOL_THRESHOLD,
            'rvol':          round(rvol, 2),
            'delta':         delta,
            'bull':          bull,
        }

    # ══════════════════════════════════════════════════════════════════════════
    #  BONUS SIZE MULTIPLIER
    #  Runs AFTER signal is confirmed — never blocks entry
    # ══════════════════════════════════════════════════════════════════════════

    def calculate_size_multiplier(self,
                                   row:       pd.Series,
                                   direction: str) -> float:
        """
        Determine position size multiplier based on bonus confirmation flags.

        Base size  : 0.75  (75% of max — always used when signal fires)
        Absorption : +0.25 (institutions quietly loading at the level)
        CVD Div    : +0.25 (hidden buying/selling confirmed by CVD)
        Maximum    : 1.25  (125% — both bonuses present, very high conviction)

        Fake move detected → override to 0.5 (halve size, extra caution)

        Parameters
        ----------
        direction : 'BUY' or 'SELL'

        Returns
        -------
        multiplier : float between 0.5 and 1.25
        """
        is_abs   = bool(row.get('is_abs',   False))
        is_fake  = bool(row.get('is_fake',  False))
        bull_div = bool(row.get('bull_div', False))
        bear_div = bool(row.get('bear_div', False))

        # Fake move = no institutional backing → cut size in half
        if is_fake:
            logger.info("⚠️  Fake move on signal bar — sizing down to 50%")
            return params.SIZE_FAKE_MOVE

        mult = params.SIZE_BASE   # 0.75

        if direction == 'BUY':
            if is_abs:    mult += params.SIZE_BONUS_ABS   # +0.25
            if bull_div:  mult += params.SIZE_BONUS_DIV   # +0.25
        elif direction == 'SELL':
            if is_abs:    mult += params.SIZE_BONUS_ABS
            if bear_div:  mult += params.SIZE_BONUS_DIV

        # Cap at maximum
        mult = min(mult, params.SIZE_MAX)   # 1.25

        return round(mult, 2)

    # ══════════════════════════════════════════════════════════════════════════
    #  TIME FILTER
    # ══════════════════════════════════════════════════════════════════════════

    def check_time_filter(self, row: pd.Series) -> bool:
        """
        Only trade within the configured session window.
        Skips the noisy 9:15–9:30 open and the last-hour rebalancing.
        """
        ts     = row['timestamp']
        hour   = ts.hour
        minute = ts.minute

        start_ok = (hour > params.TRADE_START_HOUR or
                    (hour == params.TRADE_START_HOUR and
                     minute >= params.TRADE_START_MIN))

        end_h, end_m = params.get_effective_trade_end()
        end_ok = (hour < end_h or
                  (hour == end_h and minute <= end_m))

        return start_ok and end_ok

    # ══════════════════════════════════════════════════════════════════════════
    #  MAIN SIGNAL GENERATION
    # ══════════════════════════════════════════════════════════════════════════

    def generate_signal(self, df: pd.DataFrame) -> tuple:
        """
        Evaluate the latest completed bar and return a trade signal.

        Logic
        -----
        1. Time filter — skip outside session window
        2. Gate 1 — VP location check
        3. Gate 2 — VWAP direction check
        4. Gate 3 — Volume confirmation check
        5. If ALL 3 gates pass → signal fires
        6. Calculate size multiplier from bonus flags
        7. Log auxiliary signals (absorption, divergence, fake) always

        Returns
        -------
        (signal, details) tuple
            signal  : 'BUY_CE' | 'BUY_PE' | None
            details : full breakdown dict including size_multiplier
        """
        if df is None or len(df) < 2:
            return None, {'reason': 'Insufficient data'}

        row = df.iloc[-1]

        # ── Time filter ───────────────────────────────────────────────────────
        if not self.check_time_filter(row):
            logger.debug("⏸️  Outside trading window — no signal evaluated")
            return None, {'reason': 'Outside time window'}

        # ── Run all 3 gates ───────────────────────────────────────────────────
        vp   = self.check_vp_location(row)
        vwap = self.check_vwap_direction(row)
        vol  = self.check_volume_confirmation(row)

        # Read bonus / auxiliary flags
        is_abs   = bool(row.get('is_abs',   False))
        is_fake  = bool(row.get('is_fake',  False))
        bull_div = bool(row.get('bull_div', False))
        bear_div = bool(row.get('bear_div', False))
        rvol     = vol['rvol']

        # ── Gate evaluation ───────────────────────────────────────────────────
        #
        #  BUY (BUY_CE):
        #    Gate 1 : at VP support level
        #    Gate 2 : price strictly above VWAP
        #    Gate 3 : RVOL high + delta positive + bull candle
        #
        buy_gate1 = vp['at_support']
        buy_gate2 = vwap['above_vwap']
        buy_gate3 = vol['vol_confirmed'] and vol['delta'] > 0 and vol['bull']

        #  SELL (BUY_PE):
        #    Gate 1 : at VP resistance level
        #    Gate 2 : price strictly below VWAP
        #    Gate 3 : RVOL high + delta negative + bear candle
        #
        sell_gate1 = vp['at_resistance']
        sell_gate2 = not vwap['above_vwap']
        sell_gate3 = vol['vol_confirmed'] and vol['delta'] < 0 and not vol['bull']

        buy_signal  = buy_gate1  and buy_gate2  and buy_gate3
        sell_signal = sell_gate1 and sell_gate2 and sell_gate3

        # ── Generate signal + calculate size multiplier ───────────────────────
        signal          = None
        size_multiplier = params.SIZE_BASE   # default 0.75

        if buy_signal:
            size_multiplier = self.calculate_size_multiplier(row, 'BUY')
            signal = 'BUY_CE'
            logger.info(
                f"🚀 BUY SIGNAL  | Level: {vp['nearest_level']} "
                f"| RVOL: {rvol:.1f}x | Delta: {vol['delta']:+.0f} "
                f"| Size: {size_multiplier:.0%}"
                + (" | 🟠 ABS" if is_abs   else "")
                + (" | 🔺 DIV" if bull_div else "")
            )

        elif sell_signal:
            size_multiplier = self.calculate_size_multiplier(row, 'SELL')
            signal = 'BUY_PE'
            logger.info(
                f"🔻 SELL SIGNAL | Level: {vp['nearest_level']} "
                f"| RVOL: {rvol:.1f}x | Delta: {vol['delta']:+.0f} "
                f"| Size: {size_multiplier:.0%}"
                + (" | 🟠 ABS" if is_abs   else "")
                + (" | 🔻 DIV" if bear_div else "")
            )

        # ── Always log auxiliary alerts regardless of signal ──────────────────
        if is_abs and not signal:
            logger.info(
                f"🟠 ABSORPTION at {row['close']:.2f} "
                f"| RVOL: {rvol:.1f}x — institutions loading, watching level"
            )
        if bull_div and not signal:
            logger.info(
                f"🔺 BULL CVD DIVERGENCE at {row['close']:.2f} "
                f"— hidden buying, price likely to bounce"
            )
        if bear_div and not signal:
            logger.info(
                f"🔻 BEAR CVD DIVERGENCE at {row['close']:.2f} "
                f"— hidden selling, price likely to fall"
            )
        if is_fake:
            logger.info(
                f"🔵 FAKE MOVE at {row['close']:.2f} "
                f"— low volume big candle, no institutional backing"
            )

        # ── Debug log when no signal ──────────────────────────────────────────
        if not signal:
            logger.debug(
                f"No signal | "
                f"G1(VP):{buy_gate1}/{sell_gate1} "
                f"G2(VWAP):{buy_gate2}/{sell_gate2} "
                f"G3(Vol):{buy_gate3}/{sell_gate3} "
                f"RVOL:{rvol:.1f}x"
            )

        details = {
            # Signal
            'signal':          signal,
            'size_multiplier': size_multiplier,

            # Price context
            'close':           float(row['close']),
            'vwap':            float(vwap['vwap']) if not np.isnan(vwap['vwap']) else None,
            'above_vwap':      vwap['above_vwap'],

            # VP levels
            'nearest_vp':      vp['nearest_level'],
            'poc':             vp['poc'],
            'vah':             vp['vah'],
            'val':             vp['val'],
            'at_support':      vp['at_support'],
            'at_resistance':   vp['at_resistance'],

            # Volume
            'rvol':            rvol,
            'delta':           vol['delta'],
            'cvd_session':     float(row.get('cvd_session', 0)),

            # Gate results (useful for debugging)
            'buy_gate1':       buy_gate1,
            'buy_gate2':       buy_gate2,
            'buy_gate3':       buy_gate3,
            'sell_gate1':      sell_gate1,
            'sell_gate2':      sell_gate2,
            'sell_gate3':      sell_gate3,

            # Bonus flags
            'is_abs':          is_abs,
            'is_fake':         is_fake,
            'bull_div':        bull_div,
            'bear_div':        bear_div,
        }

        return signal, details

    # ══════════════════════════════════════════════════════════════════════════
    #  MARKET STATE SUMMARY  (for dashboard and monitor)
    # ══════════════════════════════════════════════════════════════════════════

    def get_market_state(self, df: pd.DataFrame) -> dict:
        """Current market state snapshot for dashboard display."""
        if df is None or len(df) == 0:
            return {}

        row = df.iloc[-1]
        return {
            'price':       float(row['close']),
            'vwap':        float(row.get('vwap', 0)),
            'above_vwap':  bool(row.get('above_vwap', False)),
            'poc':         row.get('prev_poc', row.get('vp_poc')),
            'vah':         row.get('prev_vah', row.get('vp_vah')),
            'val':         row.get('prev_val', row.get('vp_val')),
            'rvol':        round(float(row.get('rvol', 1.0)), 2),
            'delta':       float(row.get('delta', 0)),
            'cvd':         float(row.get('cvd_session', 0)),
            'is_abs':      bool(row.get('is_abs',   False)),
            'is_fake':     bool(row.get('is_fake',  False)),
            'bull_div':    bool(row.get('bull_div', False)),
            'bear_div':    bool(row.get('bear_div', False)),
        }
