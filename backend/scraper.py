import feedparser
from typing import List, Dict, Set
import datetime
import hashlib
import re

# Mapping of tickers to company name keywords for relevance checking
TICKER_KEYWORDS = {
    "AAPL": ["apple", "iphone", "ipad", "mac", "tim cook", "cupertino"],
    "MSFT": ["microsoft", "windows", "azure", "satya nadella", "xbox", "copilot"],
    "GOOGL": ["google", "alphabet", "youtube", "android", "sundar pichai", "waymo"],
    "AMZN": ["amazon", "aws", "bezos", "prime", "alexa", "jassy"],
    "NVDA": ["nvidia", "jensen huang", "gpu", "geforce", "cuda", "ai chip"],
    "META": ["meta", "facebook", "instagram", "whatsapp", "zuckerberg", "threads"],
    "TSLA": ["tesla", "elon musk", "cybertruck", "model 3", "model y", "supercharger"],
    "AVGO": ["broadcom", "hock tan", "vmware"],
    "LLY": ["eli lilly", "lilly", "mounjaro", "tirzepatide", "weight loss drug"],
    "V": ["visa", "visa inc", "payment network"]
}

# Terms that indicate the headline is about something else
IRRELEVANT_TERMS = ["etf", "index fund", "etfs", "rivian", "oklo", "palantir", "coinbase", 
                    "crypto", "bitcoin", "ethereum", "my mom", "my sister", "retirement",
                    "mortgage", "insurance", "401k", "social security"]

def is_headline_relevant(title: str, ticker: str) -> bool:
    """Check if headline is actually relevant to the ticker."""
    title_lower = title.lower()
    
    # If headline contains ticker symbol directly ($AAPL, (AAPL), " AAPL ")
    if f"${ticker.upper()}" in title.upper():
        return True
    
    # Pattern to match ticker as a standalone word
    ticker_pattern = re.compile(rf'\b{re.escape(ticker.upper())}\b')
    if ticker_pattern.search(title.upper()):
        return True
    
    # Check for company keywords
    keywords = TICKER_KEYWORDS.get(ticker.upper(), [])
    if any(kw.lower() in title_lower for kw in keywords):
        return True
    
    # Special case for "V" (Visa) to avoid single letter matches
    if ticker.upper() == "V" and "visa" not in title_lower:
        return False
        
    return False

def fetch_yahoo_finance_news(ticker: str = "general") -> List[Dict]:
    """
    Fetches ticker-specific news from Yahoo Finance RSS.
    """
    try:
        if ticker == "general":
            rss_url = "https://finance.yahoo.com/news/rssindex"
        else:
            rss_url = f"https://finance.yahoo.com/rss/headline?s={ticker}"
        
        feed = feedparser.parse(rss_url)
        news_items = []
        
        for entry in feed.entries[:10]:
            item = {
                "title": entry.title,
                "link": entry.link,
                "published": entry.get("published", str(datetime.datetime.now())),
                "summary": entry.get("summary", entry.get("description", "")),
                "source": "Yahoo Finance"
            }
            news_items.append(item)
        
        return news_items
    except Exception as e:
        print(f"Failed to fetch Yahoo Finance news: {e}")
        return []

def fetch_cnbc_news() -> List[Dict]:
    """
    Fetches general finance news from CNBC RSS.
    """
    try:
        rss_url = "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664"
        
        feed = feedparser.parse(rss_url)
        news_items = []
        
        for entry in feed.entries[:10]:
            item = {
                "title": entry.title,
                "link": entry.link,
                "published": entry.get("published", str(datetime.datetime.now())),
                "summary": entry.get("summary", ""),
                "source": "CNBC"
            }
            news_items.append(item)
        
        return news_items
    except Exception as e:
        print(f"Failed to fetch CNBC news: {e}")
        return []

