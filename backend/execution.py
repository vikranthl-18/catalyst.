
import os
import requests
import logging
import datetime
from backend.database import get_alpha_db
from backend.stock_data import get_market_status, get_next_market_open

logger = logging.getLogger("Catalyst.Execution")

def send_alpaca_order(ticker: str, side: str, notional: float = 100.0) -> bool:
    """Submits a paper trading order to Alpaca REST API if credentials exist."""
    api_key = os.getenv("ALPACA_API_KEY")
    secret_key = os.getenv("ALPACA_SECRET_KEY")
    base_url = os.getenv("ALPACA_BASE_URL", "https://paper-api.alpaca.markets")

    if not api_key or not secret_key:
        logger.debug("Alpaca credentials not configured. Using internal paper trade simulator.")
        return False

    url = f"{base_url.rstrip('/')}/v2/orders"
    headers = {
        "APCA-API-KEY-ID": api_key,
        "APCA-API-SECRET-KEY": secret_key,
        "Content-Type": "application/json"
    }
    payload = {
        "symbol": ticker,
        "notional": f"{notional:.2f}",
        "side": "buy" if side.upper() == "BULLISH" else "sell",
        "type": "market",
        "time_in_force": "day"
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=5)
        if response.status_code in [200, 201]:
            logger.info(f"🟢 [ALPACA ORDER SUBMITTED] {side} ${notional} of {ticker}")
            return True
        else:
            logger.warning(f"⚠️ [ALPACA ORDER REJECTED] {response.status_code}: {response.text}")
            return False
    except Exception as e:
        logger.error(f"❌ [ALPACA ORDER ERROR] {e}")
        return False

def execute_paper_trade(ticker: str, entry_price: float, target_exit: float, stop_loss: float, news_id: int, news_category: str, news_score: int, side: str = 'BULLISH', rsi: float = None, risk_assessment: str = None, market_mood: str = None, title: str = None, week_change: float = None, month_change: float = None, dist_from_high: float = None, dist_from_low: float = None, selected_timeframe: str = None):
    """
    Executes a simulated $100 notional market order.
    Logs the trade to the alpha_trades table in AlphaVault.
    If market is closed, sets status to 'PENDING' and defers timestamp to Next Open.
    """
    market = get_market_status()
    is_open = market["is_open"]
    
    timestamp = datetime.datetime.now()
    status = 'OPEN'
    
    if not is_open:
        # Defer entry to next market open
        next_open = get_next_market_open()
        timestamp = next_open
        status = 'PENDING'
        logger.info(f"Market Closed. Deferring Alpha Trade for {ticker} until {next_open}")

    # For PENDING trades, we use the *current* pricing as a placeholder, 
    # but strictly speaking, the REAL entry price will be updated at open.
    # We proceed with insertion but mark it PENDING.
    
    if (not entry_price or entry_price <= 0) and status == 'OPEN':
        logger.warning(f"Invalid entry price for {ticker}: {entry_price}. Skipping trade.")
        return False

    notional = 100.0
    # Quantity is placeholder if Pending
    quantity = notional / entry_price if entry_price > 0 else 0 
    
    timestamp_str = timestamp.strftime("%Y-%m-%d %H:%M:%S")

    try:
        with get_alpha_db() as conn:
            conn.execute('''
                INSERT INTO alpha_trades (
                    ticker, side, entry_price, target_exit, stop_loss, notional_dollars, quantity, status, news_id, news_category, news_score, timestamp, rsi, risk_assessment, market_mood, title, week_change, month_change, dist_from_high, dist_from_low, selected_timeframe
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (ticker, side, entry_price, target_exit, stop_loss, notional, quantity, status, news_id, news_category, news_score, timestamp_str, rsi, risk_assessment, market_mood, title, week_change, month_change, dist_from_high, dist_from_low, selected_timeframe))
            conn.commit()
            
        if status == 'OPEN':
            logger.info(f"🚀 [PAPER TRADE] {side} $100 Notional for {ticker} @ ${entry_price:.2f} (Qty: {quantity:.4f})")
            send_alpaca_order(ticker, side, notional)
        else:
            logger.info(f"⏳ [PENDING TRADE] {side} for {ticker} queued for Market Open ({timestamp_str})")
            
        return True
    except Exception as e:
        logger.error(f"Failed to execute paper trade for {ticker}: {e}")
        return False

def get_open_trades():
    """Returns a list of all currently open paper trades from AlphaVault."""
    with get_alpha_db() as conn:
        rows = conn.execute("SELECT * FROM alpha_trades WHERE status = 'OPEN'").fetchall()
        return [dict(r) for r in rows]

def is_trade_active(ticker: str) -> bool:
    """Checks if there is an active (OPEN or PENDING) trade for a ticker."""
    with get_alpha_db() as conn:
        row = conn.execute(
            "SELECT id FROM alpha_trades WHERE ticker = ? AND status IN ('OPEN', 'PENDING') LIMIT 1", 
            (ticker,)
        ).fetchone()
        return row is not None

def get_active_trade(ticker: str) -> dict:
    """Returns the most recent active (OPEN or PENDING) trade for a ticker."""
    with get_alpha_db() as conn:
        row = conn.execute(
            "SELECT * FROM alpha_trades WHERE ticker = ? AND status IN ('OPEN', 'PENDING') ORDER BY id DESC LIMIT 1", 
            (ticker,)
        ).fetchone()
        return dict(row) if row else None

def update_trade_stop_loss(trade_id: int, new_stop_loss: float):
    """Updates the stop loss price for an existing trade."""
    with get_alpha_db() as conn:
        conn.execute(
            "UPDATE alpha_trades SET stop_loss = ? WHERE id = ?", 
            (new_stop_loss, trade_id)
        )
        conn.commit()
    logger.info(f"🛡️ [STOP LOSS UPDATED] Trade ID: {trade_id} | New Stop: ${new_stop_loss:.2f}")

def close_trade(trade_id: int, exit_price: float, points: int):
    """Closes an open paper trade with an exit price and calculated points."""
    exit_timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_alpha_db() as conn:
        conn.execute('''
            UPDATE alpha_trades 
            SET status = 'CLOSED', exit_price = ?, points = ?, exit_timestamp = ?
            WHERE id = ?
        ''', (exit_price, points, exit_timestamp, trade_id))
        conn.commit()
    
    logger.info(f"🏁 [TRADE CLOSED] ID: {trade_id} | Exit: ${exit_price:.2f} | Points: {points}")
    
    # Update Statistics in AlphaVault
    try:
        from backend.learning import update_alpha_statistics
        update_alpha_statistics(trade_id)
    except Exception as e:
        logger.error(f"Failed to update alpha statistics for trade {trade_id}: {e}")
