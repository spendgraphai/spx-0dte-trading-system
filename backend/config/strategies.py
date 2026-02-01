"""
Strategy Configuration
======================
YAML-style configuration for all trading strategies
"""

STRATEGY_CONFIGS = {
    # ============================================
    # IRON CONDOR STRATEGY
    # ============================================
    "iron_condor": {
        "name": "Iron Condor",
        "enabled": True,
        "description": "Sell OTM call and put spreads to profit from range-bound markets",
        "best_conditions": {
            "vix_range": [15, 30],
            "trend": "NEUTRAL",
            "time_of_day": ["09:45", "14:00"]
        },
        "parameters": {
            "wing_width": 5,  # Points between strikes
            "short_delta": 0.10,  # Target delta for short strikes
            "min_credit": 1.50,  # Minimum credit to collect per spread
            "profit_target_pct": 50,  # Close at 50% of max profit
            "stop_loss_pct": 100,  # Close if loss equals credit received
            "max_dte": 1,  # Maximum days to expiration
            "adjustment_trigger": 0.25  # Adjust when delta reaches this
        },
        "risk_params": {
            "max_contracts": 5,
            "max_daily_trades": 3,
            "min_account_balance": 5000
        }
    },
    
    # ============================================
    # CREDIT SPREAD STRATEGIES
    # ============================================
    "bull_put_spread": {
        "name": "Bull Put Spread",
        "enabled": True,
        "description": "Sell put spread below support for bullish bias",
        "best_conditions": {
            "vix_range": [12, 35],
            "trend": "BULLISH",
            "near_support": True
        },
        "parameters": {
            "width": 5,
            "short_delta": 0.15,
            "min_credit": 1.00,
            "profit_target_pct": 50,
            "stop_loss_pct": 150,
            "max_dte": 2
        },
        "risk_params": {
            "max_contracts": 5,
            "max_daily_trades": 5
        }
    },
    
    "bear_call_spread": {
        "name": "Bear Call Spread",
        "enabled": True,
        "description": "Sell call spread above resistance for bearish bias",
        "best_conditions": {
            "vix_range": [12, 35],
            "trend": "BEARISH",
            "near_resistance": True
        },
        "parameters": {
            "width": 5,
            "short_delta": 0.15,
            "min_credit": 1.00,
            "profit_target_pct": 50,
            "stop_loss_pct": 150,
            "max_dte": 2
        },
        "risk_params": {
            "max_contracts": 5,
            "max_daily_trades": 5
        }
    },
    
    # ============================================
    # IRON BUTTERFLY
    # ============================================
    "iron_butterfly": {
        "name": "Iron Butterfly",
        "enabled": True,
        "description": "ATM short straddle with OTM protection wings",
        "best_conditions": {
            "vix_range": [18, 35],
            "trend": "NEUTRAL",
            "low_momentum": True
        },
        "parameters": {
            "wing_width": 10,
            "atm_offset": 0,  # Strike offset from ATM
            "min_credit": 3.00,
            "profit_target_pct": 25,  # Butterflies decay faster
            "stop_loss_pct": 100,
            "max_dte": 1
        },
        "risk_params": {
            "max_contracts": 3,
            "max_daily_trades": 2
        }
    },
    
    # ============================================
    # STRADDLE / STRANGLE (Long Volatility)
    # ============================================
    "long_straddle": {
        "name": "Long Straddle",
        "enabled": True,
        "description": "Buy ATM call and put for large moves",
        "best_conditions": {
            "vix_range": [10, 18],  # Low IV before expected move
            "catalyst": True,  # Economic data, Fed, etc.
            "expected_move_large": True
        },
        "parameters": {
            "atm_offset": 0,
            "max_debit": 15.00,
            "profit_target_pct": 50,
            "stop_loss_pct": 50,
            "max_dte": 1,
            "time_stop_hours": 2  # Close if no move after 2 hours
        },
        "risk_params": {
            "max_contracts": 2,
            "max_daily_trades": 1
        }
    },
    
    "long_strangle": {
        "name": "Long Strangle",
        "enabled": True,
        "description": "Buy OTM call and put for large moves (cheaper than straddle)",
        "best_conditions": {
            "vix_range": [10, 20],
            "catalyst": True
        },
        "parameters": {
            "call_delta": 0.30,
            "put_delta": 0.30,
            "max_debit": 8.00,
            "profit_target_pct": 100,
            "stop_loss_pct": 50,
            "max_dte": 1
        },
        "risk_params": {
            "max_contracts": 3,
            "max_daily_trades": 1
        }
    },
    
    # ============================================
    # RATIO SPREADS
    # ============================================
    "put_ratio_spread": {
        "name": "Put Ratio Spread",
        "enabled": True,
        "description": "Buy 1 ATM put, sell 2 OTM puts for credit/small debit",
        "best_conditions": {
            "vix_range": [20, 40],
            "trend": "BEARISH",
            "expecting_measured_move": True
        },
        "parameters": {
            "long_delta": 0.50,
            "short_delta": 0.25,
            "ratio": "1:2",
            "target_credit": 0.50,
            "profit_target_pct": 75,
            "stop_loss_pct": 200,
            "max_dte": 2
        },
        "risk_params": {
            "max_contracts": 2,  # Long leg quantity
            "max_daily_trades": 1,
            "requires_approval": True  # Naked risk
        }
    },
    
    "call_ratio_spread": {
        "name": "Call Ratio Spread", 
        "enabled": True,
        "description": "Buy 1 ATM call, sell 2 OTM calls for credit/small debit",
        "best_conditions": {
            "vix_range": [20, 40],
            "trend": "BULLISH",
            "expecting_measured_move": True
        },
        "parameters": {
            "long_delta": 0.50,
            "short_delta": 0.25,
            "ratio": "1:2",
            "target_credit": 0.50,
            "profit_target_pct": 75,
            "stop_loss_pct": 200,
            "max_dte": 2
        },
        "risk_params": {
            "max_contracts": 2,
            "max_daily_trades": 1,
            "requires_approval": True
        }
    },
    
    # ============================================
    # CALENDAR SPREADS
    # ============================================
    "calendar_spread": {
        "name": "Calendar Spread",
        "enabled": True,
        "description": "Sell near-term, buy longer-term same strike",
        "best_conditions": {
            "vix_range": [15, 25],
            "term_structure": "CONTANGO",  # Front month IV > back month
            "trend": "NEUTRAL"
        },
        "parameters": {
            "front_dte": 0,
            "back_dte": 7,
            "strike_selection": "ATM",
            "max_debit": 3.00,
            "profit_target_pct": 25,
            "stop_loss_pct": 50
        },
        "risk_params": {
            "max_contracts": 3,
            "max_daily_trades": 2
        }
    },
    
    # ============================================
    # BROKEN WING BUTTERFLY
    # ============================================
    "broken_wing_butterfly": {
        "name": "Broken Wing Butterfly",
        "enabled": True,
        "description": "Asymmetric butterfly with skip strike for directional bias",
        "best_conditions": {
            "vix_range": [15, 30],
            "trend": ["BULLISH", "BEARISH"],
            "near_key_level": True
        },
        "parameters": {
            "direction": "AUTO",  # Based on trend
            "inner_width": 5,
            "outer_width": 10,  # Skip strike
            "target_credit": 0.25,
            "profit_target_pct": 50,
            "stop_loss_pct": 300
        },
        "risk_params": {
            "max_contracts": 3,
            "max_daily_trades": 2
        }
    }
}

