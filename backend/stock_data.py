import re
import requests
from typing import Optional, Dict
import json
from datetime import datetime, time, timedelta
try:
    import zoneinfo
except ImportError:
    from backports import zoneinfo

def extract_ticker(text: str) -> Optional[str]:
    """
    Extract ticker symbol from headline text.
    Looks for common patterns like $AAPL, TSLA, (NASDAQ:MSFT), etc.
    """
    # Pattern 1: $TICKER format
    match = re.search(r'\$([A-Z]{1,5})\b', text)
    if match:
        return match.group(1)
    
    # Pattern 2: (EXCHANGE:TICKER) format
    match = re.search(r'\((?:NYSE|NASDAQ|AMEX):([A-Z]{1,5})\)', text, re.IGNORECASE)
    if match:
        return match.group(1)
    
    # Pattern 3: Common company names to tickers
    company_map = {
        'apple': 'AAPL', 'tesla': 'TSLA', 'microsoft': 'MSFT',
        'amazon': 'AMZN', 'google': 'GOOGL', 'meta': 'META',
        'nvidia': 'NVDA', 'netflix': 'NFLX', 'amd': 'AMD',
        'intel': 'INTC', 'uber': 'UBER', 'airbnb': 'ABNB',
        'spotify': 'SPOT', 'snapchat': 'SNAP', 'twitter': 'TWTR'
    }
    
    text_lower = text.lower()
    for company, ticker in company_map.items():
        if company in text_lower:
            return ticker
    
    # Pattern 4: Standalone uppercase words (risky, only if 2-5 chars)
    words = text.split()
    for word in words:
        # Strip common punctuation and possessives ('s)
        clean = word.strip(".,!?;:()[]'\"")
        if clean.endswith("'s") or clean.endswith("’s"):
            clean = clean[:-2]
            
        if 2 <= len(clean) <= 5 and clean.isupper() and clean.isalpha():
            # Avoid common words
            if clean not in ['CEO', 'CFO', 'IPO', 'USA', 'NYSE', 'NASDAQ', 'THE']:
                return clean
    
    return None

def calculate_rsi(prices, period=14):
    """
    Standard Relative Strength Index calculation.
    """
    if len(prices) < period + 1:
        return 50.0 # Neutral fallback
        
    gains = []
    losses = []
    
    for i in range(1, len(prices)):
        change = prices[i] - prices[i-1]
        if change > 0:
            gains.append(change)
            losses.append(0)
        else:
            gains.append(0)
            losses.append(abs(change))
            
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    
    if avg_loss == 0:
        return 100.0
        
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        
    if avg_loss == 0:
        return 100.0
        
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def calculate_sma(prices: list, period: int) -> Optional[float]:
    """Simple Moving Average calculation."""
    if len(prices) < period:
        return None
    return sum(prices[-period:]) / period

def find_support_resistance(prices: list, window: int = 5) -> Dict[str, Optional[float]]:
    """
    Find major support and resistance levels using pivot point analysis.
    Looks for local minima/maxima in the provided price list.
    """
    if len(prices) < window * 2:
        return {"support": None, "resistance": None}
        
    supports = []
    resistances = []
    
    for i in range(window, len(prices) - window):
        chunk = prices[i-window : i+window+1]
        center_val = chunk[window]
        
        # Local Minimum (Support)
        if center_val == min(chunk):
            supports.append(center_val)
        # Local Maximum (Resistance)
        if center_val == max(chunk):
            resistances.append(center_val)
            
    # Return the strongest (most recent/significant) levels
    # Sort supports high-to-low to find the closest floor below current price
    sup = sorted([s for s in supports], reverse=True)[0] if supports else None
    # Sort resistances low-to-high to find the closest ceiling above current price
    res = sorted([r for r in resistances])[0] if resistances else None
    
    return {"support": sup, "resistance": res}

