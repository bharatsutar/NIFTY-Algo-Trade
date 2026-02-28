"""
Institutional Flow Suite — Strategy Parameters
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Key design change vs previous version:
  REMOVED : MIN_CONFLUENCE_SCORE (0-10 scoring system)
  ADDED   : SIZE_BASE / SIZE_BONUS_ABS / SIZE_BONUS_DIV / SIZE_MAX
            Position size is now the reward for bonus flags,
            not a blocker for entry.

Signal entry uses 3 hard gates only.
Position sizing uses bonus flag multipliers.
"""


class StrategyParams:
    """All configurable parameters for the Institutional Flow Suite."""

    # ══════════════════════════════════════════════════════════════════════════
    #  VOLUME PROFILE
    # ══════════════════════════════════════════════════════════════════════════
    VP_BINS               = 24      # Price bins (10–50). 24 is standard.
    VA_PCT                = 70.0    # Value Area % (70% is market standard)
    VP_PROXIMITY_ATR_MULT = 0.6     # "Near level" = within 0.6 × ATR14
    #   Tighten to 0.4 for stricter level adherence
    #   Loosen to 0.8 if getting too few signals

    # ══════════════════════════════════════════════════════════════════════════
    #  VOLUME ANALYSIS
    # ══════════════════════════════════════════════════════════════════════════
    REL_LEN         = 20    # RVOL / SMA lookback (bars)
    Z_LEN           = 50    # Z-score lookback for absorption/fake detection
    SMA_LEN         = 300   # SMA length (only used if thr_type = SMA)
    RVOL_THRESHOLD  = 1.5   # Gate 3: minimum RVOL to confirm institutional activity
    #   1.5x = 50% above average — moderate bar
    #   2.0x = 100% above average — strong bar (stricter, fewer signals)

    # ══════════════════════════════════════════════════════════════════════════
    #  VOLUME THRESHOLD LEVELS  (used for candle colouring, not gates)
    # ══════════════════════════════════════════════════════════════════════════
    T1 = 1.5    # Moderate volume spike — light colour
    T2 = 2.5    # Strong volume spike   — medium colour
    T3 = 3.5    # Extreme volume spike  — dark colour (institutional aggression)

    # ══════════════════════════════════════════════════════════════════════════
    #  ABSORPTION & FAKE MOVE DETECTION
    # ══════════════════════════════════════════════════════════════════════════
    ABS_VOL_ZSCORE   = 1.5   # Absorption: volume Z-score must exceed this
    ABS_PRICE_ZSCORE = 0.0   # Absorption: price range Z-score must be below this
    FAKE_VOL_ZSCORE  = 0.0   # Fake move : volume Z-score must be below this
    FAKE_PRICE_ZSCORE = 1.5  # Fake move : price range Z-score must exceed this

    # ══════════════════════════════════════════════════════════════════════════
    #  CVD DIVERGENCE
    # ══════════════════════════════════════════════════════════════════════════
    DIV_LOOKBACK = 10   # Swing lookback in bars
    #   Recommendation: 5 on 3m, 10 on 5m/15m
    DIV_COOLDOWN = 10   # Min bars between same-type divergence signals

    # ══════════════════════════════════════════════════════════════════════════
    #  POSITION SIZE MULTIPLIERS
    #  Applied AFTER signal confirms — never used to block entry
    # ══════════════════════════════════════════════════════════════════════════
    SIZE_BASE      = 0.75   # Base size: 75% of max when signal fires cleanly
    SIZE_BONUS_ABS = 0.25   # +25% when absorption bar present on signal bar
    SIZE_BONUS_DIV = 0.25   # +25% when CVD divergence present on signal bar
    SIZE_MAX       = 1.25   # Cap: 125% max (base + both bonuses)
    SIZE_FAKE_MOVE = 0.50   # Override: 50% when fake move detected on signal bar

    #   Examples:
    #   Clean 3-layer signal, no bonuses → 75%  of max position
    #   Signal + absorption              → 100% of max position
    #   Signal + divergence              → 100% of max position
    #   Signal + absorption + divergence → 125% of max position
    #   Signal + fake move warning       →  50% of max position

    # ══════════════════════════════════════════════════════════════════════════
    #  TRADING TIME WINDOWS
    # ══════════════════════════════════════════════════════════════════════════
    TRADE_START_HOUR = 9     # No trades before this hour
    TRADE_START_MIN  = 30    # Skip first 15 min (9:15–9:30 is too noisy)
    TRADE_END_HOUR   = 14    # No new entries after this hour
    TRADE_END_MIN    = 30    # 2:30 PM — avoid last-hour rebalancing noise

    MANDATORY_EXIT_HOUR = 15  # Force close all positions by 3:00 PM
    MANDATORY_EXIT_MIN  = 0

    RESTRICT_TIME_WINDOW = False  # If True: only trade 9:45–11:30 AM

    # ══════════════════════════════════════════════════════════════════════════
    #  RISK MANAGEMENT
    # ══════════════════════════════════════════════════════════════════════════
    RISK_PER_TRADE    = 0.02   # 2% of capital risked per trade (before multiplier)
    MAX_POSITIONS     = 3      # Max concurrent open positions
    DAILY_LOSS_LIMIT  = 0.05   # Stop trading if daily P&L < -5% of capital
    MAX_TRADES_PER_DAY = 5     # Hard cap regardless of signals

    # ══════════════════════════════════════════════════════════════════════════
    #  PROFIT TARGETS & STOP LOSS
    # ══════════════════════════════════════════════════════════════════════════
    TARGET_1_PERCENT    = 0.80   # Book 60% of position at +80% premium gain
    TARGET_2_PERCENT    = 1.20   # Book 30% of position at +120% premium gain
    STOP_LOSS_PERCENT   = 0.50   # Exit 100% if premium drops -50%

    TARGET_1_ALLOCATION = 0.60   # Exit 60% at Target 1
    TARGET_2_ALLOCATION = 0.30   # Exit 30% at Target 2
    TRAILING_ALLOCATION = 0.10   # Trail remaining 10%

    # ══════════════════════════════════════════════════════════════════════════
    #  OPTIMIZATION FLAGS  (toggle without changing core values)
    # ══════════════════════════════════════════════════════════════════════════
    USE_HIGHER_RVOL      = False   # If True: RVOL_THRESHOLD = 2.0
    USE_TIGHTER_PROXIMITY = False  # If True: VP_PROXIMITY_ATR_MULT = 0.4
    RESTRICT_TIME_WINDOW  = False  # If True: trade only 9:45–11:30 AM

    # ══════════════════════════════════════════════════════════════════════════
    #  HELPER METHODS
    # ══════════════════════════════════════════════════════════════════════════

    @classmethod
    def get_effective_rvol_threshold(cls) -> float:
        return 2.0 if cls.USE_HIGHER_RVOL else cls.RVOL_THRESHOLD

    @classmethod
    def get_effective_proximity(cls) -> float:
        return 0.4 if cls.USE_TIGHTER_PROXIMITY else cls.VP_PROXIMITY_ATR_MULT

    @classmethod
    def get_effective_trade_end(cls) -> tuple:
        if cls.RESTRICT_TIME_WINDOW:
            return (11, 30)
        return (cls.TRADE_END_HOUR, cls.TRADE_END_MIN)

    @classmethod
    def get_all_params(cls) -> dict:
        return {
            # VP
            'vp_bins':             cls.VP_BINS,
            'va_pct':              cls.VA_PCT,
            'vp_proximity_atr':    cls.get_effective_proximity(),
            # Volume
            'rel_len':             cls.REL_LEN,
            'z_len':               cls.Z_LEN,
            'rvol_threshold':      cls.get_effective_rvol_threshold(),
            # Thresholds
            't1': cls.T1, 't2': cls.T2, 't3': cls.T3,
            # Imbalances
            'abs_vol_z':           cls.ABS_VOL_ZSCORE,
            'abs_price_z':         cls.ABS_PRICE_ZSCORE,
            'fake_vol_z':          cls.FAKE_VOL_ZSCORE,
            'fake_price_z':        cls.FAKE_PRICE_ZSCORE,
            # Divergence
            'div_lookback':        cls.DIV_LOOKBACK,
            'div_cooldown':        cls.DIV_COOLDOWN,
            # Sizing
            'size_base':           cls.SIZE_BASE,
            'size_bonus_abs':      cls.SIZE_BONUS_ABS,
            'size_bonus_div':      cls.SIZE_BONUS_DIV,
            'size_max':            cls.SIZE_MAX,
            'size_fake_move':      cls.SIZE_FAKE_MOVE,
            # Risk
            'risk_per_trade':      cls.RISK_PER_TRADE,
            'target_1':            cls.TARGET_1_PERCENT,
            'target_2':            cls.TARGET_2_PERCENT,
            'stop_loss':           cls.STOP_LOSS_PERCENT,
        }


# Global instance
params = StrategyParams()
