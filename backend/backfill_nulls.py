
import sqlite3
import datetime
import requests
import logging
import os
import time
from typing import Optional, Dict

# Set up paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "catalyst.db")

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("Backfiller")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def fetch_historical_price(ticker: str, target_time: datetime.datetime, interval: str = "1m") -> Optional[float]:
    """
    Fetches the closest price to the target_time using Yahoo Finance.
    Intervals: 1m (7d limit), 5m (60d limit), 1h (730d limit), 1d (max)
    """
    try:
        # Define search window based on interval
        if interval == "1m":
            search_window = 3600 # 1 hour
            max_diff = 600 # 10 mins
        elif interval == "5m":
            search_window = 14400 # 4 hours
            max_diff = 1800 # 30 mins
        else:
            search_window = 86400 # 1 day
            max_diff = 43200 # 12 hours
            
        period1 = int(target_time.timestamp()) - search_window
        period2 = int(target_time.timestamp()) + search_window
        
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?period1={period1}&period2={period2}&interval={interval}"
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=5)
        
        if response.status_code == 404 and interval == "1m":
            # Fallback to 5m if 1m is too old
            return fetch_historical_price(ticker, target_time, "5m")
            
        response.raise_for_status()
        data = response.json()
        
        if 'chart' not in data or 'result' not in data['chart'] or not data['chart']['result']:
            return None
            
        result = data['chart']['result'][0]
        timestamps = result.get('timestamp', [])
        indicators = result.get('indicators', {}).get('quote', [{}])[0]
        closes = indicators.get('close', [])
        
        if not timestamps or not closes:
            # If no data in this window, try 1d interval if not already trying it
            if interval != "1d":
                return fetch_historical_price(ticker, target_time, "1d")
            return None
            
        target_ts = target_time.timestamp()
        closest_idx = 0
        min_diff = float('inf')
        
        for i, ts in enumerate(timestamps):
            if closes[i] is None: continue
            diff = abs(ts - target_ts)
            if diff < min_diff:
                min_diff = diff
                closest_idx = i
                
        if min_diff > max_diff:
            # If still too far, try next broader interval
            if interval == "1m": return fetch_historical_price(ticker, target_time, "5m")
            if interval == "5m": return fetch_historical_price(ticker, target_time, "1d")
            return None
            
        return closes[closest_idx]
        
    except Exception as e:
        # logger.debug(f"Fetch failed for {ticker} at {interval}: {e}")
        return None

def backfill():
    logger.info("Starting DEEP backfill...")
    conn = get_db()
    
    # 1. Select ALL items with missing data
    query = """
    SELECT id, ticker, timestamp, price_start, price_1m, price_5m, price_60m, price_24h, rsi, week_change 
    FROM news_items 
    WHERE ticker != '' AND (
        price_1m IS NULL OR price_5m IS NULL OR price_60m IS NULL OR price_24h IS NULL OR
        rsi IS NULL OR price_start IS NULL
    )
    ORDER BY id DESC
    """
    rows = conn.execute(query).fetchall()
    logger.info(f"Found {len(rows)} items needing attention.")
    
    ticker_context_cache = {}
    
    for row in rows:
        news_id = row['id']
        ticker = row['ticker']
        try:
            timestamp = datetime.datetime.fromisoformat(row['timestamp'].split('.')[0])
        except:
            continue
            
        updates = {}
        
        # A. Start Price
        p_start = row['price_start']
        if p_start is None:
            p_start = fetch_historical_price(ticker, timestamp)
            if p_start: updates['price_start'] = p_start
            
        # B. Technical Context
        if row['rsi'] is None or row['week_change'] is None:
            if ticker not in ticker_context_cache:
                from backend.stock_data import get_company_context_data
                ticker_context_cache[ticker] = get_company_context_data(ticker)
            
            ctx = ticker_context_cache[ticker]
            if ctx:
                if row['rsi'] is None: updates['rsi'] = ctx.get('rsi')
                if row['week_change'] is None: updates['week_change'] = ctx.get('week_change')
                updates['month_change'] = ctx.get('month_change')
                updates['dist_from_high'] = ctx.get('dist_from_high')
                updates['dist_from_low'] = ctx.get('dist_from_low')

        # C. Performance Windows
        age_hours = (datetime.datetime.now() - timestamp).total_seconds() / 3600
        
        # 1m, 5m, 60m (Only if within 60 days for 5m accuracy)
        if age_hours > 0.1:
            if row['price_1m'] is None:
                p = fetch_historical_price(ticker, timestamp + datetime.timedelta(minutes=1))
                if p: updates['price_1m'] = p
                elif p_start: updates['price_1m'] = p_start # Fallback to start if no trade happened
        
        if age_hours > 0.2:
            if row['price_5m'] is None:
                p = fetch_historical_price(ticker, timestamp + datetime.timedelta(minutes=5))
                if p: updates['price_5m'] = p
                elif p_start: updates['price_5m'] = p_start

        if age_hours > 1.5:
            if row['price_60m'] is None:
                p = fetch_historical_price(ticker, timestamp + datetime.timedelta(minutes=60))
                if p: updates['price_60m'] = p
                elif p_start: updates['price_60m'] = p_start

        # 24h
        if age_hours > 25:
            if row['price_24h'] is None:
                p = fetch_historical_price(ticker, timestamp + datetime.timedelta(hours=24), interval="1d")
                if p: updates['price_24h'] = p
                elif p_start: updates['price_24h'] = p_start

        # Execute updates
        if updates:
            fields = ", ".join([f"{k} = ?" for k in updates.keys()])
            values = list(updates.values()) + [news_id]
            conn.execute(f"UPDATE news_items SET {fields} WHERE id = ?", values)
            conn.commit()
            # logger.info(f"Updated {ticker} (#{news_id})")
        
        # Small sleep to be polite to Yahoo
        # time.sleep(0.05)

    conn.close()
    logger.info("DEEP Backfill task complete.")

if __name__ == "__main__":
    backfill()
