from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional

from contextlib import asynccontextmanager
from backend.scheduler import start_scheduler
from backend.database import add_user, add_to_watchlist
from backend.scraper import fetch_all_news, mock_news_for_ticker
from backend.analyzer import score_news, categorize_score, generate_advice
from backend.database import save_news_item, get_recent_news
import datetime
import os
import signal
from dotenv import load_dotenv

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start the background scheduler
    start_scheduler()
    yield
    # Clean up if needed

app = FastAPI(title="TradeSentinel API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
class NewsRequest(BaseModel):
    ticker: str

class SubscribeRequest(BaseModel):
    email: str
    ticker: str
    phone: Optional[str] = None
    strategy: str = "OPTIONS" # Default to OPTIONS
    timeframe: str = "1-week" 

class NotificationToggleRequest(BaseModel):
    email: str

@app.post("/subscribe")
def subscribe_to_ticker(request: SubscribeRequest):
    emails = [e.strip() for e in request.email.split(",") if e.strip()]
    phones = [p.strip() for p in request.phone.split(",") if p.strip()] if request.phone else []
    
    if not request.ticker or not request.ticker.strip():
        return {"error": "Ticker symbol cannot be empty"}
    
    ticker_display = "the Top 10 stocks" if request.ticker.upper() == "ALL" else request.ticker.upper()
    
    for i, email in enumerate(emails):
        # Pairing logic: If phone count matches email count, use index. 
        # Otherwise, if one phone is provided, use it for all.
        user_phone = None
        if len(phones) == len(emails):
            user_phone = phones[i]
        elif len(phones) == 1:
            user_phone = phones[0]
        elif len(phones) > 0:
            user_phone = phones[0] # Fallback to first phone if mismatch
            
        add_user(email, user_phone)
        add_to_watchlist(email, request.ticker.upper(), request.strategy, request.timeframe)
        
        # Automated Confirmation Alert
        from backend.notifications import send_alert
        welcome_msg = f"Welcome to Catalyst! 🚀 You are now subscribed to {ticker_display} alerts (Strategy: {request.strategy}). We will monitor the markets 24/7 for you."
        
        send_alert(email, "Welcome to Catalyst", welcome_msg, "email")
        if user_phone:
            send_alert(user_phone, "Catalyst Welcome", f"Catalyst Alert: {email} is now subscribed to {ticker_display}.", "sms")
            
        # Send Welcome Digest (Most recent significant news)
        send_welcome_digest(email, request.ticker.upper(), request.strategy)

    # Trigger an immediate scour
    if emails:
        from backend.scheduler import trigger_immediate_scour
        trigger_immediate_scour()

    return {"message": f"Subscribed {len(emails)} user(s) to {ticker_display} with strategy {request.strategy}"}

def send_welcome_digest(email: str, ticker: str, strategy: str):
    """Sends the last 3-5 high-impact alerts to a new user immediately."""
    from backend.database import get_recent_news
    from backend.notifications import send_alert
    import logging
    logger = logging.getLogger("Catalyst.Main")
    
    logger.info(f"Generating Welcome Digest for {email} (Ticker: {ticker}, Strategy: {strategy})")
    recent_news = get_recent_news(limit=50) 
    digest_items = []
    
    for item in recent_news:
        if ticker != "ALL" and item["ticker"] != ticker:
            continue
            
        score = item.get("score", 50)
        should_include = False
        if strategy == "OPTIONS":
            if score <= 30 or score >= 70: # Standard criteria
                should_include = True
        else: # LONG_TERM
            if score <= 30:
                should_include = True
                
        if should_include:
            digest_items.append(item)
            if len(digest_items) >= 3:
                break
                
    if digest_items:
        logger.info(f"Sending digest with {len(digest_items)} items to {email}")
        digest_msg = "Here are the most recent high-impact alerts for your watchlist:\n\n"
        for item in digest_items:
            digest_msg += f"--- {item['ticker']} ({item['category']}) ---\n"
            digest_msg += f"Headline: {item['title']}\n"
            digest_msg += f"Strategic Advice: {item['advice_options'] if strategy == 'OPTIONS' else item['advice_stocks']}\n\n"
        
        digest_msg += "Detailed technical targets and live price tracking will be sent as new market catalysts are detected.\n"
        digest_msg += "\n---\nDisclaimer: Trading involves significant risk. Our AI alerts are for informational purposes only. Consult with a financial advisor before making any investment decisions."
        
        from backend.notifications import send_alert
        send_alert(email, "Your Catalyst Market Digest", digest_msg, "email")
    else:
        logger.warning(f"No digest items found for {email}")

@app.get("/")
def read_root():
    return {"message": "TradeSentinel API is running", "endpoints": ["/analyze", "/news", "/subscribe", "/auth/register", "/auth/login", "/user/preferences"]}


# ============== AUTHENTICATION ENDPOINTS ==============

class RegisterRequest(BaseModel):
    email: str
    password: str
    phone: Optional[str] = None

class LoginRequest(BaseModel):
    email: str
    password: str

class GoogleAuthRequest(BaseModel):
    email: str
    google_id: str
    name: Optional[str] = None

class PreferencesUpdateRequest(BaseModel):
    email: str
    phone: Optional[str] = None
    strategy: str = "OPTIONS"
    timeframe: str = "1-week"
    tickers: List[str] = []

@app.post("/auth/register")
def register_user(request: RegisterRequest):
    """Register a new user with email and password."""
    import bcrypt
    from backend.database import get_user_by_email, add_user
    
    # Check if user already exists
    existing = get_user_by_email(request.email)
    if existing and existing.get("password_hash"):
        return {"detail": "User already exists"}, 400
    
    # Hash the password
    password_hash = bcrypt.hashpw(request.password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    # Create user
    add_user(request.email, request.phone, password_hash=password_hash)
    
    return {"message": "User registered successfully", "email": request.email}

@app.post("/auth/login")
def login_user(request: LoginRequest):
    """Authenticate user with email and password."""
    import bcrypt
    from backend.database import get_user_by_email
    
    user = get_user_by_email(request.email)
    if not user:
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not user.get("password_hash"):
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Please sign in with Google or register first")
    
    if not bcrypt.checkpw(request.password.encode('utf-8'), user["password_hash"].encode('utf-8')):
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    return {"email": user["email"], "message": "Login successful"}

@app.post("/auth/google")
def google_auth(request: GoogleAuthRequest):
    """Create or update user from Google OAuth."""
    from backend.database import add_user
    
    add_user(request.email, google_id=request.google_id)
    
    return {"message": "Google user synced successfully", "email": request.email}

@app.get("/user/preferences")
def get_preferences(email: str):
    """Get user preferences and watchlist."""
    from backend.database import get_user
    
    user = get_user(email)
    if not user:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="User not found")
    
    return user

@app.put("/user/preferences")
def update_preferences(request: PreferencesUpdateRequest):
    """Update user preferences and watchlist."""
    from backend.database import get_user_by_email, update_user_phone, add_to_watchlist, remove_from_watchlist, get_user
    
    user = get_user_by_email(request.email)
    if not user:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="User not found")
    
    # Update phone if provided
    if request.phone is not None:
        update_user_phone(request.email, request.phone)
    
    # Get current watchlist to determine what to add/remove
    current_user = get_user(request.email)
    current_tickers = set(w["ticker"] for w in current_user.get("watchlist", []))
    new_tickers = set(request.tickers)
    
    # Remove tickers no longer in list
    for ticker in current_tickers - new_tickers:
        remove_from_watchlist(request.email, ticker)
    
    # Add or update tickers
    for ticker in new_tickers:
        add_to_watchlist(request.email, ticker, request.strategy, request.timeframe)
    
    return {"message": "Preferences updated successfully"}


