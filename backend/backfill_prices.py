import sqlite3
import requests
import datetime
import os
import logging
from typing import Optional

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Catalyst.Backfill")

DB_PATH = os.path.join(os.path.dirname(__file__), "catalyst.db")

def get_historical_price_at_time(ticker: str, target_time: datetime.datetime) -> Optional[float]:
    """
    Fetch minute-by-minute historical data and find the closest price to target_time.
    """
    try:
        # Fetch 5 days of 1-minute data to be safe
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=5d&interval=1m"
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        if 'chart' not in data or 'result' not in data['chart'] or not data['chart']['result']:
            return None
            
        result = data['chart']['result'][0]
        timestamps = result.get('timestamp', [])
        closes = result.get('indicators', {}).get('quote', [{}])[0].get('close', [])
        
        target_ts = target_time.timestamp()
        
        # Find the index of the timestamp closest to target_ts
        best_idx = -1
        min_diff = float('inf')
        
        for i, ts in enumerate(timestamps):
            diff = abs(ts - target_ts)
            if diff < min_diff:
                min_diff = diff
                best_idx = i
        
        # We want the match to be within 2 minutes to be considered accurate
        if best_idx != -1 and min_diff <= 120:
            return closes[best_idx]
            
    except Exception as e:
        logger.error(f"Error fetching historical price for {ticker}: {e}")
    return None

def backfill():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Target news items from the last 7 days that have missing performance data
    cutoff_time = (datetime.datetime.now() - datetime.timedelta(hours=168)).isoformat()
    
    cursor.execute('''
        SELECT id, ticker, timestamp, price_start, price_1m, price_5m, price_60m, price_24h
        FROM news_items 
        WHERE timestamp > ?
        AND (price_start IS NULL OR price_1m IS NULL OR price_5m IS NULL OR price_60m IS NULL OR price_24h IS NULL)
    ''', (cutoff_time,))
    
    items = cursor.fetchall()
    logger.info(f"Found {len(items)} items needing backfill.")
    
    for item in items:
        news_id = item['id']
        ticker = item['ticker']
        news_time = datetime.datetime.fromisoformat(item['timestamp'])
        
        # Define the target market open (9:31 AM ET) for the next market session after news
        # For weekend news, this is Monday 9:31 AM
        try:
            import zoneinfo
        except ImportError:
            from backports import zoneinfo
        tz = zoneinfo.ZoneInfo("America/New_York")
        news_time_et = news_time.astimezone(tz)
        
        # Calculate base_time (the first market minute the news could have been traded)
        market_open = news_time_et.replace(hour=9, minute=31, second=0, microsecond=0)
        market_close = news_time_et.replace(hour=16, minute=0, second=0, microsecond=0)

        if news_time_et.weekday() >= 5: # Weekend (Sat/Sun)
            days_ahead = 7 - news_time_et.weekday()
            base_time = market_open + datetime.timedelta(days=days_ahead)
        elif news_time_et < market_open:
            base_time = market_open
        elif news_time_et >= market_close:
            # After close, move to next day 9:31 AM
            base_time = market_open + datetime.timedelta(days=1)
            while base_time.weekday() >= 5:
                base_time += datetime.timedelta(days=1)
        else:
            # During market hours
            base_time = news_time_et
        
        logger.info(f"Backfilling {ticker} (News: {news_time_et.strftime('%Y-%m-%d %H:%M')}, Base: {base_time.strftime('%H:%M')})")
        
        # Check and update price_start
        if item['price_start'] is None:
            price = get_historical_price_at_time(ticker, base_time)
            if price:
                cursor.execute("UPDATE news_items SET price_start = ? WHERE id = ?", (price, news_id))
                logger.info(f"  - price_start: {price:.2f}")
        
        # Check and update price_1m, price_5m, price_60m, price_24h
        for val, unit, field in [(1, 'm', 'price_1m'), (5, 'm', 'price_5m'), (60, 'm', 'price_60m'), (24, 'h', 'price_24h')]:
            if item[field] is None:
                if unit == 'm':
                    target_time = base_time + datetime.timedelta(minutes=val)
                else:
                    target_time = base_time + datetime.timedelta(hours=val)
                # Don't try to backfill if target_time is in the future
                if target_time.timestamp() < datetime.datetime.now().timestamp():
                    price = get_historical_price_at_time(ticker, target_time)
                    if price:
                        cursor.execute(f"UPDATE news_items SET {field} = ? WHERE id = ?", (price, news_id))
                        logger.info(f"  - {field}: {price:.2f}")
        
        conn.commit()

if __name__ == "__main__":
    backfill()
