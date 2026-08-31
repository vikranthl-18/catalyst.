
import os
import sys
import logging

# Set up logging to stdout
logging.basicConfig(level=logging.INFO)

# Ensure backend modules can be imported
sys.path.append(os.getcwd())

from backend.scheduler import monitor_tickers

if __name__ == "__main__":
    print("🚀 Forcing Manual News Scour and Notification...")
    monitor_tickers()
    print("✅ Done.")
