from apscheduler.schedulers.background import BackgroundScheduler
from backend.scraper import fetch_all_news
from backend.analyzer import score_news_batch, categorize_score, get_headline_category_weight
from backend.notifications import send_alert
from backend.database import (
    get_unique_watched_tickers, get_all_users, save_news_item, 
    is_news_processed, get_last_targets, get_time_since_last_headline,
    get_alpha_db
)
from backend.stock_data import get_current_price, get_next_market_open
import datetime
import logging
import os
import random
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from backend.execution import execute_paper_trade, get_open_trades, close_trade, is_trade_active, get_active_trade, update_trade_stop_loss
from backend.learning import calculate_trade_points

logger = logging.getLogger("Catalyst.Scheduler")

# Persistent job store configuration
DB_DIR = os.path.dirname(os.path.abspath(__file__))
JOB_STORE_PATH = os.path.join(DB_DIR, "jobs.sqlite")

jobstores = {
    'default': SQLAlchemyJobStore(url=f'sqlite:///{JOB_STORE_PATH}')
}

# Global scheduler for dynamic job adding
scheduler = BackgroundScheduler(jobstores=jobstores)

def start_scheduler():
    scheduler.add_job(
        monitor_tickers, 
        'interval', 
        hours=2, 
        id='monitor_job', 
        misfire_grace_time=3600,
        replace_existing=True
    )
    # Alpha Phase: Monitor open trades every 5 minutes
    scheduler.add_job(
        monitor_open_trades,
        'interval',
        minutes=5,
        id='monitor_trades_job',
        replace_existing=True
    )
    if not scheduler.running:
        scheduler.start()
    logger.info("Scheduler started with persistent job store and Alpha Monitoring.")

def trigger_immediate_scour():
    """
    Triggers an immediate scour for a new user without disrupting 
    the existing 2-hour pulse for everyone else.
    """
    logger.info("One-off scour requested for new subscriber. Adding temporary job...")
    scheduler.add_job(
        monitor_tickers, 
        'date', 
        run_date=datetime.datetime.now(),
        misfire_grace_time=3600
    )
    logger.info("One-off scan queued. Regular 'monitor_job' schedule is undisturbed.")

def check_and_update_price(news_id: int, ticker: str, field: str):
    from backend.stock_data import get_current_price
    from backend.database import update_news_performance
    
    price = get_current_price(ticker)
    if price:
        logger.info(f"Recording {field} price for news #{news_id} ({ticker}): ${price:.2f}")
        update_news_performance(news_id, field, price)
    else:
        logger.warning(f"Failed to fetch {field} price for {ticker}")

