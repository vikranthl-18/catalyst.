
import os
import sys
import datetime
import logging

# Ensure backend modules can be imported
sys.path.append(os.getcwd())

from backend.execution import execute_paper_trade
from backend.database import get_alpha_db

# Mock Logger
logging.basicConfig(level=logging.INFO)

def test_live_alpha_trigger():
    print("🧪 Starting Live Alpha Trigger Test...")
    
    # Simulate a high-conviction event
    mock_news = {
        "ticker": "TEST_LIVE",
        "entry_price": 150.0,
        "target_exit": 160.0,
        "stop_loss": 145.0,
        "news_id": 99999,
        "category": "Test Event",
        "score": 85,
        "side": "BULLISH",
        "rsi": 45.5,
        "risk_assessment": "Live Verification Test",
        "market_mood": "Neutral",
        "title": "Verification Script Trigger",
        "week_change": 1.5,
        "month_change": 3.2,
        "dist_from_high": 2.0,
        "dist_from_low": 5.0,
        "selected_timeframe": "1-day"
    }
    
    print(f"📡 Triggering Mock Trade for {mock_news['ticker']}...")
    success = execute_paper_trade(
        ticker=mock_news["ticker"],
        entry_price=mock_news["entry_price"],
        target_exit=mock_news["target_exit"],
        stop_loss=mock_news["stop_loss"],
        news_id=mock_news["news_id"],
        news_category=mock_news["category"],
        news_score=mock_news["score"],
        side=mock_news["side"],
        rsi=mock_news["rsi"],
        risk_assessment=mock_news["risk_assessment"],
        market_mood=mock_news["market_mood"],
        title=mock_news["title"],
        week_change=mock_news["week_change"],
        month_change=mock_news["month_change"],
        dist_from_high=mock_news["dist_from_high"],
        dist_from_low=mock_news["dist_from_low"],
        selected_timeframe=mock_news["selected_timeframe"]
    )
    
    if success:
        print("✅ execute_paper_trade returned True.")
    else:
        print("❌ execute_paper_trade returned False.")
        return

    # Verify Database State
    print("🔍 Verifying AlphaVault state...")
    with get_alpha_db() as conn:
        row = conn.execute("SELECT * FROM alpha_trades WHERE ticker = 'TEST_LIVE' ORDER BY id DESC LIMIT 1").fetchone()
        
        if row:
            status = row['status']
            ts = row['timestamp']
            print(f"📝 Trade Found! ID: {row['id']}")
            print(f"   Status: {status}")
            print(f"   Timestamp: {ts}")
            
            # Since it's 18:00 PM, we expect PENDING
            now_hour = datetime.datetime.now().hour
            if now_hour >= 16 or now_hour < 9:
                if status == 'PENDING':
                    print("✅ CORRECT: Trade is PENDING due to After-Hours.")
                else:
                    print(f"⚠️ WARNING: Expected PENDING, but got {status}.")
            else:
                if status == 'OPEN':
                    print("✅ CORRECT: Trade is OPEN (Market Hours).")
                else:
                    print(f"⚠️ WARNING: Expected OPEN, but got {status}.")
                    
            # Cleanup
            conn.execute("DELETE FROM alpha_trades WHERE id = ?", (row['id'],))
            conn.commit()
            print("🧹 Cleanup complete.")
        else:
            print("❌ ERROR: Trade not found in database.")

if __name__ == "__main__":
    test_live_alpha_trigger()
