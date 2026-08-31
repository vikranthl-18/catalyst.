import os
import json
import logging
from dotenv import load_dotenv
from textblob import TextBlob
import requests

# Import stock data module
try:
    from .stock_data import extract_ticker, get_company_context
except (ImportError, ValueError):
    import stock_data
    extract_ticker = stock_data.extract_ticker
    get_company_context = stock_data.get_company_context

# Load environment variables from .env file
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

def score_news(text: str) -> dict:
    """
    Scoring wrapper for a single item.
    """
    results = score_news_batch([text])
    return results[0] if results else {"score": 50, "advice_stocks": "N/A", "advice_options": "N/A"}

def score_news_batch(texts: list, timeframe: str = "1-week", prev_targets: dict = None, sanity_data: dict = None, market_mood: dict = None) -> list:
    """
    Batch scoring wrapper.
    Processes a list of headlines in chunks of 10 to stay within Gemini and logic limits.
    """
    if not texts:
        return []
    
    # Process in chunks of 10
    final_results = []
    for i in range(0, len(texts), 10):
        chunk = texts[i : i + 10]
        if GEMINI_API_KEY and "your_api_key" not in GEMINI_API_KEY:
            chunk_results = score_news_with_gemini_batch(chunk, timeframe=timeframe, prev_targets=prev_targets, sanity_data=sanity_data, market_mood=market_mood)
        else:
            chunk_results = [score_news_with_textblob(t) for t in chunk]
        
        # --- Macro Penalty (The Beta Filter) ---
        if market_mood and market_mood.get("mood") == "Bearish":
            for res in chunk_results:
                if res["score"] >= 60:
                    old_score = res["score"]
                    penalty = -15 if res["score"] >= 85 else -10
                    res["score"] = max(50, res["score"] + penalty)
                    res["risk_assessment"] = (res.get("risk_assessment", "") + 
                        f" [MACRO PENALTY: Score reduced from {old_score} due to Bearish Market Context (SPY down >1.5%)]").strip()
        elif market_mood and market_mood.get("mood") == "Bullish":
            for res in chunk_results:
                if res["score"] <= 40:
                    old_score = res["score"]
                    penalty = 15 if res["score"] <= 15 else 10
                    res["score"] = min(50, res["score"] + penalty)
                    res["risk_assessment"] = (res.get("risk_assessment", "") + 
                        f" [MACRO RELIEF: Score improved from {old_score} due to Bullish Market Context (SPY up >1.5%)]").strip()
        
        final_results.extend(chunk_results)
        
    return final_results

def score_news_with_textblob(text: str) -> dict:
    """Fallback local analysis"""
    analysis = TextBlob(text)
    polarity = analysis.sentiment.polarity
    score = int((polarity + 1) * 50)
    score = max(0, min(100, score))
    
    # Generic advice as fallback
    advice_stocks = "Buy if you see a significant dip and believe in long-term value." if score < 40 else "Hold or monitor for better entry points."
    advice_options = "Consider exiting if volatility is high or profit targets are met." if score < 30 or score > 70 else "Wait for a clearer momentum signal."
    
    return {
        "score": score,
        "category": "Normal",
        "target_entry": 0.0,
        "target_exit": 0.0,
        "selected_timeframe": "1-week",
        "advice_stocks": advice_stocks,
        "advice_options": advice_options,
        "risk_assessment": "Local fallback analysis used due to API limitations."
    }

import time

last_call_time = 0
MIN_CALL_INTERVAL = 5.0  # seconds (extra safety margin for 15 RPM limit)

