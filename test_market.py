
try:
    import zoneinfo
except ImportError:
    from backports import zoneinfo
from backend.stock_data import get_next_market_open
from datetime import datetime, timedelta

def test_market_open():
    tz = zoneinfo.ZoneInfo("America/New_York")
    
    # Test case: Before open on a business day (Jan 27 2026 is Tuesday)
    mock_now = datetime(2026, 1, 27, 8, 13, tzinfo=tz)
    
    # We need to monkeypatch datetime.now
    import backend.stock_data
    
    # Instead of monkeypatching the class, let's just test the logic inside if possible
    # Actually, the logic is tied to datetime.now()
    
    # Let's try to just run it and see what happens with current time
    res = get_next_market_open()
    print(f"Current System Time: {datetime.now()}")
    print(f"Next Open Calculated: {res}")

if __name__ == "__main__":
    test_market_open()
