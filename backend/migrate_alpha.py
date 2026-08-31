
import sqlite3
import os
import sys

# Ensure backend modules can be imported
sys.path.append(os.getcwd())

from backend.database import get_db, get_alpha_db, init_db
from backend.learning import update_alpha_statistics

def migrate_alpha_data():
    print("🚀 Starting Alpha Data Migration...")
    
    # Ensure databases are initialized
    init_db()
    
    # 1. Connect to both databases
    with get_db() as conn_cat, get_alpha_db() as conn_alpha:
        conn_cat.row_factory = sqlite3.Row
        conn_alpha.row_factory = sqlite3.Row
        
        # 2. Fetch existing trades from catalyst.db
        print("Reading legacy trade_performance table from catalyst.db...")
        try:
            legacy_trades = conn_cat.execute("SELECT * FROM trade_performance").fetchall()
        except sqlite3.OperationalError:
            print("No legacy trade_performance table found in catalyst.db. Skipping migration.")
            return

        print(f"Found {len(legacy_trades)} legacy trades. Migrating to AlphaVault...")
        
        migrated_count = 0
        for row in legacy_trades:
            data = dict(row)
            # Check if this record already exists in alpha_vault (by ticker and timestamp)
            exists = conn_alpha.execute(
                "SELECT id FROM alpha_trades WHERE ticker = ? AND timestamp = ?", 
                (data['ticker'], data['timestamp'])
            ).fetchone()
            
            if not exists:
                conn_alpha.execute('''
                    INSERT INTO alpha_trades (
                        ticker, side, entry_price, target_exit, stop_loss, notional_dollars, 
                        quantity, status, exit_price, points, news_id, news_category, 
                        news_score, timestamp, exit_timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    data['ticker'], data.get('side', 'BULLISH'), data['entry_price'], 
                    data['target_exit'], data['stop_loss'], data['notional_dollars'], 
                    data['quantity'], data['status'], data['exit_price'], data['points'], 
                    data['news_id'], data['news_category'], data['news_score'], 
                    data['timestamp'], data['exit_timestamp']
                ))
                migrated_count += 1
        
        conn_alpha.commit()
        print(f"✓ Successfully migrated {migrated_count} records.")

    # 3. Re-calculate statistics for all closed trades in AlphaVault
    print("Re-calculating AlphaVault statistics...")
    with get_alpha_db() as conn_alpha:
        conn_alpha.row_factory = sqlite3.Row
        closed_trades = conn_alpha.execute("SELECT id FROM alpha_trades WHERE status = 'CLOSED'").fetchall()
        for t in closed_trades:
            update_alpha_statistics(t['id'])
    
    print("✨ Migration and Statistics update complete.")

if __name__ == "__main__":
    migrate_alpha_data()