def monitor_tickers(ticker: str = None, is_one_off: bool = False):
    logger.info("Running scheduled monitoring task...")
    
    TOP_10_STOCKS = ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "AVGO", "LLY", "V"]
    watched_tickers = get_unique_watched_tickers()
    users = get_all_users()
    has_global_sub = any(any(item["ticker"] == "ALL" for item in u["watchlist"]) for u in users.values())
    
    scan_list = set(watched_tickers)
    if has_global_sub:
        scan_list.update(TOP_10_STOCKS)
    scan_list.discard("ALL")
    
    if not scan_list:
        logger.info("No tickers to monitor.")
        return

    all_unscored_items = []
    from backend.stock_data import get_company_context_data, get_market_status, get_next_market_open, get_market_mood
    
    market = get_market_status()
    mood_data = get_market_mood()
    logger.info(f"Market Mood: {mood_data['mood']} (SPY {mood_data['change_pct']:+.2f}%)")
    is_open = market["is_open"]
    
    for ticker in scan_list:
        logger.info(f"Fetching news and context for {ticker}...")
        context_data = get_company_context_data(ticker)
        news_items = fetch_all_news(ticker)
        
        if news_items:
            price_start = None
            if is_open:
                from backend.stock_data import get_current_price
                price_start = get_current_price(ticker)
            
            # Fallback: If price_start is still None (market closed or error), use context_data price
            if price_start is None and context_data:
                price_start = context_data.get("current_price")
                
            for item in news_items:
                # Re-process if it's a one-off scour OR if news not in DB
                if is_one_off or not is_news_processed(item["title"]):
                    all_unscored_items.append({
                        "ticker": ticker, 
                        "item": item, 
                        "price_start": price_start,
                        "rsi": context_data.get("rsi") if context_data else None,
                        "context_data": context_data
                    })

    if not all_unscored_items:
        logger.info("No new news items to analyze.")
        return

    logger.info(f"Found {len(all_unscored_items)} new items. Analyzing...")
    
    # 1. Group items by ticker (Always Cluster per scan cycle to reduce noise)
    processing_groups = []
    ticker_map = {}
    for item in all_unscored_items:
        ticker_map.setdefault(item["ticker"], []).append(item)
    
    for t, items in ticker_map.items():
        processing_groups.append({
            "ticker": t,
            "items": items,
            "is_cluster": len(items) > 1
        })

    alerted_tickers_this_cycle = set()
    from backend.analyzer import score_news_batch, get_headline_category_weight, get_historical_context
    
    for group in processing_groups:
        ticker = group["ticker"]
        if ticker in alerted_tickers_this_cycle:
            continue
            
        items = group["items"][:40] # Limit to top 40 items per ticker to stay under rate limits
        batch_texts = []
        for it in items:
            p_val = it.get("price_start")
            rsi_val = it.get("rsi")
            ctx = it.get("context_data")
            
            p_tag = f" [PRICE: ${p_val:.2f}]" if p_val else ""
            r_tag = f" [RSI: {rsi_val:.1f}]" if rsi_val else ""
            
            # Enhanced technical tags
            t_tags = ""
            if ctx:
                if ctx.get("support"): t_tags += f" [SUPPORT: ${ctx['support']:.2f}]"
                if ctx.get("resistance"): t_tags += f" [RESIST: ${ctx['resistance']:.2f}]"
                if ctx.get("sma50"): t_tags += f" [SMA50: ${ctx['sma50']:.2f}]"
                if ctx.get("sma200"): t_tags += f" [SMA200: ${ctx['sma200']:.2f}]"
            
            batch_texts.append(f"{ticker}: {it['item']['title']}{p_tag}{r_tag}{t_tags}")
            
        # 1. Identify distinct timeframes for users watching this ticker
        ticker_users = {}
        # Always include 1-day for the Alpha Testing Phase benchmark
        distinct_timeframes = {"1-day"}
        
        for email, user_data in users.items():
            # Safety check: Respect "Stop Notification" setting
            if not user_data.get("notifications_enabled", 1):
                continue
            wi = next((wi for wi in user_data["watchlist"] if wi["ticker"] == ticker or wi["ticker"] == "ALL"), None)
            if wi:
                tf = wi.get("timeframe", "1-week")
                distinct_timeframes.add(tf)
                ticker_users[email] = {"user_data": user_data, "timeframe": tf}
        
        if not distinct_timeframes:
            distinct_timeframes = {"1-week"}

        # 2. Perform analysis for each distinct timeframe
        prev_targets = get_last_targets(ticker)
        
        # Prepare sanity data for validation anchoring
        primary_item = items[0]
        sanity_data = {
            "current_price": primary_item.get("price_start"),
            "high_48h": (primary_item.get("context_data") or {}).get("high_48h"),
            "low_48h": (primary_item.get("context_data") or {}).get("low_48h")
        }
        
        timeframe_results = {}
        for tf in distinct_timeframes:
            logger.info(f"Analyzing {ticker} for timeframe: {tf} (Prev Targets: {prev_targets}, Sanity: {sanity_data})")
            timeframe_results[tf] = score_news_batch(batch_texts, timeframe=tf, prev_targets=prev_targets, sanity_data=sanity_data, market_mood=mood_data)

        # Use the 1-day results for Alpha Testing and database persistence
        # (This ensures our benchmark is consistent across all stocks)
        primary_tf = "1-day"
        analysis_results = timeframe_results[primary_tf]
        
        # --- NEW: Consolidated Alpha Trade Logic (Runs once per ticker cycle) ---
        alpha_res = timeframe_results.get("1-day")
        if alpha_res:
            # 1. Calculate Weighted Average Score/Targets for the Cluster
            total_w_score = 0
            total_w = 0
            weighted_entry = 0
            weighted_exit = 0
            sum_weights = 0
            best_idx = 0
            max_w = 0

            for idx, r in enumerate(alpha_res):
                w = get_headline_category_weight(items[idx]["item"]["title"])["numeric_weight"]
                total_w_score += r["score"] * w
                total_w += w
                if r.get("target_entry") and r.get("target_exit"):
                    weighted_entry += r["target_entry"] * w
                    weighted_exit += r["target_exit"] * w
                    sum_weights += w
                if w > max_w:
                    max_w = w
                    best_idx = idx
            
            final_cluster_score = int(total_w_score / total_w) if total_w > 0 else 50
            
            trade_side = None
            if final_cluster_score >= 75: trade_side = 'BULLISH'
            elif final_cluster_score <= 25: trade_side = 'BEARISH'
            
            if trade_side:
                # --- NEW: ADVANCED TRADING RULES ---
                ctx = primary_item.get("context_data")
                if ctx:
                    # 1. Volume Filter: Ignore BULLISH if dropping on 2x Avg Volume
                    vol = ctx.get("current_volume", 0)
                    avg_vol = ctx.get("avg_volume_20d", 0)
                    is_dropping = (ctx.get("week_change") or 0) < -1.0
                    if vol > 2 * avg_vol and is_dropping:
                        if trade_side == 'BULLISH':
                            logger.warning(f"⚠️ [VOLUME FILTER] {ticker} BULLISH ignored. Heavy selling detected ({vol:,} > 2x avg).")
                            trade_side = None
                    
                    # 2. Trend Filter: Ignore BULLISH if below SMA50 or SMA200 (avoid falling knives)
                    sma50 = ctx.get("sma50")
                    sma200 = ctx.get("sma200")
                    curr_p = ctx.get("current_price") or primary_item.get("price_start")
                    if trade_side == 'BULLISH' and curr_p:
                        if (sma50 and curr_p < sma50 * 0.98) or (sma200 and curr_p < sma200 * 0.98):
                            logger.warning(f"⚠️ [TREND FILTER] {ticker} BULLISH ignored. Price ${curr_p:.2f} is significantly below SMAs.")
                            trade_side = None
                        
                        # 3. Momentum Filter: RSI check
                        rsi = ctx.get("rsi")
                        if rsi and rsi < 40 and final_cluster_score < 85:
                            logger.warning(f"⚠️ [MOMENTUM FILTER] {ticker} BULLISH ignored. RSI {rsi:.1f} too weak for non-extreme news.")
                            trade_side = None

                    # NEW: Also suppress global alerts for this ticker if safety filter triggers
                    if not trade_side:
                        logger.info(f"🚫 [SAFETY FILTER] Suppressing user alerts for {ticker} due to failed safety checks.")
                        alerted_tickers_this_cycle.add(ticker)
                
            if trade_side:
                # --- REACTIVE TRADE MANAGEMENT ---
                active_trade = get_active_trade(ticker)
                if active_trade:
                    active_side = active_trade.get("side")
                    active_score = active_trade.get("news_score", 50)
                    
                    if trade_side == active_side:
                        # 1. CONFIRMATION: Bump Stop Loss if new news is stronger
                        is_stronger = (trade_side == 'BULLISH' and final_cluster_score > active_score) or \
                                     (trade_side == 'BEARISH' and final_cluster_score < active_score)
                        
                        if is_stronger:
                            # Calculate new stop loss (trailing)
                            # For Bullish, new stop is max of old stop or 97% of current price
                            # For Bearish, new stop is min of old stop or 103% of current price
                            primary_p = primary_item.get("price_start") or 0.0
                            if primary_p > 0:
                                if trade_side == 'BULLISH':
                                    new_stop = max(active_trade.get("stop_loss", 0), round(primary_p * 0.97, 2))
                                else:
                                    new_stop = min(active_trade.get("stop_loss", 999999), round(primary_p * 1.03, 2))
                                
                                if new_stop != active_trade.get("stop_loss"):
                                    update_trade_stop_loss(active_trade["id"], new_stop)
                                    logger.info(f"📈 [CONFIRMATION] {ticker} {trade_side} score {final_cluster_score} > {active_score}. Bumping Stop Loss to ${new_stop:.2f}")
                                    
                                    # NEW: Notify Users of Reactive Update
                                    notif_msg = f"📈 Catalyst UPDATE | {ticker}\nStrength confirmed by new headlines (Score {final_cluster_score}). System is trailing profit and bumping Hard Stop to ${new_stop:.2f}."
                                    for email, info in ticker_users.items():
                                        send_alert(email, f"[UPDATE] {ticker} Logic Refined", notif_msg, "email")
                         
                        logger.info(f"⏭️ Skipping {trade_side} trade for {ticker}: Position already active.")
                        trade_side = None # Skip new trade
                    else:
                        # 2. CONTRADICTION: Kill Switch & Flip
                        logger.warning(f"🚨 [CONTRADICTION] {ticker} new trend {trade_side} contradicts active {active_side}. Activating Kill Switch.")
                        from backend.learning import calculate_trade_points
                        
                        curr_p = primary_item.get("price_start") or 0.0
                        if curr_p > 0:
                            pts = calculate_trade_points(
                                entry=active_trade["entry_price"], 
                                exit_p=curr_p, 
                                target=active_trade["target_exit"], 
                                stop=active_trade["stop_loss"], 
                                side=active_side
                            )
                            close_trade(active_trade["id"], curr_p, pts)
                            logger.info(f"💀 [KILL SWITCH] Closed {active_side} {ticker} position @ ${curr_p:.2f} ({pts} pts). Proceeding to flip {trade_side}.")
                            
                            # NEW: Notify Users of Reactive Flip
                            notif_msg = f"🚨 Catalyst URGENT | {ticker}\nTrend Reversal detected. New analysis suggests {trade_side} (Score {final_cluster_score}). System has hit the Kill Switch on previous sentiment and is flipping the position."
                            for email, info in ticker_users.items():
                                from backend.notifications import send_alert
                                send_alert(email, f"[URGENT] {ticker} Trend Reversal", notif_msg, "email")
                        else:
                            logger.error(f"Cannot activate Kill Switch for {ticker}: Current price missing.")
                            trade_side = None # Skip flip if we can't close
                
            if trade_side:
                # Use best_idx item for metadata anchoring (highest weight)
                best_item = items[best_idx]
                primary_p = primary_item.get("price_start") or 0.0
                
                # Consolidated Targets
                if sum_weights > 0:
                    t_entry = weighted_entry / sum_weights
                    t_exit = weighted_exit / sum_weights
                    t_stop = alpha_res[best_idx].get("stop_loss")
                else:
                    t_entry = alpha_res[best_idx].get("target_entry")
                    t_exit = alpha_res[best_idx].get("target_exit")
                    t_stop = alpha_res[best_idx].get("stop_loss")

                # Validate and fallback
                f_entry = t_entry if t_entry and t_entry > 0 else primary_p
                f_exit = t_exit if t_exit and t_exit > 0 else (f_entry * 1.05 if trade_side == 'BULLISH' else f_entry * 0.95)
                f_stop = t_stop if t_stop and t_stop > 0 else (f_entry * 0.95 if trade_side == 'BULLISH' else f_entry * 1.05)
                
                # --- VOLATILITY ANCHORING ---
                if ctx:
                    h48 = ctx.get("high_48h", f_entry)
                    l48 = ctx.get("low_48h", f_entry)
                    vol_range = (h48 - l48) / f_entry if f_entry > 0 else 0.05
                    
                    if trade_side == 'BULLISH':
                        # Anchor stop to 48h low, but at least 3% away to avoid noise
                        risk_stop = min(f_entry * 0.97, l48 * 0.99)
                        if f_stop > risk_stop:
                            f_stop = round(risk_stop, 2)
                    else: # BEARISH
                        # Anchor stop to 48h high, but at least 3% away
                        risk_stop = max(f_entry * 1.03, h48 * 1.01)
                        if f_stop < risk_stop:
                            f_stop = round(risk_stop, 2)
                
                # --- NEW: Earnings Shadow Rule ---
                title_tag = ""
                ctx = primary_item.get("context_data")
                if ctx and ctx.get("days_until_earnings") is not None and ctx.get("days_until_earnings") <= 1:
                    logger.info(f"🌑 [EARNINGS SHADOW] {ticker} earnings in {ctx['days_until_earnings']}d. Deepening stop loss.")
                    stop_diff = abs(f_entry - f_stop)
                    if trade_side == 'BULLISH':
                        f_stop = round(f_entry - (stop_diff * 1.5), 2)
                    else:
                        f_stop = round(f_entry + (stop_diff * 1.5), 2)
                    title_tag = "[EARNINGS SHIFT] "

                # Tight Logic Check (Source of Truth: Market Reality)
                # Ensure targets and stops are on the correct side of CURRENT PRICE (primary_p)
                if trade_side == 'BULLISH':
                    if f_exit <= primary_p: f_exit = round(max(f_entry, primary_p) * 1.05, 2)
                    if f_stop >= primary_p: f_stop = round(min(f_entry, primary_p) * 0.95, 2)
                else: # BEARISH
                    if f_exit >= primary_p: f_exit = round(min(f_entry, primary_p) * 0.95, 2)
                    if f_stop <= primary_p: f_stop = round(max(f_entry, primary_p) * 1.05, 2)
                    
                execute_paper_trade(
                    ticker=ticker,
                    entry_price=f_entry,
                    target_exit=f_exit,
                    stop_loss=f_stop,
                    news_id=best_item.get("news_id", -1),
                    news_category=best_item.get("category", categorize_score(final_cluster_score)),
                    news_score=final_cluster_score,
                    side=trade_side,
                    rsi=best_item.get("rsi"),
                    risk_assessment=best_item.get("risk_assessment"),
                    market_mood=mood_data.get("mood"),
                    title=f"{title_tag}CLUSTER: {best_item['item']['title']}" if group['is_cluster'] else f"{title_tag}{best_item['item']['title']}",
                    week_change=best_item.get("week_change"),
                    month_change=best_item.get("month_change"),
                    dist_from_high=best_item.get("dist_from_high"),
                    dist_from_low=best_item.get("dist_from_low"),
                    selected_timeframe="1-day"
                )
        
        if analysis_results:
            logger.info(f"DEBUG: Analysis result keys: {list(analysis_results[0].keys())}")
        
        total_weighted_score = 0
        total_weight = 0
        
        for idx, res in enumerate(analysis_results):
            it = items[idx]
            score = res["score"]
            cat_info = get_headline_category_weight(it["item"]["title"])
            weight = cat_info["numeric_weight"]
            
            total_weighted_score += score * weight
            total_weight += weight
            
            # Save INDIVIDUAL items to DB (using primary timeframe as status-quo)
            p_item = {
                "ticker": ticker,
                "title": it["item"]["title"],
                "summary": it["item"].get("summary", ""),
                "score": score,
                "category": res.get("category", categorize_score(score)),
                "advice_stocks": res["advice_stocks"],
                "advice_options": res["advice_options"],
                "target_entry": res.get("target_entry"),
                "target_exit": res.get("target_exit"),
                "stop_loss": res.get("stop_loss"),
                "selected_timeframe": res.get("selected_timeframe"),
                "is_cluster": 1 if group.get("is_cluster") else 0,
                "risk_assessment": res.get("risk_assessment"),
                "rsi": it.get("rsi"),
                "price_start": it.get("price_start"),
                "timestamp": datetime.datetime.now().isoformat()
            }
            if it.get("context_data"):
                ctx = it["context_data"]
                p_item.update({
                    "week_change": ctx.get("week_change"),
                    "month_change": ctx.get("month_change"),
                    "dist_from_high": ctx.get("dist_from_high"),
                    "dist_from_low": ctx.get("dist_from_low"),
                    "price_1m": None, "price_5m": None, "price_60m": None, "price_24h": None
                })
            
            # Update it with primary p_item as fallback
            it.update(p_item)
            news_id = save_news_item(p_item)
            
            # Record news_id in the it object for later use in trade execution
            it["news_id"] = news_id
            
            import random
            base_check = datetime.datetime.now() if is_open else get_next_market_open()
            
            # Stagger the jobs to avoid hitting rate limits with concurrent requests
            stagger = random.randint(0, 30) # up to 30 seconds delay
            
            if not is_open:
                scheduler.add_job(check_and_update_price, 'date', run_date=base_check + datetime.timedelta(seconds=stagger), args=[news_id, ticker, "price_start"])
            
            for minutes in [1, 5, 60]:
                # Also stagger the performance checks
                p_stagger = random.randint(0, 45)
                run_time = base_check + datetime.timedelta(minutes=minutes, seconds=p_stagger)
                scheduler.add_job(check_and_update_price, 'date', run_date=run_time, args=[news_id, ticker, f"price_{minutes}m"])
            
            
            # 24h check usually doesn't need much staggering as it's far out, but good practice
            scheduler.add_job(check_and_update_price, 'date', run_date=base_check + datetime.timedelta(hours=24, seconds=stagger), args=[news_id, ticker, "price_24h"])

        # 3. Weighted Average Score for Alerts
        final_score = int(total_weighted_score / total_weight) if total_weight > 0 else 50
        final_category = categorize_score(final_score)
        
        # Select advice from highest weight item
        best_idx = 0
        max_w = 0
        for idx, it in enumerate(items):
            w = get_headline_category_weight(it["item"]["title"])["numeric_weight"]
            if w > max_w:
                max_w = w
                best_idx = idx
        
        # 4. Broadcast Alerts (Timeframe specific)
        alert_triggered = False
        for email, info in ticker_users.items():
            user_data = info["user_data"]
            tf = info["timeframe"]
            
            wi = next((wi for wi in user_data["watchlist"] if wi["ticker"] == ticker or wi["ticker"] == "ALL"), None)
            strat = wi.get("strategy", "OPTIONS")
            
            is_suppressed = ticker in alerted_tickers_this_cycle
            should_alert = not is_suppressed and (
                           (strat == "OPTIONS" and (final_score < 30 or final_score > 70)) or \
                           (strat == "LONG_TERM" and final_score < 30))
            
            if should_alert:
                # Weighted averages for targets in this cluster
                tf_res = timeframe_results[tf]
                weighted_entry = 0
                weighted_exit = 0
                sum_weights = 0
                
                for idx, r in enumerate(tf_res):
                    w = get_headline_category_weight(items[idx]["item"]["title"])["numeric_weight"]
                    if r.get("target_entry") and r.get("target_exit"):
                        weighted_entry += r["target_entry"] * w
                        weighted_exit += r["target_exit"] * w
                        sum_weights += w
                
                if sum_weights > 0:
                    t_entry = weighted_entry / sum_weights
                    t_exit = weighted_exit / sum_weights
                    t_stop = tf_res[best_idx].get("stop_loss") # Approximate stop from best item
                else:
                    t_entry = tf_res[best_idx].get("target_entry")
                    t_exit = tf_res[best_idx].get("target_exit")
                    t_stop = tf_res[best_idx].get("stop_loss")

                advice = tf_res[best_idx]["advice_options"] if strat == "OPTIONS" else tf_res[best_idx]["advice_stocks"]

                # Fallback: If targets are still 0 or None (due to AI failure), calculate defaults
                fallback_price_val = items[0].get("price_start") or (items[0].get("context_data") or {}).get("current_price") or 0.0
                if (not t_entry or t_entry <= 0) and fallback_price_val > 0:
                    t_entry = fallback_price_val
                
                if (not t_exit or t_exit <= 0) and t_entry > 0:
                    # Default: +5% if Bullish (>50), -5% if Bearish (<50)
                    t_exit = t_entry * 1.05 if final_score >= 50 else t_entry * 0.95
                
                if (not t_stop or t_stop <= 0) and t_entry > 0:
                    # Default: -5% if Bullish, +5% if Bearish
                    t_stop = t_entry * 0.95 if final_score >= 50 else t_entry * 1.05

                advice = tf_res[best_idx]["advice_options"] if strat == "OPTIONS" else tf_res[best_idx]["advice_stocks"]
                
                hist_context = get_historical_context(final_score)
                p_val = items[0].get("price_start")
                is_open_status = get_market_status()["is_open"]
                if p_val:
                    p_str = f"${p_val:.2f}"
                else:
                    # Fallback to last known price
                    ctx = items[0].get("context_data")
                    fallback_p = ctx.get("current_price") if ctx else None
                    if fallback_p:
                        p_str = f"${fallback_p:.2f}" + ("" if is_open_status else " (Market Close Price)")
                    else:
                        p_str = "Price Unavailable"
                
                ctx = items[0].get("context_data")
                w_chg, m_chg = "N/A", "N/A"
                if ctx:
                    if ctx.get("week_change") is not None: w_chg = f"{ctx['week_change']:+.1f}%"
                    if ctx.get("month_change") is not None: m_chg = f"{ctx['month_change']:+.1f}%"

                msg = f"🚨 Catalyst {'CLUSTER ' if group['is_cluster'] else ''}ALERT | {ticker}\n"
                
                # Market Status line
                if mood_data.get('change_pct'):
                    msg += f"Market Trend: {mood_data['mood']} (SPY {mood_data['change_pct']:+.1f}%)\n"
                
                if group["is_cluster"]:
                    msg += f"Summary of {len(items)} items. Weighted Score: {final_score} ({final_category})\n"
                
                cur_rsi = items[0].get("rsi")
                msg += f"Price: {p_str} (1W: {w_chg}, 1M: {m_chg})\n"
                
                # News Silence Circuit Breaker
                silence_hours = get_time_since_last_headline(ticker)
                if silence_hours > 4 and silence_hours < 900:
                    msg += f"⚠️ CIRCUIT BREAKER: {ticker} Cooling Down ({silence_hours:.1f}h silence). IV crush risk high - avoid new weekly options.\n"
                
                if cur_rsi: msg += f"Technical Summary: RSI is {cur_rsi:.1f}\n"
                
                # NEW: Technical Insights
                if ctx:
                    sma50_val = ctx.get("sma50")
                    sma200_val = ctx.get("sma200")
                    vol_val = ctx.get("current_volume", 0)
                    avg_v_val = ctx.get("avg_volume_20d", 0)
                    
                    insights = []
                    if sma50_val and p_val:
                        if p_val > sma50_val: insights.append("Above 50-day SMA (Active Bullish Trend)")
                        else: insights.append("Below 50-day SMA (Short-term Bearish Trend)")
                    
                    if vol_val > 1.5 * avg_v_val:
                        insights.append(f"High Volume detected ({vol_val / 1000000:.1f}M vs {avg_v_val / 1000000:.1f}M avg)")
                        
                    if insights:
                        msg += "📊 Technical Insight: " + " | ".join(insights) + "\n"
                
                # Use the timeframe-specific targets, with fallback calculation
                p_val = items[0].get("price_start")
                
                # Calculate fallback targets if t_entry/t_exit is 0 or None
                if (not t_entry or t_entry == 0) and p_val:
                    # Use score to estimate entry (bullish = current, bearish = 5% lower)
                    if final_score >= 70:
                        t_entry = p_val * 0.98  # Buy slight dip for bullish
                    elif final_score <= 30:
                        t_entry = p_val * 0.95  # Wait for bigger drop on bearish
                    else:
                        t_entry = p_val
                        
                if (not t_exit or t_exit == 0) and p_val:
                    # Use score to estimate exit
                    if final_score >= 70:
                        t_exit = p_val * 1.05  # 5% target for bullish
                    elif final_score <= 30:
                        t_exit = p_val * 0.90  # Exit at 10% loss for bearish
                    else:
                        t_exit = p_val * 1.02  # 2% for neutral
                
                t_entry_str = "Price Unavailable"
                if t_entry is not None and t_entry > 0:
                    t_entry_str = t_entry if isinstance(t_entry, str) else f"${t_entry:.2f}"
                
                t_exit_str = "Price Unavailable"
                if t_exit is not None and t_exit > 0:
                    t_exit_str = t_exit if isinstance(t_exit, str) else f"${t_exit:.2f}"

                # Display the AI selected timeframe if user chose 'all'
                display_tf = tf
                if tf == "all":
                    selected_tf = tf_res[best_idx].get("selected_timeframe", "1-week")
                    display_tf = f"AI Selected: {selected_tf}"

                t_stop_str = f"${t_stop:.2f}" if t_stop and t_stop > 0 else "N/A"

                msg += f"🎯 Target Entry: {t_entry_str}\n"
                msg += f"🏁 Target Exit ({display_tf}): {t_exit_str}\n"
                msg += f"🛑 Hard Stop: {t_stop_str}\n"
                
                msg += f"Strategic Advice: {advice}\n\n"
                msg += f"System Context (Score {final_score}):\n{hist_context if 'Historical' in hist_context else 'N/A'}"
                
                # NEW: Unified Earnings Shadow Tag in Subject
                subject_tag = f" {title_tag}" if title_tag else ""
                send_alert(email, f"{ticker}{subject_tag} Alert", msg, "email")
                if user_data.get("phone"):
                    send_alert(user_data["phone"], f"{ticker}{subject_tag} Alert", msg, "sms")
                alert_triggered = True

        if alert_triggered:
            alerted_tickers_this_cycle.add(ticker)