def get_company_context_data(ticker: str) -> Optional[dict]:
    """
    Fetch company fundamentals, recent performance metrics, and RSI.
    """
    try:
        # Fetch chart data from Yahoo Finance
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=3mo&interval=1d"
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=5)
        response.raise_for_status()
        
        data = response.json()
        
        if 'chart' not in data or 'result' not in data['chart'] or not data['chart']['result']:
            return None
        
        result = data['chart']['result'][0]
        meta = result.get('meta', {})
        
        # Extract key metrics with robust fallbacks
        current_price = meta.get('regularMarketPrice')
        if not current_price:
            current_price = meta.get('previousClose')
            
        # Get historical prices
        quotes = result.get('indicators', {}).get('quote', [{}])[0]
        closes = [c for c in quotes.get('close', []) if c is not None]
        
        if not current_price and closes:
            current_price = closes[-1]
            
        if not current_price:
            return None

        # RSI Calculation
        rsi = calculate_rsi(closes)
        
        # Calculate performance
        week_ago_price = closes[-5] if len(closes) >= 5 else current_price
        month_ago_price = closes[-20] if len(closes) >= 20 else current_price
        
        week_change = ((current_price - week_ago_price) / week_ago_price) * 100 if week_ago_price else 0
        month_change = ((current_price - month_ago_price) / month_ago_price) * 100 if month_ago_price else 0
        
        # 52-week high/low
        high_52w = meta.get('fiftyTwoWeekHigh', max(closes) if closes else current_price)
        low_52w = meta.get('fiftyTwoWeekLow', min(closes) if closes else current_price)
        
        # 48h High/Low (Max/Min of last 2 trading days)
        highs = [h for h in quotes.get('high', []) if h is not None]
        lows = [l for l in quotes.get('low', []) if l is not None]
        high_48h = max(highs[-2:]) if len(highs) >= 2 else (highs[-1] if highs else current_price)
        low_48h = min(lows[-2:]) if len(lows) >= 2 else (lows[-1] if lows else current_price)
        
        dist_from_high = ((current_price - high_52w) / high_52w) * 100 if high_52w else 0
        dist_from_low = ((current_price - low_52w) / low_52w) * 100 if low_52w else 0
        
        # Volume Analysis
        volumes = [v for v in quotes.get('volume', []) if v is not None]
        avg_volume_20d = sum(volumes[-20:]) / 20 if len(volumes) >= 20 else (sum(volumes) / len(volumes) if volumes else 0)
        current_volume = meta.get('regularMarketVolume', volumes[-1] if volumes else 0)
        
        # Earnings Data (Yahoo Query v10)
        days_to_earnings = None
        try:
            e_url = f"https://query1.finance.yahoo.com/v10/finance/quoteSummary/{ticker}?modules=calendarEvents"
            e_res = requests.get(e_url, headers=headers, timeout=3)
            if e_res.status_code == 200:
                e_data = e_res.json()
                e_result = e_data.get('quoteSummary', {}).get('result', [{}])[0]
                e_date_info = e_result.get('calendarEvents', {}).get('earnings', {}).get('earningsDate', [{}])
                if e_date_info and e_date_info[0].get('raw'):
                    e_ts = e_date_info[0]['raw']
                    e_dt = datetime.fromtimestamp(e_ts)
                    days_to_earnings = (e_dt - datetime.now()).days
        except Exception as e:
            print(f"Earnings fetch failed for {ticker}: {e}")

        # SMA and Pivots
        sma50 = calculate_sma(closes, 50)
        sma200 = calculate_sma(closes, 200)
        pivots = find_support_resistance(closes)

        return {
            "current_price": current_price,
            "rsi": rsi,
            "week_change": week_change,
            "month_change": month_change,
            "dist_from_high": dist_from_high,
            "dist_from_low": dist_from_low,
            "high_48h": high_48h,
            "low_48h": low_48h,
            "sma50": sma50,
            "sma200": sma200,
            "support": pivots["support"],
            "resistance": pivots["resistance"],
            "avg_volume_20d": avg_volume_20d,
            "current_volume": current_volume,
            "days_until_earnings": days_to_earnings
        }
    except Exception as e:
        print(f"Failed to fetch context data for {ticker}: {e}")
        return None

