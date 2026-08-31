
import logging
import datetime
from backend.database import get_alpha_db

logger = logging.getLogger("Catalyst.Learning")

def calculate_trade_points(entry: float, exit_p: float, target: float, stop: float, side: str = 'BULLISH') -> int:
    """
    Game Logic: Assigns points to the AI based on trade outcome.
    - Profit Target hit: +50 pts
    - Stop Loss hit: -60 pts
    - Trailing/Manual Closure: +20 pts
    - Stagnant/Timeout: -5 pts (handled manually by caller)
    """
    if side == 'BULLISH':
        if exit_p >= target: return 50
        if exit_p <= stop: return -60
        if exit_p > entry: return 20
        return -10
    else: # BEARISH
        if exit_p <= target: return 50
        if exit_p >= stop: return -60
        if exit_p < entry: return 20
        return -10

def get_learning_context():
    """
    Aggregates performance points by News Category and Score Bucket from AlphaVault.
    This is fed back into the AI to adjust its internal weights.
    """
    try:
        with get_alpha_db() as conn:
            # Aggregate by Category
            cat_performance = conn.execute('''
                SELECT news_category, SUM(points) as total_points, COUNT(*) as trade_count
                FROM alpha_trades
                WHERE status = 'CLOSED'
                GROUP BY news_category
            ''').fetchall()
            
            # Aggregate by Score Bucket
            score_performance = conn.execute('''
                SELECT 
                    CASE 
                        WHEN news_score IS NULL THEN 'Neutral'
                        WHEN news_score >= 85 THEN 'Extreme Bullish'
                        WHEN news_score >= 70 THEN 'Bullish'
                        WHEN news_score <= 15 THEN 'Extreme Bearish'
                        WHEN news_score <= 30 THEN 'Bearish'
                        ELSE 'Neutral'
                    END as bucket,
                    SUM(points) as total_points,
                    COUNT(*) as trade_count
                FROM alpha_trades
                WHERE status = 'CLOSED'
                GROUP BY bucket
            ''').fetchall()
            
            summary = "ALPHA TESTING PERFORMANCE SUMMARY:\n"
            for row in cat_performance:
                summary += f"- News Category '{row['news_category']}': {row['total_points']} pts over {row['trade_count']} trades.\n"
            for row in score_performance:
                summary += f"- Score Bucket '{row['bucket']}': {row['total_points']} pts over {row['trade_count']} trades.\n"
                
            return summary
    except Exception as e:
        logger.error(f"Failed to fetch learning context: {e}")
        return "N/A"

def update_alpha_statistics(trade_id: int):
    """
    Updates advanced statistics after a trade closure.
    """
    with get_alpha_db() as conn:
        trade = conn.execute("SELECT * FROM alpha_trades WHERE id = ?", (trade_id,)).fetchone()
        if not trade: return
        
        category = trade["news_category"]
        score = trade["news_score"]
        points = trade["points"]
        side = trade["side"]
        exit_p = trade["exit_price"]
        entry_p = trade["entry_price"]
        is_win = 1 if points > 0 else 0
        profit_pct = ((exit_p - entry_p) / entry_p) * 100 if side == 'BULLISH' else ((entry_p - exit_p) / entry_p) * 100
        date = trade["exit_timestamp"].split(" ")[0]
        
        # 1. Update Daily Metrics
        conn.execute('''
            INSERT INTO daily_metrics (date, total_trades, win_count, total_points, avg_profit_pct)
            VALUES (?, 1, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                total_trades = total_trades + 1,
                win_count = win_count + ?,
                total_points = total_points + ?,
                avg_profit_pct = (avg_profit_pct * total_trades + ?) / (total_trades + 1)
        ''', (date, is_win, points, profit_pct, is_win, points, profit_pct))
        
        # 2. Update Category Performance
        conn.execute('''
            INSERT INTO category_performance (category, total_trades, win_count, total_points)
            VALUES (?, 1, ?, ?)
            ON CONFLICT(category) DO UPDATE SET
                total_trades = total_trades + 1,
                win_count = win_count + ?,
                total_points = total_points + ?
        ''', (category, is_win, points, is_win, points))
        
        # 3. Update Score Accuracy (Sentiment Correlation)
        bucket = 'Neutral'
        if score is not None:
            if score >= 85: bucket = 'Extreme Bullish'
            elif score >= 70: bucket = 'Bullish'
            elif score <= 15: bucket = 'Extreme Bearish'
            elif score <= 30: bucket = 'Bearish'
        
        matches = 1 if is_win else 0
        misses = 1 if not is_win else 0
        
        conn.execute('''
            INSERT INTO score_accuracy (score_bucket, prediction_matches, prediction_misses)
            VALUES (?, ?, ?)
            ON CONFLICT(score_bucket) DO UPDATE SET
                prediction_matches = prediction_matches + ?,
                prediction_misses = prediction_misses + ?
        ''', (bucket, matches, misses, matches, misses))
        
        # 4. Update Global Performance (ROI & Win Rate)
        qty = trade["quantity"]
        notional = trade["notional_dollars"]
        pnl = (exit_p - entry_p) * qty if side == 'BULLISH' else (entry_p - exit_p) * qty
        
        conn.execute('''
            UPDATE global_performance 
            SET 
                total_trades = total_trades + 1,
                total_wins = total_wins + ?,
                total_points = total_points + ?,
                total_pnl_dollars = total_pnl_dollars + ?,
                total_invested_dollars = total_invested_dollars + ?,
                updated_at = datetime('now')
            WHERE id = 1
        ''', (is_win, points, pnl, notional))
        
        # Recalculate percentages
        conn.execute('''
            UPDATE global_performance
            SET 
                curr_win_rate_pct = (CAST(total_wins AS REAL) / total_trades) * 100,
                curr_roi_pct = (total_pnl_dollars / total_invested_dollars) * 100
            WHERE id = 1 AND total_trades > 0
        ''')
        
        conn.commit()
    logger.info(f"📊 [AlphaVault Stats] Updated for Trade {trade_id} ({category}).")
