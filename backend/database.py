import sqlite3
import os
import datetime
import logging
from typing import List, Dict, Optional

DB_PATH = os.path.join(os.path.dirname(__file__), "catalyst.db")
ALPHA_DB_PATH = os.path.join(os.path.dirname(__file__), "alpha_vault.db")
logger = logging.getLogger("Catalyst.Database")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_alpha_db():
    conn = sqlite3.connect(ALPHA_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes the SQLite database with required tables."""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Users Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                email TEXT PRIMARY KEY,
                phone TEXT,
                password_hash TEXT,
                google_id TEXT,
                notifications_enabled INTEGER DEFAULT 1
            )
        ''')
        
        # Watchlists Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS watchlists (
                user_email TEXT,
                ticker TEXT,
                strategy TEXT,
                timeframe TEXT DEFAULT '1-week',
                PRIMARY KEY (user_email, ticker),
                FOREIGN KEY (user_email) REFERENCES users(email)
            )
        ''')
        
        # News Items Table with Performance Tracking
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS news_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT,
                title TEXT,
                summary TEXT,
                score INTEGER,
                category TEXT,
                advice_stocks TEXT,
                advice_options TEXT,
                timestamp TEXT,
                price_start REAL,
                price_1m REAL,
                price_5m REAL,
                price_60m REAL,
                price_24h REAL,
                week_change REAL,
                month_change REAL,
                dist_from_high REAL,
                dist_from_low REAL,
                target_entry REAL,
                target_exit REAL,
                stop_loss REAL,
                rsi REAL,
                selected_timeframe TEXT,
                is_cluster INTEGER DEFAULT 0,
                risk_assessment TEXT,
                UNIQUE(ticker, title)
            )
        ''')

        # Trade Performance Table (Alpha Testing Phase)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trade_performance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT,
                side TEXT DEFAULT 'BULLISH', -- BULLISH (Calls), BEARISH (Puts)
                entry_price REAL,
                target_exit REAL,
                stop_loss REAL,
                notional_dollars REAL DEFAULT 100.0,
                quantity REAL,
                status TEXT DEFAULT 'OPEN', -- OPEN, CLOSED
                exit_price REAL,
                points INTEGER DEFAULT 0,
                news_id INTEGER,
                news_category TEXT,
                news_score INTEGER,
                timestamp TEXT,
                exit_timestamp TEXT,
                FOREIGN KEY (news_id) REFERENCES news_items(id)
            )
        ''')
        
        # Migration columns
        new_cols = [
            ("price_1m", "REAL"),
            ("price_5m", "REAL"),
            ("price_60m", "REAL"),
            ("price_24h", "REAL"),
            ("week_change", "REAL"),
            ("month_change", "REAL"),
            ("dist_from_high", "REAL"),
            ("dist_from_low", "REAL"),
            ("target_entry", "REAL"),
            ("target_exit", "REAL"),
            ("stop_loss", "REAL"),
            ("rsi", "REAL"),
            ("selected_timeframe", "TEXT"),
            ("is_cluster", "INTEGER DEFAULT 0"),
            ("risk_assessment", "TEXT")
        ]
        
        # Watchlists timeframe migration
        try:
            cursor.execute("SELECT timeframe FROM watchlists LIMIT 1")
        except sqlite3.OperationalError:
            cursor.execute("ALTER TABLE watchlists ADD COLUMN timeframe TEXT DEFAULT '1-week'")
        
        # Users table migration for auth and settings columns
        users_new_cols = [("password_hash", "TEXT"), ("google_id", "TEXT"), ("notifications_enabled", "INTEGER DEFAULT 1")]
        for col_name, col_type in users_new_cols:
            try:
                cursor.execute(f"SELECT {col_name} FROM users LIMIT 1")
            except sqlite3.OperationalError:
                try:
                    cursor.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_type}")
                except Exception as e:
                    logger.error(f"Users migration failed for {col_name}: {e}")
        
        # Trade Performance migration
        try:
            cursor.execute("SELECT side FROM trade_performance LIMIT 1")
        except sqlite3.OperationalError:
            cursor.execute("ALTER TABLE trade_performance ADD COLUMN side TEXT DEFAULT 'BULLISH'")
            
        for col_name, col_type in new_cols:
            try:
                # Check if column exists
                cursor.execute(f"SELECT {col_name} FROM news_items LIMIT 1")
            except sqlite3.OperationalError:
                # Add if missing
                try:
                    cursor.execute(f"ALTER TABLE news_items ADD COLUMN {col_name} {col_type}")
                except Exception as e:
                    logger.error(f"Migration failed for {col_name}: {e}")
        conn.commit()
            
    # --- Initialize AlphaVault (Dedicated Testing DB) ---
    with get_alpha_db() as conn:
        cursor = conn.cursor()
        
        # Primary Trade Log
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alpha_trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT,
                side TEXT DEFAULT 'BULLISH',
                entry_price REAL,
                target_exit REAL,
                stop_loss REAL,
                notional_dollars REAL DEFAULT 100.0,
                quantity REAL,
                status TEXT DEFAULT 'OPEN',
                exit_price REAL,
                points INTEGER DEFAULT 0,
                news_id INTEGER,
                news_category TEXT,
                news_score INTEGER,
                news_score INTEGER,
                news_score INTEGER,
                timestamp TEXT,
                exit_timestamp TEXT,
                rsi REAL, -- Snapshot of RSI at entry
                risk_assessment TEXT, -- Snapshot of AI reasoning
                market_mood TEXT, -- Snapshot of SPY/Macro state
                title TEXT, -- Headline snapshot
                week_change REAL,
                month_change REAL,
                dist_from_high REAL,
                dist_from_low REAL,
                selected_timeframe TEXT
            )
        ''')
        
        # Migration for AlphaVault: Add new columns if they don't exist
        alpha_cols = [
            ("rsi", "REAL"),
            ("risk_assessment", "TEXT"),
            ("market_mood", "TEXT"),
            ("title", "TEXT"),
            ("week_change", "REAL"),
            ("month_change", "REAL"),
            ("dist_from_high", "REAL"),
            ("dist_from_low", "REAL"),
            ("selected_timeframe", "TEXT")
        ]
        for col_name, col_type in alpha_cols:
            try:
                cursor.execute(f"SELECT {col_name} FROM alpha_trades LIMIT 1")
            except sqlite3.OperationalError:
                try:
                    cursor.execute(f"ALTER TABLE alpha_trades ADD COLUMN {col_name} {col_type}")
                except Exception as e:
                    logger.error(f"AlphaVault migration failed for {col_name}: {e}")
        
        # Ensure total_points exists in global_performance
        try:
            cursor.execute("SELECT total_points FROM global_performance LIMIT 1")
        except sqlite3.OperationalError:
            cursor.execute("ALTER TABLE global_performance ADD COLUMN total_points INTEGER DEFAULT 0")

        # Daily Aggregated Metrics
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_metrics (
                date TEXT PRIMARY KEY,
                total_trades INTEGER,
                win_count INTEGER,
                total_points INTEGER,
                avg_profit_pct REAL
            )
        ''')
        
        # Category-Specific Performance
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS category_performance (
                category TEXT PRIMARY KEY,
                total_trades INTEGER DEFAULT 0,
                win_count INTEGER DEFAULT 0,
                total_points INTEGER DEFAULT 0,
                best_trade_id INTEGER,
                worst_trade_id INTEGER
            )
        ''')
        
        # Sentiment-Accuracy Correlation
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS score_accuracy (
                score_bucket TEXT PRIMARY KEY, -- 0-25, 25-50, etc.
                prediction_matches INTEGER DEFAULT 0, -- news moved in correct way
                prediction_misses INTEGER DEFAULT 0
            )
        ''')
        
        # Global Aggregate Stats (Singleton Row)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS global_performance (
                id INTEGER PRIMARY KEY CHECK (id = 1), -- Singleton Row
                total_trades INTEGER DEFAULT 0,
                total_wins INTEGER DEFAULT 0,
                curr_win_rate_pct REAL DEFAULT 0.0,
                total_pnl_dollars REAL DEFAULT 0.0,
                total_invested_dollars REAL DEFAULT 0.0,
                total_points INTEGER DEFAULT 0,
                curr_roi_pct REAL DEFAULT 0.0,
                updated_at TEXT
            )
        ''')
        # Ensure the singleton row exists
        cursor.execute("INSERT OR IGNORE INTO global_performance (id) VALUES (1)")
        
        conn.commit()
    logger.info("Database initialized successfully.")

# Initialize on import
init_db()

def add_user(email: str, phone: str = None, password_hash: str = None, google_id: str = None):
    with get_db() as conn:
        conn.execute('''
            INSERT INTO users (email, phone, password_hash, google_id) VALUES (?, ?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET 
                phone = COALESCE(excluded.phone, users.phone),
                password_hash = COALESCE(excluded.password_hash, users.password_hash),
                google_id = COALESCE(excluded.google_id, users.google_id)
        ''', (email, phone, password_hash, google_id))

def get_user_by_email(email: str):
    """Get user by email without watchlist for auth purposes."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        return dict(row) if row else None

def update_user_phone(email: str, phone: str):
    """Update only the phone number for a user."""
    with get_db() as conn:
        conn.execute("UPDATE users SET phone = ? WHERE email = ?", (phone, email))

def get_user(email: str):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if row:
            user = dict(row)
            # Fetch watchlist
            watchlist = conn.execute("SELECT ticker, strategy, timeframe FROM watchlists WHERE user_email = ?", (email,)).fetchall()
            user["watchlist"] = [dict(r) for r in watchlist]
            return user
    return None

def get_all_users() -> Dict:
    users = {}
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM users").fetchall()
        for row in rows:
            email = row["email"]
            users[email] = dict(row)
            watchlist = conn.execute("SELECT ticker, strategy, timeframe FROM watchlists WHERE user_email = ?", (email,)).fetchall()
            users[email]["watchlist"] = [dict(r) for r in watchlist]
    return users

def add_to_watchlist(email: str, ticker: str, strategy: str = "OPTIONS", timeframe: str = "1-week"):
    with get_db() as conn:
        conn.execute('''
            INSERT INTO watchlists (user_email, ticker, strategy, timeframe) VALUES (?, ?, ?, ?)
            ON CONFLICT(user_email, ticker) DO UPDATE SET 
                strategy = excluded.strategy,
                timeframe = excluded.timeframe
        ''', (email, ticker.upper(), strategy, timeframe))

def remove_from_watchlist(email: str, ticker: str):
    with get_db() as conn:
        conn.execute("DELETE FROM watchlists WHERE user_email = ? AND ticker = ?", (email, ticker.upper()))

def get_unique_watched_tickers() -> List[str]:
    with get_db() as conn:
        rows = conn.execute("SELECT DISTINCT ticker FROM watchlists").fetchall()
        return [row["ticker"] for row in rows]

def is_news_processed(title: str) -> bool:
    with get_db() as conn:
        row = conn.execute("SELECT 1 FROM news_items WHERE title = ?", (title,)).fetchone()
        return row is not None

def save_news_item(item: Dict) -> int:
    """Saves a news item and returns its ID. Only saves if score is outside 31-69 range."""
    score = item.get("score", 50)
    # Strictly save/track only if in the 1-30 or 70-100 range (User requirement)
    if not (score <= 30 or score >= 70):
        # logger.info(f"Skipping neutral news item (Score: {score}): {item.get('title')[:50]}...")
        return -1
    
    with get_db() as conn:
        cursor = conn.cursor()
        try:
            old_row = conn.execute("SELECT id FROM news_items WHERE ticker = ? AND title = ?", (item["ticker"], item["title"])).fetchone()
            action = "UPDATING" if old_row else "INSERTING"
            
            logger.info(f"DB {action}: {item['ticker']} - {item['title'][:50]}")
            
            cursor.execute('''
                INSERT INTO news_items (
                    ticker, title, summary, score, category, 
                    advice_stocks, advice_options, timestamp, price_start,
                    price_1m, price_5m, price_60m, price_24h,
                    week_change, month_change, dist_from_high, dist_from_low,
                    target_entry, target_exit, stop_loss, rsi, selected_timeframe, is_cluster, risk_assessment
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ticker, title) DO UPDATE SET
                    score = excluded.score,
                    category = excluded.category,
                    advice_stocks = excluded.advice_stocks,
                    advice_options = excluded.advice_options,
                    price_start = COALESCE(news_items.price_start, excluded.price_start),
                    week_change = COALESCE(news_items.week_change, excluded.week_change),
                    month_change = COALESCE(news_items.month_change, excluded.month_change),
                    dist_from_high = COALESCE(news_items.dist_from_high, excluded.dist_from_high),
                    dist_from_low = COALESCE(news_items.dist_from_low, excluded.dist_from_low),
                    target_entry = CASE WHEN excluded.target_entry > 0 THEN excluded.target_entry ELSE news_items.target_entry END,
                    target_exit = CASE WHEN excluded.target_exit > 0 THEN excluded.target_exit ELSE news_items.target_exit END,
                    stop_loss = CASE WHEN excluded.stop_loss > 0 THEN excluded.stop_loss ELSE news_items.stop_loss END,
                    rsi = COALESCE(news_items.rsi, excluded.rsi),
                    selected_timeframe = excluded.selected_timeframe,
                    is_cluster = excluded.is_cluster,
                    risk_assessment = excluded.risk_assessment,
                    timestamp = excluded.timestamp
            ''', (
                item["ticker"], item["title"], item.get("summary", ""),
                score, item.get("category", "Neutral"),
                item.get("advice_stocks", ""), item.get("advice_options", ""),
                item.get("timestamp", datetime.datetime.now().isoformat()),
                item.get("price_start"),
                item.get("price_1m"), item.get("price_5m"), item.get("price_60m"), item.get("price_24h"),
                item.get("week_change"), item.get("month_change"),
                item.get("dist_from_high"), item.get("dist_from_low"),
                item.get("target_entry"), item.get("target_exit"),
                item.get("stop_loss"),
                item.get("rsi"), item.get("selected_timeframe"), item.get("is_cluster", 0),
                item.get("risk_assessment")
            ))
            conn.commit()
            return cursor.lastrowid
        except Exception as e:
            logger.error(f"Error saving news item: {e}")
            return -1

def update_news_performance(news_id: int, field: str, price: float):
    """Updates price_start, price_1m, price_5m, price_60m, or price_24h for a news item."""
    if field not in ["price_start", "price_1m", "price_5m", "price_60m", "price_24h"]:
        return
    
    with get_db() as conn:
        conn.execute(f"UPDATE news_items SET {field} = ? WHERE id = ?", (price, news_id))

def get_historical_stats(target_score: int):
    """
    Fetches historical performance for a given score +/- 1 range.
    Returns average % move for 5m, 60m, 24h.
    """
    with get_db() as conn:
        rows = conn.execute('''
            SELECT price_start, price_1m, price_5m, price_60m, price_24h 
            FROM news_items 
            WHERE score BETWEEN ? AND ?
            AND price_start IS NOT NULL
        ''', (target_score - 1, target_score + 1)).fetchall()
        
        if not rows:
            return None
            
        moves = {"1m": [], "5m": [], "60m": [], "24h": []}
        for r in rows:
            start = r["price_start"]
            if r["price_1m"]: moves["1m"].append((r["price_1m"] - start) / start)
            if r["price_5m"]: moves["5m"].append((r["price_5m"] - start) / start)
            if r["price_60m"]: moves["60m"].append((r["price_60m"] - start) / start)
            if r["price_24h"]: moves["24h"].append((r["price_24h"] - start) / start)
            
        return {
            "avg_1m": sum(moves["1m"]) / len(moves["1m"]) if moves["1m"] else 0,
            "avg_5m": sum(moves["5m"]) / len(moves["5m"]) if moves["5m"] else 0,
            "avg_60m": sum(moves["60m"]) / len(moves["60m"]) if moves["60m"] else 0,
            "avg_24h": sum(moves["24h"]) / len(moves["24h"]) if moves["24h"] else 0,
            "sample_size": len(rows)
        }

def get_historical_benchmarks():
    """Returns a summary of historical performance by score buckets for AI context."""
    buckets = [
        ("Extreme Bearish", 0, 15),
        ("Bearish", 16, 30),
        ("Neutral", 31, 69),
        ("Bullish", 70, 85),
        ("Extreme Bullish", 86, 100)
    ]
    
    summary = "HISTORICAL MARKET RESPONSE BENCHMARKS:\n"
    for name, low, high in buckets:
        stats = None
        with get_db() as conn:
            rows = conn.execute('''
                SELECT price_start, price_1m, price_5m, price_60m, price_24h 
                FROM news_items 
                WHERE score BETWEEN ? AND ?
                AND price_start IS NOT NULL
            ''', (low, high)).fetchall()
            
            if rows:
                moves = {"1m": [], "5m": [], "60m": [], "24h": []}
                for r in rows:
                    start = r["price_start"]
                    if r["price_1m"]: moves["1m"].append((r["price_1m"] - start) / start)
                    if r["price_5m"]: moves["5m"].append((r["price_5m"] - start) / start)
                    if r["price_60m"]: moves["60m"].append((r["price_60m"] - start) / start)
                    if r["price_24h"]: moves["24h"].append((r["price_24h"] - start) / start)
                
                avg_60m = sum(moves["60m"]) / len(moves["60m"]) if moves["60m"] else 0
                avg_24h = sum(moves["24h"]) / len(moves["24h"]) if moves["24h"] else 0
                summary += f"- {name} (Score {low}-{high}): Avg Move 60m: {avg_60m*100:+.2f}%, 24h: {avg_24h*100:+.2f}% ({len(rows)} samples)\n"
            else:
                summary += f"- {name} (Score {low}-{high}): No data yet\n"
    
    return summary

def get_score_performance_feedback(limit: int = 10):
    """
    Identifies past 'misses' where assigned score did not match 24h performance.
    Used to teach the AI to be stricter/more lenient.
    """
    with get_db() as conn:
        # High score (>70) but price dropped (>1% down)
        # Low score (<30) but price rose (>1% up)
        query = '''
            SELECT ticker, title, score, price_start, price_24h
            FROM news_items 
            WHERE price_24h IS NOT NULL 
            AND (
                (score >= 70 AND (price_24h - price_start)/price_start < -0.01) OR
                (score <= 30 AND (price_24h - price_start)/price_start > 0.01)
            )
            ORDER BY timestamp DESC
            LIMIT ?
        '''
        rows = conn.execute(query, (limit,)).fetchall()
        
        if not rows:
            return "No recent performance 'misses' detected. Previous scoring logic appears consistent with market moves."
            
        feedback = "PERFORMANCE FEEDBACK (LEARNINGS FROM PAST ERRORS):\n"
        for r in rows:
            move = (r["price_24h"] - r["price_start"]) / r["price_start"]
            direction = "DROPPED" if move < 0 else "ROSE"
            feedback += f"- Headline: \"{r['title'][:60]}...\"\n"
            feedback += f"  Assigned Score: {r['score']} | Actual 24h Move: {direction} {abs(move)*100:.1f}%. (Lesson: Be more {'stricter' if move < 0 else 'optimistic'} with similar news)\n"
            
        return feedback

def get_last_targets(ticker: str) -> Dict:
    """Fetches the most recent non-zero target prices for a ticker to provide continuity context."""
    with get_db() as conn:
        row = conn.execute('''
            SELECT target_entry, target_exit FROM news_items 
            WHERE ticker = ? AND target_entry > 0 AND target_exit > 0
            ORDER BY timestamp DESC LIMIT 1
        ''', (ticker.upper(),)).fetchone()
        if row:
            return dict(row)
    return {"target_entry": None, "target_exit": None}

def get_recent_news(limit: int = 20) -> List[Dict]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM news_items ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in rows]

