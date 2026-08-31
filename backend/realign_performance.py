
import sqlite3
import datetime
import requests
import logging
import os
import time
from typing import Optional, Dict

try:
    import zoneinfo
except ImportError:
    from backports import zoneinfo

# Set up paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "catalyst.db")

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("Backfiller")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_market_start_time(ts: datetime.datetime) -> datetime.datetime:
    """
    Returns the effective timestamp for measuring performance.
    If news is during market hours, returns news time.
    If news is outside, returns the price at the NEXT market open.
    """
    tz = zoneinfo.ZoneInfo("America/New_York")
    # Ensure ts has TZ info or assume UTC and convert
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=datetime.timezone.utc).astimezone(tz)
    else:
        ts = ts.astimezone(tz)
        
    # Check if during hours (9:30 AM - 4:00 PM)
    m_open = ts.replace(hour=9, minute=30, second=0, microsecond=0)
    m_close = ts.replace(hour=16, minute=0, second=0, microsecond=0)
    
    if ts.weekday() < 5 and m_open <= ts < m_close:
        return ts
        
    # Otherwise, find next open
    next_open = ts.replace(hour=9, minute=31, second=0, microsecond=0)
    if ts >= m_close or ts.weekday() >= 5:
        next_open += datetime.timedelta(days=1)
    
    while next_open.weekday() >= 5:
        next_open += datetime.timedelta(days=1)
        
    return next_open

def fetch_historical_price(ticker: str, target_time: datetime.datetime, interval: str = "1m") -> Optional[float]:
    """
    Fetches the closest price to the target_time using Yahoo Finance.
    """
    try:
        # Define search window (be strict for 1m/5m)
        if interval == "1m":
            search_window = 600 # 10 mins either side
            max_diff = 300 # 5 mins
        elif interval == "5m":
            search_window = 1200 # 20 mins
            max_diff = 600
        else:
            search_window = 7200 # 2 hours
            max_diff = 3600
            
        period1 = int(target_time.timestamp()) - search_window
        period2 = int(target_time.timestamp()) + search_window
        
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?period1={period1}&period2={period2}&interval={interval}"
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=5)
        
        if response.status_code != 200:
            return None
            
        data = response.json()
        if 'chart' not in data or 'result' not in data['chart'] or not data['chart']['result']:
            return None
            
        result = data['chart']['result'][0]
        timestamps = result.get('timestamp', [])
        indicators = result.get('indicators', {}).get('quote', [{}])[0]
        closes = indicators.get('close', [])
        
        if not timestamps or not closes:
            return None
            
        target_ts = target_time.timestamp()
        closest_idx = -1
        min_diff = float('inf')
        
        for i, ts in enumerate(timestamps):
            if closes[i] is None: continue
            diff = abs(ts - target_ts)
            if diff < min_diff:
                min_diff = diff
                closest_idx = i
                
        if closest_idx != -1 and min_diff <= max_diff:
            return closes[closest_idx]
            
        return None
        
    except Exception:
        return None

def backfill():
    logger.info("Starting SMARTER backfill (anchoring to market hours)...")
    conn = get_db()
    
    # Select items that need varied performance data
    # We target items where prices are identical or missing
    query = """
    SELECT id, ticker, timestamp, price_start, price_1m, price_5m, price_60m, price_24h 
    FROM news_items 
    WHERE ticker != '' AND (
        price_1m IS NULL OR price_1m = price_5m OR price_5m = price_60m
    )
    ORDER BY id DESC
    """
    rows = conn.execute(query).fetchall()
    logger.info(f"Checking {len(rows)} items.")
    
    for row in rows:
        news_id = row['id']
        ticker = row['ticker']
        try:
            # Assume news timestamp is UTC
            raw_ts = datetime.datetime.fromisoformat(row['timestamp'].split('.')[0])
            base_time = get_market_start_time(raw_ts)
        except Exception as e:
            continue
            
        updates = {}
        
        # Performance Windows relative to effective trading time
        # If news happened Sunday, we measure performance from Monday 9:31 AM, 9:36 AM, etc.
        p_start = fetch_historical_price(ticker, base_time)
        p1 = fetch_historical_price(ticker, base_time + datetime.timedelta(minutes=1))
        p5 = fetch_historical_price(ticker, base_time + datetime.timedelta(minutes=5))
        p60 = fetch_historical_price(ticker, base_time + datetime.timedelta(minutes=60))
        p24h = fetch_historical_price(ticker, base_time + datetime.timedelta(days=1), interval="1d")

        if p_start: updates['price_start'] = p_start
        if p1: updates['price_1m'] = p1
        if p5: updates['price_5m'] = p5
        if p60: updates['price_60m'] = p60
        if p24h: updates['price_24h'] = p24h

        # Only update if we actually found something better/new
        if updates:
            # Check if we are just overwriting with identical values
            if updates.get('price_1m') == updates.get('price_5m') == updates.get('price_60m'):
                # Still identical? Likely ticker didn't trade. Skip to avoid "copy-paste" look.
                # logger.debug(f"Skipping {ticker} (#{news_id}) - prices still identical.")
                continue

            fields = ", ".join([f"{k} = ?" for k in updates.keys()])
            values = list(updates.values()) + [news_id]
            conn.execute(f"UPDATE news_items SET {fields} WHERE id = ?", values)
            conn.commit()
            # logger.info(f"Re-aligned {ticker} (#{news_id})")

    conn.close()
    logger.info("Re-alignment complete.")

if __name__ == "__main__":
    backfill()
