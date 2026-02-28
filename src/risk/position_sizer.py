"""
Position Sizing and Risk Management
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

size_multiplier is now passed in from the strategy layer:
  0.50 = fake move detected      → half size
  0.75 = clean signal, no bonus  → base size
  1.00 = signal + one bonus flag → full size
  1.25 = signal + both bonuses   → max size

This replaces the old fixed position sizing.
"""

from config.settings import settings
from config.strategy_params import params


class PositionSizer:
    """Calculate position sizes based on risk parameters and size multiplier."""

    @staticmethod
    def calculate_position_size(capital: float,
                                 risk_per_trade: float,
                                 premium: float,
                                 size_multiplier: float = 1.0) -> int:
        """
        Calculate number of lots to trade.

        Parameters
        ----------
        capital         : Available trading capital
        risk_per_trade  : Fraction of capital to risk (e.g. 0.02 = 2%)
        premium         : Option premium per unit
        size_multiplier : From strategy bonus flags (0.50 – 1.25)
                          Default 1.0 for backward compatibility

        Returns
        -------
        Number of lots (minimum 1)

        Examples
        --------
        Clean signal (multiplier 0.75):
            base_lots = 4 → actual = floor(4 × 0.75) = 3 lots

        Signal + absorption (multiplier 1.00):
            base_lots = 4 → actual = floor(4 × 1.00) = 4 lots

        Signal + both bonuses (multiplier 1.25):
            base_lots = 4 → actual = floor(4 × 1.25) = 5 lots
        """
        # Risk amount in rupees
        risk_amount = capital * risk_per_trade

        # Cost per lot
        cost_per_lot = premium * settings.LOT_SIZE
        if cost_per_lot <= 0:
            return 1

        # Base lots from pure risk calculation
        base_lots = int(risk_amount / cost_per_lot)
        base_lots = max(1, base_lots)

        # Apply size multiplier from bonus flags
        actual_lots = max(1, int(base_lots * size_multiplier))

        # Hard check: do not exceed available capital
        if (actual_lots * cost_per_lot) > capital:
            actual_lots = int(capital / cost_per_lot)
            actual_lots = max(1, actual_lots)

        return actual_lots

    @staticmethod
    def calculate_stop_loss(entry_premium: float) -> float:
        """Stop-loss price = entry × (1 - STOP_LOSS_PERCENT)"""
        return entry_premium * (1 - params.STOP_LOSS_PERCENT)

    @staticmethod
    def calculate_targets(entry_premium: float) -> dict:
        """Target 1, Target 2, and Stop-Loss prices."""
        return {
            'target_1':  entry_premium * (1 + params.TARGET_1_PERCENT),
            'target_2':  entry_premium * (1 + params.TARGET_2_PERCENT),
            'stop_loss': PositionSizer.calculate_stop_loss(entry_premium),
        }

    @staticmethod
    def describe_size(size_multiplier: float) -> str:
        """Human-readable label for the size multiplier."""
        if size_multiplier <= 0.50:
            return "HALF SIZE (fake move)"
        elif size_multiplier <= 0.75:
            return "BASE SIZE (clean signal)"
        elif size_multiplier <= 1.00:
            return "FULL SIZE (+ bonus)"
        else:
            return "MAX SIZE (+ both bonuses)"