def get_company_context(ticker: str) -> Optional[str]:
    """
    Fetch company fundamentals and return a formatted string for AI prompt.
    """
    data = get_company_context_data(ticker)
    if not data:
        return None
        
    context = f"""
Company Context for {ticker}:
- Current Price: ${data['current_price']:.2f}
- 1-Week Change: {data['week_change']:+.1f}%
- 1-Month Change: {data['month_change']:+.1f}%
- Distance from 52-Week High: {data['dist_from_high']:.1f}%
- Distance from 52-Week Low: {data['dist_from_low']:+.1f}%
- Volume: {data['current_volume']:,} (Avg 20D: {data['avg_volume_20d']:,})
- Earnings: {f"In {data['days_until_earnings']} days" if data['days_until_earnings'] is not None else "Unknown"}
- Technical Signals: RSI is {data['rsi']:.1f}
- Key Levels: Support {f"${data['support']:.2f}" if data['support'] else 'N/A'} | Resistance {f"${data['resistance']:.2f}" if data['resistance'] else 'N/A'} | 48h High ${data['high_48h']:.2f} | 48h Low ${data['low_48h']:.2f}
- Trend: SMA50 {f"${data['sma50']:.2f}" if data['sma50'] else 'N/A'} | SMA200 {f"${data['sma200']:.2f}" if data['sma200'] else 'N/A'}
"""
    return context.strip()

def get_current_price(ticker: str) -> Optional[float]:
    """Helper to fetch only the current price for a ticker."""
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=1d&interval=1m"
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=5)
        response.raise_for_status()
        data = response.json()
        
        if 'chart' in data and 'result' in data['chart'] and data['chart']['result']:
            return data['chart']['result'][0]['meta'].get('regularMarketPrice')
    except Exception as e:
        print(f"Error fetching price for {ticker}: {e}")
    return None

def get_market_status() -> dict:
    """
    Checks if the NYSE is currently open.
    Eastern Time: 9:30 AM - 4:00 PM, Mon-Fri.
    """
    try:
        tz = zoneinfo.ZoneInfo("America/New_York")
        now_et = datetime.now(tz)
        
        # Weekends
        if now_et.weekday() >= 5:
            return {"is_open": False, "reason": "Weekend"}
            
        market_open = now_et.replace(hour=9, minute=30, second=0, microsecond=0)
        market_close = now_et.replace(hour=16, minute=0, second=0, microsecond=0)
        
        if now_et < market_open:
            return {"is_open": False, "reason": "Before Open"}
        if now_et >= market_close:
            return {"is_open": False, "reason": "After Close"}
            
        return {"is_open": True, "reason": "Market Open"}
    except Exception as e:
        # Fallback if zoneinfo fails
        return {"is_open": True, "reason": "Status Unclear (Fallback)"}

def get_next_market_open() -> datetime:
    """Calculates the next market open time (9:31 AM ET)."""
    try:
        tz = zoneinfo.ZoneInfo("America/New_York")
        now_et = datetime.now(tz)
        
        # Start with today at 9:31 AM
        next_open = now_et.replace(hour=9, minute=31, second=0, microsecond=0)
        
        # If it's already past 9:31 AM today, or it's a weekend, move to next day
        if now_et >= next_open or now_et.weekday() >= 5:
            next_open += timedelta(days=1)
            
        # Skip weekends
        while next_open.weekday() >= 5:
            next_open += timedelta(days=1)
            
        return next_open
    except Exception:
        # Fallback to simple +24h if TZ fails
        return datetime.now() + timedelta(hours=24)
def get_market_mood() -> dict:
    """
    Fetches the 1-day percentage change for SPY to determine general market mood.
    """
    try:
        url = "https://query1.finance.yahoo.com/v8/finance/chart/SPY?range=1d&interval=1m"
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=5)
        response.raise_for_status()
        data = response.json()
        
        if 'chart' in data and 'result' in data['chart'] and data['chart']['result']:
            meta = data['chart']['result'][0].get('meta', {})
            price = meta.get('regularMarketPrice')
            prev_close = meta.get('previousClose')
            
            if price and prev_close:
                change_pct = ((price - prev_close) / prev_close) * 100
                mood = "Neutral"
                if change_pct < -1.5: mood = "Bearish"
                elif change_pct > 1.5: mood = "Bullish"
                
                return {
                    "symbol": "SPY",
                    "change_pct": change_pct,
                    "mood": mood,
                    "penalty": -10 if change_pct < -1.5 else 0
                }
    except Exception as e:
        print(f"Failed to fetch market mood: {e}")
        
    return {"symbol": "SPY", "change_pct": 0.0, "mood": "Neutral", "penalty": 0}
