# SPX 0DTE Autonomous Trading System

A full-stack autonomous options trading system for SPX 0DTE strategies, powered by GPT-4 AI agent and TradeStation integration.

## 🚀 Features

### Trading Strategies
- **Iron Condor** - Premium collection in range-bound markets
- **Bull Put Spread** - Bullish credit strategy
- **Bear Call Spread** - Bearish credit strategy  
- **Iron Butterfly** - Aggressive premium collection at-the-money
- **Long Straddle** - Volatility explosion play
- **Long Strangle** - Lower cost volatility play
- **Put/Call Ratio Spreads** - Directional with hedge
- **Calendar Spreads** - Time decay advantage

### AI-Powered Decision Making
- GPT-4 powered trading agent
- Real-time market analysis
- Confidence-based execution
- Continuous learning from outcomes

### Risk Management
- Kelly Criterion position sizing
- Daily loss limits
- Portfolio Greeks monitoring
- Automatic stop-loss management

### Technical Levels
- Pivot Points (Standard & Camarilla)
- VWAP with deviation bands
- Expected Move calculations
- Moving averages (EMA 9/21/50, SMA 200)

## 📋 Prerequisites

- Python 3.10+
- Node.js 18+
- TradeStation Account with API access
- OpenAI API key

## 🛠️ Installation

### Backend Setup

```bash
# Clone the repository
cd Sivatrading

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env

# Edit .env with your credentials
# - TradeStation API keys
# - OpenAI API key
# - JWT secret
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

## ⚙️ Configuration

Edit `.env` file with your settings:

```env
# TradeStation API
TRADESTATION_CLIENT_ID=your_client_id
TRADESTATION_CLIENT_SECRET=your_client_secret
TRADESTATION_REDIRECT_URI=http://localhost:8000/callback
TRADESTATION_ENVIRONMENT=sim  # 'sim' for paper trading, 'live' for real

# OpenAI
OPENAI_API_KEY=your_openai_key
AI_MODEL=gpt-4

# Trading Settings
SIMULATION_MODE=true
MAX_DAILY_LOSS=2000
MAX_POSITIONS=5
DEFAULT_QUANTITY=1

# Security
JWT_SECRET=your_secure_secret_key
```

## 🚀 Running the System

### Start Backend
```bash
python run.py
```
Backend will be available at:
- API: http://localhost:8000
- Docs: http://localhost:8000/docs
- WebSocket: ws://localhost:8000/ws

### Start Frontend
```bash
cd frontend
npm run dev
```
Frontend will be available at http://localhost:3000

## 📊 API Endpoints

### Authentication
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login and get JWT tokens
- `POST /api/auth/refresh` - Refresh access token

### Market Data
- `GET /api/market/snapshot` - Current market snapshot
- `GET /api/market/spx` - SPX price data
- `GET /api/market/vix` - VIX data
- `GET /api/market/levels` - Technical levels
- `GET /api/market/options/chain` - Option chain

### Trading
- `GET /api/trading/strategies` - Available strategies
- `GET /api/trading/scan` - Scan for opportunities
- `POST /api/trading/execute` - Execute trade
- `POST /api/trading/agent/decide` - Get AI decision

### Positions
- `GET /api/positions/` - All positions
- `GET /api/positions/active` - Active positions
- `POST /api/positions/{id}/exit` - Exit position

### Backtest
- `POST /api/backtest/run` - Run backtest
- `GET /api/backtest/{id}` - Get results

### Settings
- `GET /api/settings/` - All settings
- `PUT /api/settings/trading` - Update trading settings
- `PUT /api/settings/ai` - Update AI settings

## 🏗️ Architecture

```
├── backend/
│   ├── api/              # FastAPI routes
│   │   ├── routes/
│   │   │   ├── auth.py
│   │   │   ├── trading.py
│   │   │   ├── market.py
│   │   │   ├── positions.py
│   │   │   ├── backtest.py
│   │   │   └── settings.py
│   │   └── main.py
│   ├── config/           # Configuration
│   │   ├── settings.py
│   │   └── strategies.py
│   ├── core/             # Core services
│   │   ├── tradestation_api.py
│   │   ├── market_data.py
│   │   └── order_manager.py
│   ├── database/         # Database models
│   │   ├── models.py
│   │   └── connection.py
│   ├── strategies/       # Trading strategies
│   │   ├── base_strategy.py
│   │   ├── iron_condor.py
│   │   ├── credit_spreads.py
│   │   ├── iron_butterfly.py
│   │   ├── straddle_strangle.py
│   │   ├── ratio_spreads.py
│   │   └── calendar_spreads.py
│   └── agent/            # AI agent
│       ├── trading_agent.py
│       └── risk_manager.py
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── stores/
│   │   ├── services/
│   │   ├── hooks/
│   │   └── types/
│   └── ...
└── ...
```

## 🔒 Safety Features

1. **Simulation Mode** - Paper trade without real money
2. **Daily Loss Limits** - Automatic trading halt
3. **Position Limits** - Max concurrent positions
4. **Time Rules** - Entry/exit time windows
5. **Stop Losses** - Automatic exit on loss threshold
6. **Confidence Threshold** - AI must be confident to execute

## 📈 Dashboard Features

- Real-time SPX/VIX display
- Technical levels visualization
- Active positions monitoring
- P&L tracking
- AI agent decisions
- Strategy scanner
- Backtest runner
- Settings management

## ⚠️ Disclaimer

This software is for educational purposes only. Options trading involves substantial risk of loss and is not suitable for all investors. Past performance is not indicative of future results. Always paper trade first and understand the risks before trading with real money.

## 📄 License

MIT License - See LICENSE file for details.

## 🤝 Contributing

Contributions are welcome! Please read the contributing guidelines first.

---

Built with ❤️ for SPX 0DTE traders
