"""
AI Trading Agent
================
Autonomous decision-making agent using LLM for strategy selection
"""

import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from loguru import logger

from openai import AsyncOpenAI
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field

from backend.config.settings import settings
from backend.config.strategies import STRATEGY_CONFIGS, MARKET_REGIMES
from backend.core.market_data import MarketSnapshot
from backend.strategies import StrategyPosition


class TradeDecision(BaseModel):
    """Structured output for AI trade decisions"""
    action: str = Field(description="Action to take: 'ENTER', 'EXIT', 'HOLD', 'ADJUST'")
    strategy: Optional[str] = Field(description="Strategy to use for entry")
    confidence: float = Field(description="Confidence score 0-1")
    reasoning: str = Field(description="Detailed reasoning for the decision")
    risk_assessment: str = Field(description="Risk assessment of the trade")
    position_id: Optional[str] = Field(description="Position ID for exit/adjust actions")
    adjustments: Optional[Dict] = Field(description="Adjustment details if action is ADJUST")


class MarketAnalysis(BaseModel):
    """Structured market analysis output"""
    trend: str = Field(description="Market trend: BULLISH, BEARISH, NEUTRAL")
    trend_strength: float = Field(description="Trend strength 0-1")
    volatility_regime: str = Field(description="LOW, NORMAL, HIGH, EXTREME")
    key_levels: Dict[str, float] = Field(description="Important price levels")
    catalysts: List[str] = Field(description="Potential market catalysts")
    recommended_strategies: List[str] = Field(description="Best strategies for current conditions")
    avoid_strategies: List[str] = Field(description="Strategies to avoid")
    overall_bias: str = Field(description="Overall market bias")


SYSTEM_PROMPT = """You are an expert SPX options trader with deep knowledge of:
- 0DTE (zero days to expiration) options strategies
- Technical analysis and key support/resistance levels
- Volatility analysis and VIX interpretation
- Risk management and position sizing
- Market microstructure and order flow

Your role is to analyze market conditions and make trading decisions for these strategies:
1. Iron Condor - Range-bound, sell OTM call and put spreads
2. Bull Put Spread - Bullish, sell put spread below support
3. Bear Call Spread - Bearish, sell call spread above resistance
4. Iron Butterfly - Neutral, ATM straddle with wings
5. Long Straddle - Expecting big move, buy ATM call and put
6. Long Strangle - Expecting big move, buy OTM call and put
7. Put/Call Ratio Spread - Directional with extra short premium
8. Calendar Spread - Time decay play across expirations

Key Trading Rules:
- Never trade against strong momentum
- Prefer credit strategies in high VIX (>20)
- Prefer debit strategies in low VIX (<15) before catalysts
- Always respect support/resistance levels
- Close 0DTE positions by 3:45 PM
- Maximum 3 concurrent positions
- Stop loss at 100% of credit received
- Take profits at 50% of max profit

Risk Management:
- Maximum daily loss: $500
- Maximum position size: 5 contracts
- Prefer defined-risk strategies (spreads over naked options)
- Be extra cautious with ratio spreads (unlimited risk)
"""

ANALYSIS_PROMPT = """Analyze the current market conditions for SPX options trading.

Current Market Data:
- SPX Price: ${spx_price:.2f}
- SPX Change: ${spx_change:.2f} ({spx_change_pct:.2f}%)
- VIX: {vix:.2f}
- Trend: {trend}
- Volatility Regime: {vol_regime}

Technical Levels:
- Prior High: {prior_high:.2f}
- Prior Low: {prior_low:.2f}
- Prior Close: {prior_close:.2f}
- Pivot: {pivot:.2f}
- R1: {r1:.2f}, R2: {r2:.2f}
- S1: {s1:.2f}, S2: {s2:.2f}
- VWAP: {vwap:.2f}
- 9 EMA: {ema_9:.2f}
- Expected Move High: {em_high:.2f}
- Expected Move Low: {em_low:.2f}

Current Time: {current_time}
Day of Week: {day_of_week}

Open Positions: {open_positions}

Provide a comprehensive market analysis and trading recommendations.
"""

TRADE_DECISION_PROMPT = """Based on the market analysis, make a trading decision.

Market Analysis:
{market_analysis}

Current Positions:
{current_positions}

Daily P&L: ${daily_pnl:.2f}
Remaining Risk Budget: ${risk_budget:.2f}

Available Strategies and Their Current Signals:
{strategy_signals}

Make a trading decision. Consider:
1. Is there a high-probability setup right now?
2. Which strategy fits current market conditions best?
3. What are the risks of entering vs staying out?
4. Are any open positions at risk and need adjustment?

Respond with a structured trading decision.
"""