def monitor_open_trades():
    """
    Background job that monitors all 'OPEN' paper trades.
    Checks current price against Target and Stop levels.
    """
    logger.info("Alpha Phase: Checking open paper trades...")
    
    try:
        # 1. Activate Pending Trades with Consolidation
        with get_alpha_db() as conn:
            pending = conn.execute("SELECT * FROM alpha_trades WHERE status = 'PENDING'").fetchall()
            ready_to_activate = []
            for trade in pending:
                t_start = datetime.datetime.strptime(trade["timestamp"], "%Y-%m-%d %H:%M:%S")
                if datetime.datetime.now() >= t_start:
                    ready_to_activate.append(dict(trade))
            
            if not ready_to_activate:
                logger.info("No pending trades ready for activation.")
            else:
                # Group by ticker
                groups = {}
                for t in ready_to_activate:
                    groups.setdefault(t["ticker"], []).append(t)
                
                for ticker, trades in groups.items():
                    curr_price = get_current_price(ticker)
                    if not curr_price or curr_price <= 0:
                        logger.warning(f"Could not activate pending trades for {ticker}: missing current price.")
                        continue
                        
                    if len(trades) == 1:
                        # Standard single activation
                        trade = trades[0]
                        delta = curr_price - trade["entry_price"]
                        new_target = trade["target_exit"] + delta if trade["target_exit"] else 0
                        new_stop = trade["stop_loss"] + delta if trade["stop_loss"] else 0
                        qty = 100.0 / curr_price
                        
                        conn.execute("""
                            UPDATE alpha_trades 
                            SET status = 'OPEN', entry_price = ?, quantity = ?, target_exit = ?, stop_loss = ?
                            WHERE id = ?
                        """, (curr_price, qty, new_target, new_stop, trade["id"]))
                        logger.info(f"🔔 [TRADE ACTIVATED] {ticker} (ID: {trade['id']}) Opened at ${curr_price:.2f} (Gap Adj: {delta:+.2f})")
                        
                        # NEW: Notify Users of Single Trade Activation
                        from backend.database import get_all_users
                        from backend.notifications import send_alert
                        users = get_all_users()
                        notif_msg = f"🔔 Catalyst OPENING BELL | {ticker}\nPending trade activated at market open @ ${curr_price:.2f}."
                        for email in users:
                            send_alert(email, f"[OPENING BELL] {ticker} Active", notif_msg, "email")
                    else:
                        # CONSOLIDATION: Multiple pending trades for one ticker
                        logger.info(f"🔄 Consolidating {len(trades)} pending trades for {ticker} into one position.")
                        
                        sum_weights = 0
                        weighted_score = 0
                        weighted_target_exit = 0
                        weighted_stop_loss = 0
                        
                        # We'll use the "news_score" as a proxy for weight, or default to 1
                        for t in trades:
                            w = abs(t.get("news_score", 50) - 50) or 1
                            sum_weights += w
                            weighted_score += t.get("news_score", 50) * w
                            weighted_target_exit += (t.get("target_exit") or curr_price) * w
                            weighted_stop_loss += (t.get("stop_loss") or curr_price) * w
                            
                        final_score = weighted_score / sum_weights
                        final_exit = weighted_target_exit / sum_weights
                        final_stop = weighted_stop_loss / sum_weights
                        
                        # Decide side based on final score
                        final_side = 'BULLISH' if final_score >= 50 else 'BEARISH'
                        
                        # Activation: Pick the first one as the "Master" and close others
                        master = trades[0]
                        delta = curr_price - master["entry_price"]
                        adj_exit = final_exit + delta
                        adj_stop = final_stop + delta
                        qty = 100.0 / curr_price
                        
                        # Tight Logic Check (Source of Truth: Market Reality)
                        if final_side == 'BULLISH':
                            if adj_exit <= curr_price: adj_exit = round(curr_price * 1.05, 2)
                            if adj_stop >= curr_price: adj_stop = round(curr_price * 0.95, 2)
                        else: # BEARISH
                            if adj_exit >= curr_price: adj_exit = round(curr_price * 0.95, 2)
                            if adj_stop <= curr_price: adj_stop = round(curr_price * 1.05, 2)

                        conn.execute("""
                            UPDATE alpha_trades 
                            SET status = 'OPEN', side = ?, entry_price = ?, quantity = ?, 
                                target_exit = ?, stop_loss = ?, news_score = ?, title = '[CONSOLIDATED PENDING] ' || title
                            WHERE id = ?
                        """, (final_side, curr_price, qty, adj_exit, adj_stop, int(final_score), master["id"]))
                        
                        # Close duplicates
                        for i in range(1, len(trades)):
                            conn.execute("UPDATE alpha_trades SET status = 'CONSOLIDATED' WHERE id = ?", (trades[i]["id"],))
                            
                        logger.info(f"🔔 [CONSOLIDATED ACTIVATION] {ticker} (ID: {master['id']}) 1 position opened from {len(trades)} pending news items.")
                        
                        # NEW: Notify Users of Consolidated Activation
                        from backend.database import get_all_users
                        from backend.notifications import send_alert
                        users = get_all_users()
                        notif_msg = f"🔔 Catalyst OPENING BELL | {ticker}\nConsolidated {len(trades)} headlines from the market close into one {final_side} position @ ${curr_price:.2f}."
                        for email in users:
                            send_alert(email, f"[OPENING BELL] {ticker} Consolidated", notif_msg, "email")
            
            conn.commit()

        # 2. Monitor Open Trades
        open_trades = get_open_trades()
        for trade in open_trades:
            ticker = trade["ticker"]
            current_price = get_current_price(ticker)
            
            if not current_price:
                continue
                
            t_id = trade["id"]
            t_side = trade.get("side", "BULLISH")
            t_entry = trade["entry_price"]
            t_exit = trade["target_exit"]
            t_stop = trade["stop_loss"]
            t_start = datetime.datetime.strptime(trade["timestamp"], "%Y-%m-%d %H:%M:%S")
            now = datetime.datetime.now()
            
            # Dynamic Horizon Check: Auto-close based on AI selected timeframe
            tf = trade.get("selected_timeframe", "1-day")
            timeout_seconds = 86400 # Default 24h
            if tf == "1-week": timeout_seconds = 86400 * 3 # 3 days for week plays
            elif tf == "1-month": timeout_seconds = 86400 * 7 # 7 days for month plays
            
            is_timeout = (now - t_start).total_seconds() > timeout_seconds
            
            # RL Game Logic: Check if Target or Stop hit
            is_hit = False
            if t_side == 'BULLISH':
                if current_price >= t_exit or current_price <= t_stop:
                    is_hit = True
            else: # BEARISH
                if current_price <= t_exit or current_price >= t_stop:
                    is_hit = True

            if is_hit or is_timeout:
                pts = calculate_trade_points(t_entry, current_price, t_exit, t_stop, side=t_side)
                if is_timeout and not is_hit:
                    # Stagnant Trade Penalty (-5 pts) for missing the 1-day window
                    pts = -5
                    logger.info(f"⏳ [TIMEOUT] Trade {t_id} exceeded 24h horizon. Closing with stagnant penalty.")
                
                close_trade(t_id, current_price, pts)
    except Exception as e:
        logger.error(f"Error in monitor_open_trades: {e}")
