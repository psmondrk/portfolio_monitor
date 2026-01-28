"""Fetch top market movers from Yahoo Finance."""

from dataclasses import dataclass
from typing import Optional
import requests
import yfinance as yf


@dataclass
class MarketMover:
    """Represents a top market mover."""
    symbol: str
    name: str
    price: float
    change_pct: float
    market: str  # 'US' or 'EU'
    sector: str = ""
    market_cap: float = 0  # in billions
    trend_streak: int = 0  # Consecutive days of same direction (positive=up, negative=down)


class MarketMoversFetcher:
    """Fetches top gainers and losers from US and European markets."""
    
    # Yahoo Finance screener API
    SCREENER_URL = "https://query1.finance.yahoo.com/v1/finance/screener/predefined/saved"
    
    # Predefined screener names
    US_GAINERS = "day_gainers"
    US_LOSERS = "day_losers"
    EU_GAINERS = "europe_gainers"
    EU_LOSERS = "europe_losers"
    
    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
    
    def _fetch_screener(self, screener_name: str, market: str, count: int = 5) -> list[MarketMover]:
        """Fetch data from Yahoo Finance screener."""
        try:
            params = {
                "scrIds": screener_name,
                "count": count,
            }
            response = requests.get(
                self.SCREENER_URL,
                params=params,
                headers=self.headers,
                timeout=10,
            )
            response.raise_for_status()
            data = response.json()
            
            movers = []
            quotes = data.get("finance", {}).get("result", [{}])[0].get("quotes", [])
            
            for quote in quotes[:count]:
                # Get market cap in billions
                market_cap_raw = quote.get("marketCap", 0) or 0
                market_cap_billions = market_cap_raw / 1_000_000_000 if market_cap_raw else 0
                
                movers.append(MarketMover(
                    symbol=quote.get("symbol", ""),
                    name=quote.get("shortName", quote.get("longName", "")),
                    price=quote.get("regularMarketPrice", 0),
                    change_pct=quote.get("regularMarketChangePercent", 0),
                    market=market,
                    sector=quote.get("sector", "") or "",
                    market_cap=market_cap_billions,
                ))
            
            return movers
            
        except Exception:
            return []
    
    def get_top_gainers(self, count: int = 5) -> dict[str, list[MarketMover]]:
        """
        Get top gainers from US and European markets.
        
        Returns:
            Dict with 'US' and 'EU' keys containing lists of MarketMover
        """
        return {
            "US": self._fetch_screener(self.US_GAINERS, "US", count),
            "EU": self._fetch_screener(self.EU_GAINERS, "EU", count),
        }
    
    def get_top_losers(self, count: int = 5) -> dict[str, list[MarketMover]]:
        """
        Get top losers from US and European markets.
        
        Returns:
            Dict with 'US' and 'EU' keys containing lists of MarketMover
        """
        return {
            "US": self._fetch_screener(self.US_LOSERS, "US", count),
            "EU": self._fetch_screener(self.EU_LOSERS, "EU", count),
        }
    
    def get_all_movers(self, count: int = 5) -> dict[str, dict[str, list[MarketMover]]]:
        """
        Get all top movers (gainers and losers) from both markets.
        
        Returns:
            Dict with 'gainers' and 'losers' keys, each containing market data
        """
        result = {
            "gainers": self.get_top_gainers(count),
            "losers": self.get_top_losers(count),
        }
        
        # Calculate trend streaks for all movers
        all_movers = []
        for market_movers in result["gainers"].values():
            all_movers.extend(market_movers)
        for market_movers in result["losers"].values():
            all_movers.extend(market_movers)
        
        self._calculate_trend_streaks(all_movers)
        
        return result
    
    def _calculate_trend_streaks(self, movers: list[MarketMover]) -> None:
        """
        Calculate consecutive day trend streaks for each mover.
        Updates the trend_streak field in place.
        """
        for mover in movers:
            try:
                # Fetch last 30 days of historical data
                ticker = yf.Ticker(mover.symbol)
                hist = ticker.history(period="1mo")
                
                if hist.empty or len(hist) < 2:
                    continue
                
                # Calculate daily changes
                hist['Change'] = hist['Close'].diff()
                
                # Count consecutive days in same direction (from most recent)
                streak = 0
                changes = hist['Change'].dropna().tolist()
                
                if not changes:
                    continue
                
                # Start from most recent day
                current_direction = 1 if changes[-1] > 0 else -1
                
                for change in reversed(changes):
                    if (change > 0 and current_direction > 0) or (change < 0 and current_direction < 0):
                        streak += 1
                    else:
                        break
                
                # Make streak negative for downtrends
                mover.trend_streak = streak * current_direction
                
            except Exception:
                mover.trend_streak = 0