class TradingAgent:
    """
    AI-powered trading agent for autonomous decision making
    
    Uses GPT-4 to:
    - Analyze market conditions
    - Select optimal strategies
    - Time entries and exits
    - Manage risk
    """
    
    def __init__(self):
        self.enabled = settings.ai.enabled
        self.client: Optional[AsyncOpenAI] = None
        self.llm: Optional[ChatOpenAI] = None
        
        if self.enabled and settings.ai.openai_api_key:
            self.client = AsyncOpenAI(api_key=settings.ai.openai_api_key)
            self.llm = ChatOpenAI(
                model=settings.ai.model,
                temperature=settings.ai.temperature,
                api_key=settings.ai.openai_api_key
            )
        
        self.decision_history: List[TradeDecision] = []
        self.analysis_cache: Optional[MarketAnalysis] = None
        self.last_analysis_time: Optional[datetime] = None
        
    async def analyze_market(self, market: MarketSnapshot) -> MarketAnalysis:
        """Perform comprehensive market analysis"""
        
        if not self.enabled or not self.client:
            # Return default analysis if AI disabled
            return self._default_analysis(market)
        
        # Check cache (don't re-analyze within 5 minutes)
        if (self.last_analysis_time and 
            (datetime.now() - self.last_analysis_time).seconds < 300 and
            self.analysis_cache):
            return self.analysis_cache
        
        try:
            prompt = ANALYSIS_PROMPT.format(
                spx_price=market.spx_price,
                spx_change=market.spx_change,
                spx_change_pct=market.spx_change_pct,
                vix=market.vix,
                trend=market.trend,
                vol_regime=market.volatility_regime,
                prior_high=market.levels.prior_high,
                prior_low=market.levels.prior_low,
                prior_close=market.levels.prior_close,
                pivot=market.levels.pivot,
                r1=market.levels.r1,
                r2=market.levels.r2,
                s1=market.levels.s1,
                s2=market.levels.s2,
                vwap=market.levels.vwap,
                ema_9=market.levels.ema_9,
                em_high=market.levels.em_high,
                em_low=market.levels.em_low,
                current_time=datetime.now().strftime("%H:%M:%S"),
                day_of_week=datetime.now().strftime("%A"),
                open_positions=0  # TODO: get from position manager
            )
            
            response = await self.client.chat.completions.create(
                model=settings.ai.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                temperature=settings.ai.temperature,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            data = json.loads(content)
            
            analysis = MarketAnalysis(
                trend=data.get("trend", market.trend),
                trend_strength=data.get("trend_strength", 0.5),
                volatility_regime=data.get("volatility_regime", market.volatility_regime),
                key_levels=data.get("key_levels", {}),
                catalysts=data.get("catalysts", []),
                recommended_strategies=data.get("recommended_strategies", []),
                avoid_strategies=data.get("avoid_strategies", []),
                overall_bias=data.get("overall_bias", "NEUTRAL")
            )
            
            self.analysis_cache = analysis
            self.last_analysis_time = datetime.now()
            
            logger.info(f"AI Analysis: {analysis.overall_bias}, "
                       f"Recommended: {analysis.recommended_strategies}")
            
            return analysis
            
        except Exception as e:
            logger.error(f"AI analysis failed: {e}")
            return self._default_analysis(market)
    
    async def make_decision(
        self,
        market: MarketSnapshot,
        positions: List[StrategyPosition],
        strategy_signals: Dict[str, Dict],
        daily_pnl: float,
        risk_budget: float
    ) -> TradeDecision:
        """Make a trading decision based on current conditions"""
        
        if not self.enabled or not self.client:
            return self._default_decision()
        
        try:
            # Get market analysis first
            analysis = await self.analyze_market(market)
            
            # Format current positions
            positions_str = "None" if not positions else "\n".join([
                f"- {p.strategy_name}: Entry ${p.entry_credit/100:.2f}, "
                f"P&L ${p.unrealized_pnl/100:.2f}, Delta {p.net_delta:.2f}"
                for p in positions if p.status.value == "open"
            ])
            
            # Format strategy signals
            signals_str = "\n".join([
                f"- {name}: {signal.get('signal', 'NEUTRAL')} "
                f"(confidence: {signal.get('confidence', 0):.0%})"
                for name, signal in strategy_signals.items()
            ])
            
            prompt = TRADE_DECISION_PROMPT.format(
                market_analysis=json.dumps(analysis.model_dump(), indent=2),
                current_positions=positions_str,
                daily_pnl=daily_pnl,
                risk_budget=risk_budget,
                strategy_signals=signals_str
            )
            
            response = await self.client.chat.completions.create(
                model=settings.ai.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                temperature=settings.ai.temperature,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            data = json.loads(content)
            
            decision = TradeDecision(
                action=data.get("action", "HOLD"),
                strategy=data.get("strategy"),
                confidence=data.get("confidence", 0.5),
                reasoning=data.get("reasoning", ""),
                risk_assessment=data.get("risk_assessment", ""),
                position_id=data.get("position_id"),
                adjustments=data.get("adjustments")
            )
            
            # Log and store decision
            self.decision_history.append(decision)
            logger.info(f"AI Decision: {decision.action} "
                       f"(confidence: {decision.confidence:.0%})")
            
            return decision
            
        except Exception as e:
            logger.error(f"AI decision failed: {e}")
            return self._default_decision()
    
    async def evaluate_position(
        self,
        position: StrategyPosition,
        market: MarketSnapshot,
        current_prices: Dict
    ) -> TradeDecision:
        """Evaluate whether to hold, exit, or adjust a position"""
        
        if not self.enabled or not self.client:
            return TradeDecision(
                action="HOLD",
                confidence=0.5,
                reasoning="AI disabled",
                risk_assessment="Unknown"
            )
        
        try:
            prompt = f"""Evaluate this open position:

Position: {position.strategy_name}
Entry Time: {position.entry_time}
Entry Credit: ${position.entry_credit/100:.2f}
Current P&L: ${position.unrealized_pnl/100:.2f}
Max Profit: ${position.max_profit/100:.2f}
Max Loss: ${position.max_loss/100:.2f}
Net Delta: {position.net_delta:.2f}
Net Theta: {position.net_theta:.2f}

Legs:
{chr(10).join([f"  - {l.option_type} {l.strike} {l.action}: Entry ${l.entry_price:.2f}, Current ${l.current_price:.2f}" for l in position.legs])}

Current Market:
- SPX: ${market.spx_price:.2f} (change: {market.spx_change_pct:.2f}%)
- VIX: {market.vix:.2f}
- Time: {datetime.now().strftime("%H:%M")}

Should this position be held, exited, or adjusted? Consider:
1. P&L relative to targets
2. Time remaining until expiration
3. Delta exposure vs market direction
4. Risk/reward at current levels
"""

            response = await self.client.chat.completions.create(
                model=settings.ai.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                temperature=settings.ai.temperature,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            data = json.loads(content)
            
            return TradeDecision(
                action=data.get("action", "HOLD"),
                strategy=position.strategy_name,
                confidence=data.get("confidence", 0.5),
                reasoning=data.get("reasoning", ""),
                risk_assessment=data.get("risk_assessment", ""),
                position_id=position.position_id,
                adjustments=data.get("adjustments")
            )
            
        except Exception as e:
            logger.error(f"Position evaluation failed: {e}")
            return TradeDecision(
                action="HOLD",
                confidence=0.3,
                reasoning=f"Error: {e}",
                risk_assessment="Unable to assess"
            )
    
    def _default_analysis(self, market: MarketSnapshot) -> MarketAnalysis:
        """Return rule-based analysis when AI is disabled"""
        
        # Determine recommended strategies based on rules
        recommended = []
        avoid = []
        
        if market.vix < 15:
            recommended.extend(["long_straddle", "long_strangle"])
            avoid.extend(["iron_condor", "iron_butterfly"])
        elif market.vix < 25:
            recommended.extend(["iron_condor", "bull_put_spread", "bear_call_spread"])
        else:
            recommended.extend(["iron_condor", "iron_butterfly"])
            avoid.extend(["long_straddle", "long_strangle"])
        
        if market.trend == "BULLISH":
            recommended.append("bull_put_spread")
            avoid.append("bear_call_spread")
        elif market.trend == "BEARISH":
            recommended.append("bear_call_spread")
            avoid.append("bull_put_spread")
        
        return MarketAnalysis(
            trend=market.trend,
            trend_strength=0.5,
            volatility_regime=market.volatility_regime,
            key_levels={
                "support": market.levels.s1,
                "resistance": market.levels.r1,
                "pivot": market.levels.pivot
            },
            catalysts=[],
            recommended_strategies=list(set(recommended)),
            avoid_strategies=list(set(avoid)),
            overall_bias=market.trend
        )
    
    def _default_decision(self) -> TradeDecision:
        """Return hold decision when AI is disabled"""
        return TradeDecision(
            action="HOLD",
            strategy=None,
            confidence=0.5,
            reasoning="AI disabled - using rule-based signals only",
            risk_assessment="Unknown"
        )
    
    def get_decision_history(self, limit: int = 50) -> List[Dict]:
        """Get recent decision history"""
        return [d.model_dump() for d in self.decision_history[-limit:]]


# Singleton instance
trading_agent = TradingAgent()
