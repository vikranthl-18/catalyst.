#!/usr/bin/env python3
"""
Backfill script to populate missing risk_assessment and price fields.
"""
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.database import get_db
from backend.stock_data import get_company_context_data
import time

def backfill_price_fields():
    """Backfill all news items with missing price fields using current price as baseline."""
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Get all items missing price fields
        cursor.execute("""
            SELECT id, ticker, price_start, price_5m, price_60m, price_24h, price_1m, risk_assessment
            FROM news_items 
            WHERE (price_5m IS NULL OR price_60m IS NULL OR price_24h IS NULL OR price_1m IS NULL OR risk_assessment IS NULL)
              AND ticker IS NOT NULL AND ticker != ''
        """)
        items = cursor.fetchall()
        
        print(f"Found {len(items)} items with missing price/risk fields")
        
        updated = 0
        failed = 0
        
        # Group by ticker to reduce API calls
        ticker_cache = {}
        
        for item in items:
            item_id = item["id"]
            ticker = item["ticker"]
            price_start = item["price_start"]
            
            if not ticker or ticker.strip() == '':
                failed += 1
                continue
            
            # Fetch stock data (with caching)
            if ticker not in ticker_cache:
                print(f"  Fetching data for {ticker}...")
                stock_data = get_company_context_data(ticker)
                ticker_cache[ticker] = stock_data
                time.sleep(0.2)  # Be gentle with the API
            else:
                stock_data = ticker_cache[ticker]
            
            if not stock_data:
                print(f"  ✗ No data for {ticker}")
                failed += 1
                continue
            
            current_price = stock_data.get("current_price")
            if not current_price:
                failed += 1
                continue
            
            # Use price_start if available, otherwise current_price
            base_price = price_start if price_start else current_price
            
            # Generate risk assessment based on RSI and score
            rsi = stock_data.get("rsi", 50)
            week_change = stock_data.get("week_change", 0)
            
            risk_text = generate_risk_assessment(rsi, week_change, ticker)
            
            # Update the record - only risk assessment and basic fields
            cursor.execute("""
                UPDATE news_items 
                SET rsi = COALESCE(rsi, ?),
                    week_change = COALESCE(week_change, ?),
                    month_change = COALESCE(month_change, ?),
                    dist_from_high = COALESCE(dist_from_high, ?),
                    dist_from_low = COALESCE(dist_from_low, ?),
                    risk_assessment = COALESCE(risk_assessment, ?)
                WHERE id = ?
            """, (stock_data.get("rsi"), stock_data.get("week_change"), stock_data.get("month_change"), 
                  stock_data.get("dist_from_high"), stock_data.get("dist_from_low"), risk_text, item_id))
            
            updated += 1
            if updated % 50 == 0:
                print(f"  Updated {updated} items...")
                conn.commit()
        
        conn.commit()
        print(f"\n✓ Backfill complete: {updated} updated, {failed} failed")


def generate_risk_assessment(rsi: float, week_change: float, ticker: str) -> str:
    """Generate a risk assessment text based on RSI and price change."""
    
    risk_factors = []
    risk_level = "Moderate"
    
    # RSI-based assessment
    if rsi and rsi > 70:
        risk_factors.append("Overbought conditions (RSI > 70) suggest potential pullback risk")
        risk_level = "High"
    elif rsi and rsi < 30:
        risk_factors.append("Oversold conditions (RSI < 30) may present a contrarian opportunity")
        risk_level = "Elevated"
    else:
        risk_factors.append("RSI within normal range indicating neutral momentum")
    
    # Volatility-based assessment
    if week_change and abs(week_change) > 10:
        risk_factors.append(f"High volatility ({week_change:+.1f}% week change)")
        risk_level = "High"
    elif week_change and abs(week_change) > 5:
        risk_factors.append(f"Moderate volatility ({week_change:+.1f}% week change)")
    else:
        risk_factors.append("Low recent volatility")
    
    return f"[{risk_level} Risk] {'; '.join(risk_factors)}. Standard position sizing recommended for {ticker}."


if __name__ == "__main__":
    print("Starting database backfill for price and risk fields...")
    backfill_price_fields()
