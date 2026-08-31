
import sqlite3
import os
import sys
import datetime

# Ensure backend modules can be imported
sys.path.append(os.getcwd())

from backend.database import get_db, get_alpha_db, init_db
from backend.learning import calculate_trade_points, update_alpha_statistics

def backfill_alpha_history():
    print("🚀 Starting Comprehensive Alpha Backfill...")
    
    # Ensure databases are initialized
    init_db()
    
    # 1. Connect to both databases
    with get_db() as conn_cat, get_alpha_db() as conn_alpha:
        conn_cat.row_factory = sqlite3.Row
        conn_alpha.row_factory = sqlite3.Row
        
        # A. Migrate existing trade_performance records first
        print("Migrating existing trade_performance records...")
        try:
            legacy_trades = conn_cat.execute("SELECT * FROM trade_performance").fetchall()
            for data in legacy_trades:
                exists = conn_alpha.execute("SELECT id FROM alpha_trades WHERE ticker = ? AND timestamp = ?", (data['ticker'], data['timestamp'])).fetchone()
                if not exists:
                    # Row objects don't support .get(), convert to dict first or use ternary
                    side = data['side'] if 'side' in data.keys() else 'BULLISH'
                    conn_alpha.execute('''
                        INSERT INTO alpha_trades (
                            ticker, side, entry_price, target_exit, stop_loss, notional_dollars, quantity, status, exit_price, points, news_id, news_category, news_score, timestamp, exit_timestamp
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (data['ticker'], side, data['entry_price'], data['target_exit'], data['stop_loss'], data['notional_dollars'], data['quantity'], data['status'], data['exit_price'], data['points'], data['news_id'], data['news_category'], data['news_score'], data['timestamp'], data['exit_timestamp']))
        except sqlite3.OperationalError:
            print("No legacy trade_performance table.")

        # B. Backfill from news_items (The "Missing Half")
        print("Scanning news_items for high-sentiment candidates...")
        candidates = conn_cat.execute('''
            SELECT id, ticker, score, category, price_start, price_24h, target_exit, stop_loss, timestamp 
            FROM news_items 
            WHERE (score >= 75 OR score <= 25) 
            AND price_start > 0 
            AND price_24h > 0
        ''').fetchall()
        
        print(f"Found {len(candidates)} high-impact news items with valid price data. Backfilling trades...")
        
        backfilled_count = 0
        for item in candidates:
            # Check if this news_id already has a trade
            exists = conn_alpha.execute("SELECT id FROM alpha_trades WHERE news_id = ?", (item['id'],)).fetchone()
            if exists:
                continue
                
            side = 'BULLISH' if item['score'] >= 75 else 'BEARISH'
            entry_p = item['price_start']
            exit_p = item['price_24h']
            def safe_float(val):
                try: return float(val) if val is not None else 0.0
                except: return 0.0

            target = safe_float(item['target_exit'])
            if target <= 0:
                target = (entry_p * 1.05 if side == 'BULLISH' else entry_p * 0.95)
            
            stop = safe_float(item['stop_loss'])
            if stop <= 0:
                stop = (entry_p * 0.95 if side == 'BULLISH' else entry_p * 1.05)
            
            notional = 100.0
            quantity = notional / entry_p
            
            # Use game logic to calculate points
            pts = calculate_trade_points(entry_p, exit_p, target, stop, side=side)
            
            # If it didn't hit target/stop in 24h, it's a stagnant timeout exit
            # (Simplification: if it didn't hit profit/stop, it exited at price_24h)
            
            conn_alpha.execute('''
                INSERT INTO alpha_trades (
                    ticker, side, entry_price, target_exit, stop_loss, notional_dollars, 
                    quantity, status, exit_price, points, news_id, news_category, 
                    news_score, timestamp, exit_timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                item['ticker'], side, entry_p, target, stop, notional, 
                quantity, 'CLOSED', exit_p, pts, item['id'], item['category'], 
                item['score'], item['timestamp'], item['timestamp'] # Using news timestamp as exit for simplicity in backfill
            ))
            backfilled_count += 1
            
            if backfilled_count % 50 == 0:
                print(f"  ... {backfilled_count} trades backfilled")
        
        conn_alpha.commit()
        print(f"✓ Successfully backfilled {backfilled_count} missing trades to AlphaVault.")

    # 3. Clean and Update Statistics
    print("Refreshing AlphaVault statistics...")
    with get_alpha_db() as conn_alpha:
        # Clear existing aggregated stats to prevent double-counting
        conn_alpha.execute("DELETE FROM daily_metrics")
        conn_alpha.execute("DELETE FROM category_performance")
        conn_alpha.execute("DELETE FROM score_accuracy")
        conn_alpha.commit()
        
        conn_alpha.row_factory = sqlite3.Row
        closed_trades = conn_alpha.execute("SELECT id FROM alpha_trades WHERE status = 'CLOSED'").fetchall()
        for t in closed_trades:
            update_alpha_statistics(t['id'])
    
    print("✨ Alpha Database Reconstruction Complete.")

if __name__ == "__main__":
    backfill_alpha_history()
