"""
🎯 Forex Predictor with Colored Entry Zones
Blue for BUY zones, Red for SELL zones
"""

from flask import Flask, render_template, jsonify
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import json
import random

app = Flask(__name__)

# Configuration
ALPHA_VANTAGE_API_KEY = "QE0TAOPZZN1VT8LH"
FOREX_PAIR = "EUR/GBP"

class ForexPredictor:
    """Advanced Forex Predictor with colored entry zones"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://www.alphavantage.co/query"
        
    def fetch_forex_data(self, timeframe: str = "60min"):
        """Fetch forex data from Alpha Vantage"""
        try:
            function_map = {
                "60min": "FX_INTRADAY",
                "15min": "FX_INTRADAY",
                "daily": "FX_DAILY",
                "weekly": "FX_WEEKLY",
                "monthly": "FX_MONTHLY"
            }
            
            params = {
                "function": function_map.get(timeframe, "FX_INTRADAY"),
                "from_symbol": "EUR",
                "to_symbol": "GBP",
                "apikey": self.api_key,
                "outputsize": "compact",
                "datatype": "json"
            }
            
            if "INTRADAY" in params["function"]:
                params["interval"] = timeframe
            
            response = requests.get(self.base_url, params=params, timeout=10)
            data = response.json()
            
            if f"Time Series FX ({timeframe})" in data:
                return self._parse_data(data[f"Time Series FX ({timeframe})"])
            elif "Time Series FX (Daily)" in data:
                return self._parse_data(data["Time Series FX (Daily)"])
            else:
                print(f"API limit reached, using demo data")
                return self._generate_demo_data(timeframe)
                
        except Exception as e:
            print(f"Error fetching data: {e}")
            return self._generate_demo_data(timeframe)
    
    def _parse_data(self, time_series: dict) -> dict:
        """Parse Alpha Vantage data"""
        timestamps = []
        opens = []
        highs = []
        lows = []
        closes = []
        
        for timestamp, values in sorted(time_series.items()):
            timestamps.append(timestamp)
            opens.append(float(values['1. open']))
            highs.append(float(values['2. high']))
            lows.append(float(values['3. low']))
            closes.append(float(values['4. close']))
        
        return {
            'timestamps': timestamps,
            'open': np.array(opens),
            'high': np.array(highs),
            'low': np.array(lows),
            'close': np.array(closes)
        }
    
    def _generate_demo_data(self, timeframe: str) -> dict:
        """Generate realistic demo data"""
        np.random.seed(42)
        periods = {
            "60min": 100,
            "15min": 200,
            "daily": 100,
            "weekly": 52,
            "monthly": 24
        }
        
        n = periods.get(timeframe, 100)
        base_price = 0.86
        
        returns = np.random.normal(0.0001, 0.001, n)
        prices = base_price * np.exp(np.cumsum(returns))
        
        trend = np.linspace(-0.005, 0.005, n)
        prices += trend
        
        now = datetime.now()
        if timeframe == "60min":
            timestamps = [(now - timedelta(hours=i)).strftime("%Y-%m-%d %H:%M:%S") 
                         for i in range(n, 0, -1)]
        elif timeframe == "daily":
            timestamps = [(now - timedelta(days=i)).strftime("%Y-%m-%d") 
                         for i in range(n, 0, -1)]
        else:
            timestamps = [f"TS_{i}" for i in range(n)]
        
        return {
            'timestamps': timestamps,
            'open': prices * (1 + np.random.normal(0, 0.0001, n)),
            'high': prices * (1 + np.abs(np.random.normal(0.0005, 0.0002, n))),
            'low': prices * (1 - np.abs(np.random.normal(0.0005, 0.0002, n))),
            'close': prices
        }
    
    def calculate_indicators(self, data: dict) -> dict:
        """Calculate technical indicators"""
        close = data['close']
        
        # Custom indicator calculations (no TA-Lib)
        indicators = {}
        
        # Moving Averages
        def calculate_sma(prices, period):
            return pd.Series(prices).rolling(window=period).mean()
        
        indicators['SMA_20'] = calculate_sma(close, 20)
        indicators['SMA_50'] = calculate_sma(close, 50)
        indicators['SMA_200'] = calculate_sma(close, 200)
        
        # RSI
        def calculate_rsi(prices, period=14):
            delta = pd.Series(prices).diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
            rs = gain / loss
            return 100 - (100 / (1 + rs))
        
        indicators['RSI'] = calculate_rsi(close)
        
        # MACD
        def calculate_ema(prices, period):
            return pd.Series(prices).ewm(span=period, adjust=False).mean()
        
        ema_12 = calculate_ema(close, 12)
        ema_26 = calculate_ema(close, 26)
        indicators['MACD'] = ema_12 - ema_26
        indicators['MACD_Signal'] = calculate_ema(indicators['MACD'], 9)
        
        # Bollinger Bands
        sma_20 = indicators['SMA_20']
        rolling_std = pd.Series(close).rolling(window=20).std()
        indicators['BB_Upper'] = sma_20 + (rolling_std * 2)
        indicators['BB_Lower'] = sma_20 - (rolling_std * 2)
        indicators['BB_Middle'] = sma_20
        
        # ATR for volatility
        high = data['high']
        low = data['low']
        hl = high - low
        hc = np.abs(high - np.roll(close, 1))
        lc = np.abs(low - np.roll(close, 1))
        tr = np.maximum(np.maximum(hl, hc), lc)
        indicators['ATR'] = pd.Series(tr).rolling(window=14).mean()
        
        return indicators
    
    def analyze_multi_timeframe(self) -> dict:
        """Analyze multiple timeframes"""
        timeframes = ["60min", "daily", "weekly"]
        analysis = {}
        
        for tf in timeframes:
            data = self.fetch_forex_data(tf)
            indicators = self.calculate_indicators(data)
            
            # Get latest values
            latest_indicators = {}
            for key, values in indicators.items():
                if isinstance(values, (pd.Series, np.ndarray)) and len(values) > 0:
                    latest_indicators[key] = float(values.iloc[-1]) if isinstance(values, pd.Series) else float(values[-1])
            
            # Determine trend
            trend = self._determine_trend(data, indicators)
            
            analysis[tf] = {
                'current_price': float(data['close'][-1]),
                'indicators': latest_indicators,
                'trend': trend,
                'support': float(np.nanmin(data['low'][-20:])),
                'resistance': float(np.nanmax(data['high'][-20:]))
            }
        
        return analysis
    
    def _determine_trend(self, data: dict, indicators: dict) -> str:
        """Determine market trend"""
        close = data['close']
        
        if len(close) < 50:
            return "NEUTRAL"
        
        # Check SMA alignment
        above_sma_20 = close[-1] > indicators.get('SMA_20', [0])[-1]
        above_sma_50 = close[-1] > indicators.get('SMA_50', [0])[-1]
        
        # Check RSI
        rsi = indicators.get('RSI', [50])[-1]
        
        # Check MACD
        macd = indicators.get('MACD', [0])[-1]
        macd_signal = indicators.get('MACD_Signal', [0])[-1]
        
        # Determine signal
        bullish_signals = sum([above_sma_20, above_sma_50, rsi < 45, macd > macd_signal])
        bearish_signals = sum([not above_sma_20, not above_sma_50, rsi > 55, macd < macd_signal])
        
        if bullish_signals >= 3:
            return "STRONG_BULLISH"
        elif bullish_signals >= 2:
            return "BULLISH"
        elif bearish_signals >= 3:
            return "STRONG_BEARISH"
        elif bearish_signals >= 2:
            return "BEARISH"
        else:
            return "NEUTRAL"
    
    def generate_prediction(self) -> dict:
        """Generate complete prediction with colored zones"""
        # Get market analysis
        analysis = self.analyze_multi_timeframe()
        current_price = analysis['60min']['current_price']
        
        # Generate trading signal
        signal = self._generate_signal(analysis)
        
        # Calculate trading levels
        entry, tp, sl = self._calculate_levels(current_price, signal, analysis)
        
        # Determine zone color
        zone_color = "blue" if "BUY" in signal else "red" if "SELL" in signal else "gray"
        
        # Calculate probabilities
        confidence = self._calculate_confidence(analysis, signal)
        
        return {
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'current_price': round(current_price, 5),
            'signal': signal,
            'entry_price': round(entry, 5),
            'take_profit': round(tp, 5),
            'stop_loss': round(sl, 5),
            'zone_color': zone_color,
            'zone_range': {
                'start': round(entry - 0.0002, 5),
                'center': round(entry, 5),
                'end': round(entry + 0.0002, 5)
            },
            'pip_gain': round(abs(tp - entry) / 0.0001, 1),
            'pip_risk': round(abs(sl - entry) / 0.0001, 1),
            'risk_reward': round(abs(tp - entry) / abs(sl - entry), 2),
            'confidence': confidence,
            'analysis': {
                'trend': analysis['60min']['trend'],
                'rsi': round(analysis['60min']['indicators'].get('RSI', 50), 1),
                'volatility': round(analysis['60min']['indicators'].get('ATR', 0.001) * 10000, 1),
                'support': round(analysis['60min']['support'], 5),
                'resistance': round(analysis['60min']['resistance'], 5)
            }
        }
    
    def _generate_signal(self, analysis: dict) -> str:
        """Generate trading signal"""
        trends = [analysis[tf]['trend'] for tf in analysis]
        
        bullish_count = sum(1 for t in trends if 'BULLISH' in t)
        bearish_count = sum(1 for t in trends if 'BEARISH' in t)
        
        if bullish_count >= 2:
            return "STRONG BUY" if 'STRONG' in trends[0] else "BUY"
        elif bearish_count >= 2:
            return "STRONG SELL" if 'STRONG' in trends[0] else "SELL"
        else:
            return "NEUTRAL"
    
    def _calculate_levels(self, current_price: float, signal: str, analysis: dict) -> tuple:
        """Calculate entry, take profit, stop loss"""
        volatility = analysis['60min']['indicators'].get('ATR', 0.0015)
        
        if "BUY" in signal:
            # BUY signal - enter below current price
            entry = current_price - (volatility * 0.3)
            tp = entry + (volatility * 2.5)
            sl = entry - (volatility * 1.5)
        elif "SELL" in signal:
            # SELL signal - enter above current price
            entry = current_price + (volatility * 0.3)
            tp = entry - (volatility * 2.5)
            sl = entry + (volatility * 1.5)
        else:
            # NEUTRAL - conservative levels
            entry = current_price
            tp = current_price + (volatility * 1.0)
            sl = current_price - (volatility * 1.0)
        
        return entry, tp, sl
    
    def _calculate_confidence(self, analysis: dict, signal: str) -> float:
        """Calculate prediction confidence"""
        base_confidence = 70.0
        
        # RSI alignment
        rsi = analysis['60min']['indicators'].get('RSI', 50)
        if "BUY" in signal and rsi < 40:
            base_confidence += 10
        elif "SELL" in signal and rsi > 60:
            base_confidence += 10
        
        # Trend alignment across timeframes
        trends = [analysis[tf]['trend'] for tf in analysis]
        aligned_trends = sum(1 for t in trends if 
                           ("BULLISH" in t and "BUY" in signal) or 
                           ("BEARISH" in t and "SELL" in signal))
        
        base_confidence += (aligned_trends / len(trends)) * 15
        
        # Volatility adjustment
        volatility = analysis['60min']['indicators'].get('ATR', 0.001)
        if volatility < 0.001:
            base_confidence += 5  # Low volatility = higher confidence
        
        return min(95.0, max(50.0, base_confidence))

# Initialize predictor
predictor = ForexPredictor(ALPHA_VANTAGE_API_KEY)

@app.route('/')
def index():
    """Render main page"""
    return render_template('index.html', pair=FOREX_PAIR)

@app.route('/api/predict')
def get_prediction():
    """Get prediction with colored zones"""
    try:
        prediction = predictor.generate_prediction()
        
        return jsonify({
            'success': True,
            'prediction': prediction,
            'disclaimer': 'For educational purposes only. Trading involves risk.'
        })
    except Exception as e:
        print(f"Prediction error: {e}")
        return jsonify({
            'success': False,
            'error': str(e),
            'prediction': generate_fallback_prediction()
        })

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'forex-colored-zones',
        'timestamp': datetime.now().isoformat()
    })

def generate_fallback_prediction():
    """Generate fallback prediction"""
    current_price = 0.86000 + random.uniform(-0.001, 0.001)
    signal = random.choice(['STRONG BUY', 'BUY', 'NEUTRAL', 'SELL', 'STRONG SELL'])
    
    if "BUY" in signal:
        entry = current_price - 0.0002
        tp = entry + 0.0020
        sl = entry - 0.0012
        zone_color = "blue"
    elif "SELL" in signal:
        entry = current_price + 0.0002
        tp = entry - 0.0020
        sl = entry + 0.0012
        zone_color = "red"
    else:
        entry = current_price
        tp = current_price + 0.0010
        sl = current_price - 0.0010
        zone_color = "gray"
    
    return {
        'current_price': round(current_price, 5),
        'signal': signal,
        'entry_price': round(entry, 5),
        'take_profit': round(tp, 5),
        'stop_loss': round(sl, 5),
        'zone_color': zone_color,
        'zone_range': {
            'start': round(entry - 0.0002, 5),
            'center': round(entry, 5),
            'end': round(entry + 0.0002, 5)
        },
        'pip_gain': round(abs(tp - entry) / 0.0001, 1),
        'pip_risk': round(abs(sl - entry) / 0.0001, 1),
        'risk_reward': round(abs(tp - entry) / abs(sl - entry), 2),
        'confidence': random.uniform(70, 90),
        'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 10000))
    
    print("=" * 60)
    print("🎯 Forex Predictor with Colored Entry Zones")
    print("=" * 60)
    print("🔵 Blue zones = BUY entry")
    print("🔴 Red zones = SELL entry")
    print("⚪ Gray zones = NEUTRAL")
    print("=" * 60)
    print(f"🌐 Web Interface: http://localhost:{port}")
    print(f"📊 API Endpoint:  http://localhost:{port}/api/predict")
    print(f"❤️  Health Check: http://localhost:{port}/health")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=port, debug=True)