def fetch_reuters_news() -> List[Dict]:
    """
    Fetches business news from Reuters RSS.
    """
    try:
        rss_url = "https://www.reutersagency.com/feed/?taxonomy=best-topics&post_type=best"
        
        feed = feedparser.parse(rss_url)
        news_items = []
        
        for entry in feed.entries[:10]:
            item = {
                "title": entry.title,
                "link": entry.link,
                "published": entry.get("published", str(datetime.datetime.now())),
                "summary": entry.get("summary", entry.get("description", "")),
                "source": "Reuters"
            }
            news_items.append(item)
        
        return news_items
    except Exception as e:
        print(f"Failed to fetch Reuters news: {e}")
        return []

def fetch_marketwatch_news() -> List[Dict]:
    """
    Fetches market news from MarketWatch RSS.
    """
    try:
        rss_url = "http://feeds.marketwatch.com/marketwatch/topstories/"
        
        feed = feedparser.parse(rss_url)
        news_items = []
        
        for entry in feed.entries[:10]:
            item = {
                "title": entry.title,
                "link": entry.link,
                "published": entry.get("published", str(datetime.datetime.now())),
                "summary": entry.get("summary", entry.get("description", "")),
                "source": "MarketWatch"
            }
            news_items.append(item)
        
        return news_items
    except Exception as e:
        print(f"Failed to fetch MarketWatch news: {e}")
        return []

def _generate_news_hash(title: str, published: str) -> str:
    """Generate unique hash for deduplication"""
    content = f"{title}_{published}"
    return hashlib.md5(content.encode()).hexdigest()

def deduplicate_news(news_items: List[Dict]) -> List[Dict]:
    """
    Remove duplicate news items based on title similarity.
    """
    seen_hashes: Set[str] = set()
    unique_items = []
    
    for item in news_items:
        item_hash = _generate_news_hash(item["title"], item.get("published", ""))
        if item_hash not in seen_hashes:
            seen_hashes.add(item_hash)
            unique_items.append(item)
    
    return unique_items

def fetch_all_news(ticker: str = "general") -> List[Dict]:
    """
    Aggregates news from all sources and deduplicates.
    Returns sorted by most recent first.
    """
    ticker_upper = ticker.upper() if ticker else "GENERAL"
    all_news = []
    
    # Fetch ticker-specific news from Yahoo (The main reliable source for tickers)
    all_news.extend(fetch_yahoo_finance_news(ticker_upper if ticker_upper != "GENERAL" else "general"))
    
    # ONLY fetch general feeds if looking for general news or if it's the Top 10 scouring
    if ticker_upper == "GENERAL" or ticker_upper == "ALL":
        all_news.extend(fetch_cnbc_news())
        all_news.extend(fetch_reuters_news())
        all_news.extend(fetch_marketwatch_news())
    
    # Deduplicate
    unique_news = deduplicate_news(all_news)
    
    # Filter for relevance (if not general news)
    if ticker_upper != "GENERAL" and ticker_upper != "ALL":
        unique_news = [item for item in unique_news if is_headline_relevant(item["title"], ticker_upper)]
    
    # Sort by published date (most recent first)
    try:
        unique_news.sort(
            key=lambda x: datetime.datetime.strptime(
                x.get("published", ""), 
                "%a, %d %b %Y %H:%M:%S %Z"
            ) if x.get("published") else datetime.datetime.min,
            reverse=True
        )
    except:
        # If date parsing fails, just return as-is
        pass
    
    return unique_news[:20]  # Return top 20 most recent

def mock_news_for_ticker(ticker: str) -> List[Dict]:
    """
    Returns mock news for a specific ticker for demonstration.
    Kept for backward compatibility.
    """
    return [
        {
            "title": f"{ticker} sees unexpected growth in Q3",
            "link": "#",
            "published": "Tue, 06 Jan 2026 10:00:00 GMT",
            "summary": f"Analysts are surprised by {ticker}'s performance...",
            "source": "MockNews"
        },
        {
            "title": f"Regulatory concerns hit {ticker} stock",
            "link": "#",
            "published": "Tue, 06 Jan 2026 14:00:00 GMT",
            "summary": f"New regulations might impact {ticker}'s bottom line...",
            "source": "MockNews"
        }
    ]
