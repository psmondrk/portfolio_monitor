"""Fetch news data from Finnhub."""

import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional
import requests


@dataclass
class NewsItem:
    """Represents a news article."""
    headline: str
    source: str
    url: str
    timestamp: datetime


# Keywords that typically indicate price-moving news
PRICE_IMPACT_KEYWORDS = [
    # Earnings & financials
    "earnings", "revenue", "profit", "loss", "eps", "guidance", "forecast",
    "beat", "miss", "quarterly", "annual report", "fiscal",
    # Corporate actions
    "merger", "acquisition", "acquire", "buyout", "takeover", "deal",
    "spinoff", "spin-off", "ipo", "offering", "buyback", "dividend",
    # Analyst actions
    "upgrade", "downgrade", "price target", "rating", "analyst",
    # Regulatory & legal
    "fda", "approval", "lawsuit", "settlement", "investigation", "sec",
    "regulatory", "antitrust", "fine", "penalty",
    # Major events
    "layoff", "restructur", "ceo", "executive", "resign", "appoint",
    "contract", "partnership", "launch", "recall", "shortage",
    # Market sentiment
    "surge", "plunge", "soar", "crash", "rally", "tumble", "jump", "drop",
]


class NewsFetcher:
    """Fetches news for stock symbols using Finnhub API."""
    
    BASE_URL = "https://finnhub.io/api/v1"
    
    def __init__(self, api_key: Optional[str] = None, price_impact_only: bool = True):
        """
        Initialize the news fetcher.
        
        Args:
            api_key: Finnhub API key. If not provided, reads from FINNHUB_API_KEY env var.
            price_impact_only: If True, only return news likely to affect stock price.
        """
        self.api_key = api_key or os.environ.get("FINNHUB_API_KEY")
        self.price_impact_only = price_impact_only
        if not self.api_key:
            self.api_key = None  # Will skip news fetching if no key
    
    def get_latest_news(self, symbol: str) -> Optional[NewsItem]:
        """
        Fetch the most recent news for a symbol.
        
        Args:
            symbol: Ticker symbol (e.g., "AAPL")
            
        Returns:
            NewsItem or None if no news found or API key not set
        """
        if not self.api_key:
            return None
        
        try:
            # Get news from last 7 days
            to_date = datetime.now()
            from_date = to_date - timedelta(days=7)
            
            response = requests.get(
                f"{self.BASE_URL}/company-news",
                params={
                    "symbol": symbol.upper(),
                    "from": from_date.strftime("%Y-%m-%d"),
                    "to": to_date.strftime("%Y-%m-%d"),
                    "token": self.api_key,
                },
                timeout=10,
            )
            response.raise_for_status()
            
            news_list = response.json()
            
            if news_list and len(news_list) > 0:
                # Find the most recent price-impacting article
                for article in news_list:
                    headline = article.get("headline", "")
                    
                    # If filtering is enabled, check for price-impact keywords
                    if self.price_impact_only:
                        headline_lower = headline.lower()
                        if not any(kw in headline_lower for kw in PRICE_IMPACT_KEYWORDS):
                            continue
                    
                    return NewsItem(
                        headline=headline,
                        source=article.get("source", ""),
                        url=article.get("url", ""),
                        timestamp=datetime.fromtimestamp(article.get("datetime", 0)),
                    )
            
            return None
            
        except Exception:
            return None
    
    def get_news_for_symbols(self, symbols: list[str]) -> dict[str, Optional[NewsItem]]:
        """
        Fetch latest news for multiple symbols.
        
        Args:
            symbols: List of ticker symbols
            
        Returns:
            Dictionary mapping symbols to their latest NewsItem (or None)
        """
        results = {}
        for symbol in symbols:
            results[symbol] = self.get_latest_news(symbol)
        return results
