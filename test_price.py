
from backend.stock_data import get_current_price

def test_price():
    ticker = "AAPL"
    price = get_current_price(ticker)
    print(f"Price for {ticker}: {price}")

if __name__ == "__main__":
    test_price()