def get_headline_category_weight(text: str) -> dict:
    """Categorizes headline into hierarchy and returns its weight/importance."""
    text_lower = text.lower()
    if any(k in text_lower for k in ["earnings", "revenue", "profit", "financial", "eps", "dividend", "guidance"]):
        return {"name": "Earnings/Financials", "weight": "HEAVIEST (Score should be very reactive)", "numeric_weight": 4}
    if any(k in text_lower for k in ["ceo", "cfo", "chief", "executive", "hire", "resign", "appoint", "board"]):
        return {"name": "CEO/Executive Changes", "weight": "HEAVY (Score should move significantly)", "numeric_weight": 3}
    if any(k in text_lower for k in ["launch", "contract", "partnership", "deal", "product", "unveil", "patent"]):
        return {"name": "Product Launches/Contracts", "weight": "MODERATE (Score reflects new growth)", "numeric_weight": 2}
    if any(k in text_lower for k in ["upgrade", "downgrade", "price target", "analyst", "maintain", "coverage"]):
        return {"name": "Analyst Upgrades/Downgrades", "weight": "LIGHTEST (Score should be conservative)", "numeric_weight": 1}
    
    return {"name": "General News", "weight": "NORMAL", "numeric_weight": 1.5}

def score_news_with_gemini_batch(texts: list, timeframe: str = "1-week", prev_targets: dict = None, sanity_data: dict = None, market_mood: dict = None) -> list:
    """
    Uses Gemini to analyze a list of news items in a single call.
    Uses historical benchmarks and performance feedback to provide smarter scoring.
    """
    global last_call_time
    
    from backend.database import get_historical_benchmarks, get_score_performance_feedback, get_top_mistakes
    from backend.learning import get_learning_context
    
    benchmarks = get_historical_benchmarks()
    lessons = get_score_performance_feedback()
    past_mistakes = get_top_mistakes()
    rl_feedback = get_learning_context()
    
    mood_str = ""
    if market_mood:
        mood_str = f"MARKET MOOD: {market_mood['mood']} (SPY {market_mood['change_pct']:+.2f}%)"
    
    mistake_lessons = ""
    if past_mistakes:
        mistake_lessons = "CASE STUDIES (LEARN FROM YOUR MISTAKES):\n" + "\n".join(past_mistakes)
    
    learning_loop = f"\n{rl_feedback}\n"
    
    # Continuity Context
    continuity_context = ""
    if prev_targets and prev_targets.get("target_entry") and prev_targets.get("target_exit"):
        continuity_context = f"CONTINUITY CONTEXT: Our previous AI analysis for this ticker suggested a Target Entry of ${prev_targets['target_entry']:.2f} and a Target Exit of ${prev_targets['target_exit']:.2f}. "
    
    # We take the first 10 items max per batch
    batch = texts[:10]
    
    # Enhance headlines with category/weight info for the prompt
    enhanced_headlines = []
    for i, txt in enumerate(batch):
        cat = get_headline_category_weight(txt)
        enhanced_headlines.append(f"{i+1}. [CATEGORY: {cat['name']} | WEIGHT: {cat['weight']}] {txt}")
        
    headlines_list = "\n".join(enhanced_headlines)
    
    prompt = f"""
    {benchmarks}
    {mood_str}

    {lessons}

    {mistake_lessons}

    {learning_loop}

    INSTRUCTIONS:
    Analyze the following market headlines and provide a Score and Trade Advice for each.
    Each headline includes metadata in brackets like "[PRICE: $X]", "[RSI: XX]", "[SUPPORT: $X]", "[RESIST: $X]", "[SMA50: $X]", "[SMA200: $X]".
    {continuity_context}
    Use the "PRICE" as the absolute dollar basis for calculating "target_entry" and "target_exit".
    TECHNICAL ANCHORING RULES:
    1. SUPPORT/RESISTANCE: "target_entry" should generally be near or above the provided SUPPORT level. "target_exit" should be near or below the provided RESIST (Resistance) level. These are your "hard borders".
    2. MOVING AVERAGES: Use SMA50 and SMA200 as dynamic support/resistance zones. If price is above SMA, the trend is BULLISH. If below, focus on pullbacks to the SMA.
    3. HIGH48H/LOW48H ANCHORING: 
        - The "target_entry" should generally NOT exceed the provided [HIGH48H] price and should NOT be below [LOW48H] unless the news is "Extraordinary" (Score > 85) or "Critical" (Score < 15).
        - If the stock is "struggling" (low score/neutral), "target_entry" MUST be very close to the provided "PRICE".
        - UNREALISTIC TARGETS: A target that is > 5% away from "PRICE" without an "Extraordinary" score is a hallucination. Avoid it.
    4. RSI CONFIRMATION: Use RSI to refine targets.
        - If Headline Score is > 85 but RSI is > 70: Set a more conservative "target_exit" (closer to current price) as profit-taking is likely.
        - If Headline Score is < 30 but RSI is < 30: Target a "rebound entry" near the provided SUPPORT level.
    5. "PRICED IN" DETECTION: 
        - Look at the provided [1-Week Change] and [1-Month Change]. 
        - If a stock is up >10% in a week and the news is "Bullish", be conservative with the score as it may be "Priced In". 
        - If a stock is down >10% in a week and the news is "Bearish", look for "Exhaustion" and a potential "target_entry" for a bounce.
    
    SCORING RULES (STRICTER SYSTEM):
    1. CATEGORY WEIGHTS: Follow the hierarchy provided in each headline tag. Earnings news should result in more extreme scores than Analyst news.
    2. PERFORMANCE LESSONS: Review "PERFORMANCE FEEDBACK". If past bullish news led to drops, be more conservative.
    3. PRICE ESTIMATION: Use benchmarks to estimate move size based on score.
    4. TARGET PRICES (REALISM RULE):
        - Calculate "target_entry" and "target_exit" based on technical anchors and news impact.
        - IMPORTANT: Targets MUST be logical progressions. If current "PRICE" is $326, do NOT set entry to $334 unless you can justify a +2.5% jump BEFORE entry is possible.
        - If Current Price is N/A, provide as "Target % Change from Open".
    5. LOGICAL DIRECTION RULE (CRITICAL):
        - For BULLISH trades (Score >= 50): target_exit MUST be HIGHER than target_entry. stop_loss MUST be LOWER than target_entry.
        - For BEARISH trades (Score < 50): target_exit MUST be LOWER than target_entry. stop_loss MUST be HIGHER than target_entry.
        - Violation of this logic will be treated as a major error.

    Return a JSON array of objects, one for each headline in order.
    
    Each object MUST have:
        - "score": (int) 0-100.
        - "category": (string) Choose from [Extraordinary, Critical, Significant, Normal, Minimal].
        - "target_entry": (float) Recommended entry price in DOLLARS.
        - "target_exit": (float) Recommended exit price in DOLLARS.
        - "stop_loss": (float) A "Hard Stop" price. Recommend placing this near the 48H LOW for bullish trades, or just above the 1-week high for bearish shorts.
        - "selected_timeframe": (string) The timeframe used for target_exit calculation (e.g., "1-day", "1-week", "1-month").
        - "advice_stocks": Practical advice for long-term investors. 
            * Must include: BUY/SELL/HOLD recommendation.
            * Target Timeframe: EXACTLY the selected_timeframe.
        - "advice_options": Practical advice for options traders.
            * Direction: (CALLS if Bullish, PUTS if Bearish).
            * Expiry: Based on the selected_timeframe.
            * Strategy: (e.g. "Buy 1-week Calls for immediate momentum").
        - "risk_assessment": (string) Brief warning on volatility/risk.

    Format: [ {{ "score": 85, "target_entry": 150.50, "target_exit": 165.00, "stop_loss": 148.00, "selected_timeframe": "1-week", "advice_stocks": "...", "advice_options": "...", "risk_assessment": "..." }} ]

    IMPORTANT: If a "PRICE" is not provided in a headline tag, set "target_entry", "target_exit", and "stop_loss" to 0.0. Do NOT invent multipliers.
    
    Headlines to analyze:
    {headlines_list}
    """
    
    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }]
    }
    
    # Retry logic
    max_retries = 3
    for attempt in range(max_retries):
        # Global Throttling (stay under 15 RPM)
        elapsed = time.time() - last_call_time
        if elapsed < MIN_CALL_INTERVAL:
            time.sleep(MIN_CALL_INTERVAL - elapsed)
        
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-lite-latest:generateContent?key={GEMINI_API_KEY}"
            response = requests.post(url, json=payload, timeout=20)
            last_call_time = time.time()
            
            if response.status_code == 429:
                wait = (attempt + 1) * 10
                print(f"Rate limited (429). Batch wait {wait}s...")
                time.sleep(wait)
                continue
                
            response.raise_for_status()
            result = response.json()
            text_response = result['candidates'][0]['content']['parts'][0]['text']
            
            def safe_float(val):
                if val is None: return None
                try:
                    # Remove currency symbols or commas if AI included them
                    if isinstance(val, str):
                        clean_val = val.replace("$", "").replace(",", "").strip()
                        return float(clean_val)
                    return float(val)
                except (ValueError, TypeError):
                    return None

            # Extract JSON Array
            start = text_response.find('[')
            end = text_response.rfind(']')
            if start != -1 and end != -1:
                data = json.loads(text_response[start:end+1])
                results = []
                print(f"DEBUG: Gemini raw data: {json.dumps(data[:1])}...") # Log first item
                for item in data:
                    # Enforce types to avoid SQLite issues
                    raw_advice_stocks = item.get("advice_stocks", "No specific stock advice.")
                    if isinstance(raw_advice_stocks, (dict, list)):
                        raw_advice_stocks = json.dumps(raw_advice_stocks)
                    
                    raw_advice_options = item.get("advice_options", "No specific options advice.")
                    if isinstance(raw_advice_options, (dict, list)):
                        raw_advice_options = json.dumps(raw_advice_options)

                    t_entry = safe_float(item.get("target_entry"))
                    t_exit = safe_float(item.get("target_exit"))
                    s_loss = safe_float(item.get("stop_loss"))
                    
                    results.append({
                        "score": int(item.get("score", 50)),
                        "category": str(item.get("category", "Normal")),
                        "target_entry": t_entry or 0.0,
                        "target_exit": t_exit or 0.0,
                        "stop_loss": s_loss or 0.0,
                        "selected_timeframe": str(item.get("selected_timeframe", "1-week")),
                        "advice_stocks": str(raw_advice_stocks),
                        "advice_options": str(raw_advice_options),
                        "risk_assessment": str(item.get("risk_assessment", ""))
                    })
                results = validate_targets(results, sanity_data, market_mood)
                print(f"✓ Batch Analysis Successful for {len(batch)} headlines (Validated).")
                return results[:len(batch)]
            
        except Exception as e:
            print(f"Batch Gemini Failed (Attempt {attempt+1}): {e}")
            if attempt == max_retries - 1:
                return [score_news_with_textblob(t) for t in batch]
            time.sleep(2)
            
    return [{
        "score": 50, "category": "Normal", "target_entry": 0.0, "target_exit": 0.0,
        "selected_timeframe": "1-week", "advice_stocks": "N/A", "advice_options": "N/A", "risk_assessment": ""
    }] * len(batch)