# ============================================
# MARKET REGIME DEFINITIONS
# ============================================
MARKET_REGIMES = {
    "LOW_VOL": {
        "vix_range": [0, 15],
        "preferred_strategies": ["long_straddle", "long_strangle", "calendar_spread"],
        "avoid_strategies": ["iron_condor", "iron_butterfly"]
    },
    "NORMAL_VOL": {
        "vix_range": [15, 25],
        "preferred_strategies": ["iron_condor", "bull_put_spread", "bear_call_spread", "calendar_spread"],
        "avoid_strategies": ["long_straddle"]
    },
    "HIGH_VOL": {
        "vix_range": [25, 40],
        "preferred_strategies": ["iron_condor", "iron_butterfly", "ratio_spread"],
        "avoid_strategies": ["long_straddle", "long_strangle"]
    },
    "EXTREME_VOL": {
        "vix_range": [40, 100],
        "preferred_strategies": [],  # Sit out or reduce size
        "avoid_strategies": ["all"],
        "special_rules": {
            "reduce_size_by": 0.5,
            "widen_stops": 1.5
        }
    }
}

# ============================================
# TIME-BASED RULES
# ============================================
TIME_RULES = {
    "OPENING_RANGE": {
        "start": "09:30",
        "end": "10:00",
        "rules": {
            "avoid_new_trades": True,
            "reason": "High volatility during opening"
        }
    },
    "PRIME_TIME": {
        "start": "10:00",
        "end": "14:00",
        "rules": {
            "preferred_entry_window": True,
            "all_strategies_allowed": True
        }
    },
    "AFTERNOON": {
        "start": "14:00",
        "end": "15:30",
        "rules": {
            "prefer_quick_trades": True,
            "tighter_stops": True
        }
    },
    "CLOSE": {
        "start": "15:30",
        "end": "16:00",
        "rules": {
            "no_new_trades": True,
            "close_0dte_positions": True
        }
    }
}
