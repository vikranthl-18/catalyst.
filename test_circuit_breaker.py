
import sys
import os
sys.path.append(os.getcwd())
from backend.database import get_time_since_last_headline, get_db
import datetime

def test_silence():
    print("Testing News Silence Circuit Breaker...")
    ticker = "AAPL"
    
    # Check current time since last headline
    hours = get_time_since_last_headline(ticker)
    print(f"Hours since last {ticker} headline: {hours:.2f}h")
    
    if hours > 4:
        print("✓ Circuit breaker would trigger.")
    else:
        print("i News is recent, circuit breaker would NOT trigger.")

if __name__ == "__main__":
    test_silence()