def get_time_since_last_headline(ticker: str) -> float:
    """
    Returns hours since the last news item for a ticker was processed.
    Used for the 'News Silence' circuit breaker.
    """
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            row = cursor.execute(
                "SELECT timestamp FROM news_items WHERE ticker = ? ORDER BY id DESC LIMIT 1",
                (ticker,)
            ).fetchone()
            
            if not row:
                return 999.0
                
            last_ts = datetime.datetime.fromisoformat(row[0].split('.')[0])
            now = datetime.datetime.now()
            diff = (now - last_ts).total_seconds() / 3600
            return diff
    except Exception:
        return 999.0
def get_top_mistakes(limit: int = 3):
    """
    Identifies headlines where the AI's score was least accurate compared to 24h performance.
    - False Positives: Score > 75 but price went down.
    - False Negatives: Score < 25 but price went up.
    Returns a list of descriptive local "lessons" for the AI.
    """
    with get_db() as conn:
        # 1. Look for False Positives (High Score, Bad Performance)
        false_positives = conn.execute('''
            SELECT ticker, title, score, price_start, price_24h
            FROM news_items
            WHERE score >= 75 AND price_24h < price_start * 0.98
            ORDER BY (score - 50) DESC LIMIT 5
        ''').fetchall()
        
        # 2. Look for False Negatives (Low Score, Surprise Breakthrough)
        false_negatives = conn.execute('''
            SELECT ticker, title, score, price_start, price_24h
            FROM news_items
            WHERE score <= 25 AND price_24h > price_start * 1.05
            ORDER BY score ASC LIMIT 5
        ''').fetchall()
        
        mistakes = []
        for r in false_positives:
            change = ((r['price_24h'] - r['price_start']) / r['price_start']) * 100
            mistakes.append(f"MISTAKE (False Positive): You gave '{r['ticker']}: {r['title'][:60]}...' a Score of {r['score']}, but it dropped {change:.1f}% in 24h. You were OVERLY OPTIMISTIC.")
            
        for r in false_negatives:
            change = ((r['price_24h'] - r['price_start']) / r['price_start']) * 100
            mistakes.append(f"MISTAKE (False Negative): You gave '{r['ticker']}: {r['title'][:60]}...' a Score of {r['score']}, but it RIPPED {change:.1f}% in 24h. You were OVERLY DISMISSIVE.")
            
        return mistakes[:limit]

