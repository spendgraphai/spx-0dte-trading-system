"""Strategies package"""
from .base_strategy import BaseStrategy, StrategyPosition, OptionLeg, PositionStatus
from .iron_condor import IronCondorStrategy
from .credit_spreads import BullPutSpreadStrategy, BearCallSpreadStrategy
from .iron_butterfly import IronButterflyStrategy
from .straddle_strangle import LongStraddleStrategy, LongStrangleStrategy
from .ratio_spreads import PutRatioSpreadStrategy, CallRatioSpreadStrategy
from .calendar_spreads import CalendarSpreadStrategy, PutCalendarSpread, CallCalendarSpread

# All available strategies
ALL_STRATEGIES = {
    "iron_condor": IronCondorStrategy,
    "bull_put_spread": BullPutSpreadStrategy,
    "bear_call_spread": BearCallSpreadStrategy,
    "iron_butterfly": IronButterflyStrategy,
    "long_straddle": LongStraddleStrategy,
    "long_strangle": LongStrangleStrategy,
    "put_ratio_spread": PutRatioSpreadStrategy,
    "call_ratio_spread": CallRatioSpreadStrategy,
    "put_calendar": PutCalendarSpread,
    "call_calendar": CallCalendarSpread,
}

__all__ = [
    "BaseStrategy", "StrategyPosition", "OptionLeg", "PositionStatus",
    "IronCondorStrategy",
    "BullPutSpreadStrategy", "BearCallSpreadStrategy",
    "IronButterflyStrategy",
    "LongStraddleStrategy", "LongStrangleStrategy",
    "PutRatioSpreadStrategy", "CallRatioSpreadStrategy",
    "CalendarSpreadStrategy", "PutCalendarSpread", "CallCalendarSpread",
    "ALL_STRATEGIES"
]