@app.post("/analyze")
def analyze_stock(request: NewsRequest):
    try:
        ticker = request.ticker.upper()
        
        # 1. Fetch News
        # For demo, if ticker is generic, fetch RSS, else use mock
        if ticker in ["AAPL", "GOOG", "TSLA", "MSFT"]:
            raw_news = mock_news_for_ticker(ticker)
        else:
            # Fallback to general news logic or empty
            raw_news = mock_news_for_ticker(ticker) # Using mock for all specific tickers for consistent demo

        from backend.stock_data import get_company_context, get_company_context_data, get_market_mood
        from backend.analyzer import score_news_batch
        
        # 1. Fetch Ticker Context
        context = get_company_context(ticker)
        context_data = get_company_context_data(ticker)
        mood_data = get_market_mood()
        
        analyzed_news = []
        headlines = fetch_all_news(ticker)
        
        from backend.stock_data import get_market_status, get_current_price
        market = get_market_status()
        price = get_current_price(ticker) if market["is_open"] else context_data.get("current_price")
        
        price_tag = f" | PRICE: ${price:.2f}" if price else ""
        rsi_val = context_data.get("rsi") if context_data else None
        rsi_tag = f" | RSI: {rsi_val:.1f}" if rsi_val else ""
        
        # Prepare batch for analyzer (including price, RSI, and 48h price range context in the headline string)
        h48_val = context_data.get("high_48h")
        l48_val = context_data.get("low_48h")
        h48_tag = f" [HIGH48H: ${h48_val:.2f}]" if h48_val else ""
        l48_tag = f" [LOW48H: ${l48_val:.2f}]" if l48_val else ""
        analysis_batch = [f"{ticker}: {item['title']} [PRICE: ${price:.2f}] [RSI: {rsi_val:.1f}]{h48_tag}{l48_tag}" for item in headlines[:10]]
        
        # Pass current price and range for post-processing validation
        sanity_data = {"current_price": price, "high_48h": h48_val, "low_48h": l48_val}
        analysis_results = score_news_batch(
            analysis_batch, 
            sanity_data=sanity_data,
            market_mood=mood_data
        )

        total_score = 0
        
        for i, item in enumerate(headlines[:10]): # Iterate through original headlines to match with results
            res = analysis_results[i]
            score = res["score"]
            category = categorize_score(score)
            
            processed_item = {
                **item,
                "score": score,
                "category": category,
                "advice_stocks": res["advice_stocks"],
                "advice_options": res["advice_options"],
                "target_entry": res.get("target_entry"),
                "target_exit": res.get("target_exit"),
                "rsi": rsi_val,
                "ticker": ticker,
                "timestamp": datetime.datetime.now().isoformat()
            }
            analyzed_news.append(processed_item)
            save_news_item(processed_item)
            total_score += score

        # 3. Aggregate Score
        avg_score = int(total_score / len(analyzed_news)) if analyzed_news else 50
        
        # 4. Generate Advice
        advice = generate_advice(avg_score, ticker)

        return {
            "ticker": ticker,
            "advice": advice,
            "score": avg_score,
            "category": categorize_score(avg_score),
            "news": analyzed_news
        }
    except Exception as e:
        import traceback
        print(f"ERROR ANALYZING TICKER: {e}")
        traceback.print_exc()
        return {"error": str(e)}