def toggle_notifications(email: str) -> bool:
    """Toggles the notification status for a user and returns the new status."""
    with get_db() as conn:
        cursor = conn.cursor()
        row = cursor.execute("SELECT notifications_enabled FROM users WHERE email = ?", (email,)).fetchone()
        if not row:
            return False
        
        current_status = row['notifications_enabled']
        new_status = 0 if current_status == 1 else 1
        
        cursor.execute("UPDATE users SET notifications_enabled = ? WHERE email = ?", (new_status, email))
        conn.commit()
        return bool(new_status)

def get_user_notification_status(email: str) -> bool:
    """Returns whether notifications are enabled for a user."""
    with get_db() as conn:
        row = conn.execute("SELECT notifications_enabled FROM users WHERE email = ?", (email,)).fetchone()
        if row:
            return bool(row['notifications_enabled'])
    return True # Default to True if not found

def get_cumulative_pnl_history():
    """
    Returns a list of cumulative PnL data points for charting.
    Format: [{"date": "2026-01-12", "daily_pnl": 50.0, "cumulative_pnl": 50.0}, ...]
    """
    with get_alpha_db() as conn:
        # Aggregate closed trades by date
        # PnL = (Exit - Entry) * Qty if Bullish, (Entry - Exit) * Qty if Bearish
        rows = conn.execute('''
            SELECT 
                date(exit_timestamp) as trade_date,
                SUM(
                    CASE 
                        WHEN side = 'BULLISH' THEN (exit_price - entry_price) * quantity
                        ELSE (entry_price - exit_price) * quantity
                    END
                ) as daily_pnl
            FROM alpha_trades
            WHERE status = 'CLOSED'
            GROUP BY date(exit_timestamp)
            ORDER BY date(exit_timestamp) ASC
        ''').fetchall()
        
        history = []
        running_total = 0.0
        
        for r in rows:
            daily = r["daily_pnl"]
            running_total += daily
            history.append({
                "date": r["trade_date"],
                "daily_pnl": round(daily, 2),
                "cumulative_pnl": round(running_total, 2)
            })
            
        return history
