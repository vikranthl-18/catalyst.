
import sys
import os
import logging
import datetime

# Add current directory to path
sys.path.append(os.getcwd())

# Configure logging to stdout
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

def run_manual_maintenance():
    from backend.scheduler import monitor_open_trades
    from backend.database import get_alpha_db
    
    print("--- STARTING MANUAL MAINTENANCE ---")
    
    # 1. Check counts before
    with get_alpha_db() as conn:
        pending_count = conn.execute("SELECT COUNT(*) FROM alpha_trades WHERE status = 'PENDING'").fetchone()[0]
        open_count = conn.execute("SELECT COUNT(*) FROM alpha_trades WHERE status = 'OPEN'").fetchone()[0]
        print(f"Before: Pending={pending_count}, Open={open_count}")
    
    # 2. Run the monitor function once
    print("Running monitor_open_trades()...")
    monitor_open_trades()
    
    # 3. Check counts after
    with get_alpha_db() as conn:
        pending_count = conn.execute("SELECT COUNT(*) FROM alpha_trades WHERE status = 'PENDING'").fetchone()[0]
        open_count = conn.execute("SELECT COUNT(*) FROM alpha_trades WHERE status = 'OPEN'").fetchone()[0]
        closed_count = conn.execute("SELECT COUNT(*) FROM alpha_trades WHERE status = 'CLOSED' AND date(exit_timestamp) = date('now')").fetchone()[0]
        print(f"After: Pending={pending_count}, Open={open_count}, Closed Today={closed_count}")
    
    print("--- MAINTENANCE COMPLETE ---")

if __name__ == "__main__":
    run_manual_maintenance()