@app.get("/news")
def get_feed():
    # Return all recent news
    return get_recent_news()

@app.get("/alpha/history")
def get_alpha_history():
    """Returns the cumulative profit history for charting."""
    from backend.database import get_cumulative_pnl_history
    try:
        data = get_cumulative_pnl_history()
        return data
    except Exception as e:
        print(f"Error fetching alpha history: {e}")
        return []

@app.get("/shutdown")
async def shutdown(key: str):
    """
    Remotely shut down the server for maintenance.
    Requires a valid SHUTDOWN_KEY from .env.
    """
    secret = os.getenv("SHUTDOWN_KEY", "DEFAULT_SECURE_KEY_123")
    if key == secret:
        print("\n!!! REMOTE SHUTDOWN INITIATED !!!")
        # Use signal to gracefully stop uvicorn
        os.kill(os.getpid(), signal.SIGINT)
        return {"message": "Shutting down... Goodbye!"}
    else:
        return {"error": "Invalid shutdown key"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
@app.get("/users/notifications/status")
def get_notif_status(email: str):
    from backend.database import get_user_notification_status
    status = get_user_notification_status(email)
    return {"enabled": status}

@app.post("/users/notifications/toggle")
def toggle_notif(request: NotificationToggleRequest):
    from backend.database import toggle_notifications
    from backend.notifications import send_email
    
    new_status = toggle_notifications(request.email)
    
    # Send confirmation email
    status_text = "RESTARTED" if new_status else "PAUSED"
    emoji = "▶️" if new_status else "⏸️"
    subject = f"Catalyst Notifications {status_text}"
    message = f"You have successfully {status_text.lower()} your AI stock alerts. {emoji}\n\n"
    if new_status:
        message += "You will now receive high-impact catalyst alerts as they happen."
    else:
        message += "You will no longer receive alerts until you restart them from your settings."
    
    send_email(request.email, subject, message)
    
    return {"enabled": new_status, "message": f"Notifications {status_text.lower()}"}