def score_news_with_gemini(text: str) -> dict:
    # Just reuse batch for single item
    res = score_news_with_gemini_batch([text])
    return res[0] if res else {
        "score": 50, "category": "Normal", "target_entry": 0.0, "target_exit": 0.0,
        "selected_timeframe": "1-week", "advice_stocks": "N/A", "advice_options": "N/A", "risk_assessment": ""
    }


def categorize_score(score: int) -> str:
    """
    Categorizes the score into granular levels for the notification system.
    Matches frontend expectations: Extraordinary (>70), Neutral (31-69), Critical (<30).
    """
    if score >= 70:
        return "Extraordinary"
    elif score <= 30:
        return "Critical"
    else:
        return "Neutral"

def generate_advice(score: int, ticker: str) -> str:
    category = categorize_score(score)
    if category == "Critical":
        return f"Negative sentiment detected for {ticker}. Historical data suggests caution. Consider setting stop-losses or waiting for stabilization."
    elif category == "Extraordinary":
        return f"Strong positive sentiment for {ticker}. Momentum is building. Consider entry points or holding for potential upside."
    else:
        return f"Market sentiment for {ticker} is mixed. Monitor for breakout news or volume changes before committing."

def validate_targets(batch_results: list, sanity_data: dict = None, market_mood: dict = None) -> list:
    """
    Sanity checks target prices against current price action and historical anchors.
    Ensures targets are realistic and logic-bound.
    """
    if not sanity_data or not sanity_data.get("current_price"):
        return batch_results
        
    price = sanity_data["current_price"]
    
    validated = []
    for item in batch_results:
        score = item.get("score", 50)
        
        # Apply Market Context (Beta Filter)
        if market_mood and market_mood.get("penalty"):
            # If market is crashing (>1.5% down), apply penalty to BULLISH scores
            if score > 60:
                old_score = score
                item["score"] = max(50, score + market_mood["penalty"]) # Penalty is negative
                item["risk_assessment"] += f" | Macro Penalty applied (SPY {market_mood['change_pct']:.1f}%). Score reduced from {old_score}."
        
        # Anchor check
        h48 = sanity_data.get("high_48h", price)
        l48 = sanity_data.get("low_48h", price)
        
        t_entry = item.get("target_entry", 0.0)
        t_exit = item.get("target_exit", 0.0)
        
        # Rule 1: Bullish Anchoring (Score > 50)
        if score > 50:
            # If target entry is > High48h and score is NOT extraordinary, clamp to price or High48h
            if t_entry > h48 * 1.01 and score < 85:
                # Target is too high for a normal bullish move
                item["target_entry"] = round(min(h48, price * 1.005), 2)
                item["risk_assessment"] += " | Target entry was adjusted for realism based on 48h high."

            # Target exit must be above entry
            if t_exit <= item["target_entry"]:
                item["target_exit"] = round(item["target_entry"] * 1.02, 2)
        
        # Rule 2: Bearish Anchoring (Score < 50)
        elif score < 50:
            # If target entry is < Low48h and score is NOT critical, clamp to price or Low48h
            if t_entry < l48 * 0.99 and score > 15:
                item["target_entry"] = round(max(l48, price * 0.995), 2)
                item["risk_assessment"] += " | Target entry was adjusted for realism based on 48h low."
            elif t_entry > price * 1.05:
                # Catch hallucinations where entry is way too high for a short
                item["target_entry"] = round(price * 1.005, 2)
                item["risk_assessment"] += " | Bearish entry was adjusted closer to current price."
                
            # Target exit must be below entry for shorts
            if t_exit >= item["target_entry"]:
                item["target_exit"] = round(item["target_entry"] * 0.98, 2)
                item["risk_assessment"] += " | Bearish target was corrected to be below entry."
                
        # Rule 4: Stop Loss Anchoring
        s_loss = item.get("stop_loss", 0)
        if s_loss > 0 and price:
            if score >= 60: # Bullish
                # Stop loss MUST be below BOTH entry and current price
                # We anchor to the lower of the two to be safe
                ceiling = min(item["target_entry"], price)
                if s_loss >= ceiling:
                    item["stop_loss"] = round(ceiling * 0.95, 2)
                # Stop loss should be near Low48h, but at most 7% below anchor
                floor = max(l48, ceiling * 0.93)
                if item["stop_loss"] < floor:
                    item["stop_loss"] = round(floor, 2)
            elif score <= 40: # Bearish
                # Stop loss for shorts MUST be ABOVE BOTH entry and current price
                floor = max(item["target_entry"], price)
                if s_loss <= floor:
                    item["stop_loss"] = round(floor * 1.05, 2)
                # Stop loss for shorts should be capped for realism
                ceiling = min(h48 * 1.05, floor * 1.10)
                if item["stop_loss"] > ceiling:
                    item["stop_loss"] = round(ceiling, 2)

        validated.append(item)
    return validated

def get_historical_context(score: int) -> str:
    """Fetches historical performance stats for a score range and returns a string."""
    from backend.database import get_historical_stats
    stats = get_historical_stats(score)
    if not stats or stats["sample_size"] < 1:
        return "No historical data available for this score range yet."
    
    return f"""
Historical Performance for items with Score {score}±1:
- Sample Size: {stats['sample_size']} items
- Avg Move (1m): {stats['avg_1m'] * 100:+.2f}%
- Avg Move (5m): {stats['avg_5m'] * 100:+.2f}%
- Avg Move (60m): {stats['avg_60m'] * 100:+.2f}%
- Avg Move (24h): {stats['avg_24h'] * 100:+.2f}%
Use this to refine Exit/Buy price advice.
"""
