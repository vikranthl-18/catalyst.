
import os
import sys
import logging

# Set up logging to stdout
logging.basicConfig(level=logging.INFO)

# Ensure backend modules can be imported
sys.path.append(os.getcwd())

from backend.scheduler import monitor_open_trades

if __name__ == "__main__":
    print("🚀 Forcing Manual Trade Monitor Run...")
    monitor_open_trades()
    print("✅ Done.")
