"""Fetch price data from Yahoo Finance."""

from typing import Optional
import yfinance as yf

from .models import PriceData


class PriceFetcher:
    """Fetches current price data for stocks and other securities."""
    
    def get_price(self, symbol: str) -> Optional[PriceData]:
        """
        Fetch current price data for a symbol.
        
        Args:
            symbol: Ticker symbol (e.g., "AAPL", "MSFT")
            
        Returns:
            PriceData object or None if fetch failed
        """
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            
            # Get current price - try multiple fields as Yahoo Finance varies
            current_price = (
                info.get("currentPrice") or 
                info.get("regularMarketPrice") or
                info.get("price", 0)
            )
            
            # Get market cap in billions
            market_cap_raw = info.get("marketCap", 0) or 0
            market_cap_billions = market_cap_raw / 1_000_000_000 if market_cap_raw else 0
            
            return PriceData(
                symbol=symbol.upper(),
                current_price=float(current_price),
                previous_close=float(info.get("previousClose", 0)),
                day_high=float(info.get("dayHigh", 0)),
                day_low=float(info.get("dayLow", 0)),
                volume=int(info.get("volume", 0)),
                sector=info.get("sector", "") or "",
                market_cap=market_cap_billions,
            )
        except Exception as e:
            print(f"Error fetching price for {symbol}: {e}")
            return None
    
    def get_prices(self, symbols: list[str]) -> dict[str, Optional[PriceData]]:
        """
        Fetch prices for multiple symbols.
        
        Args:
            symbols: List of ticker symbols
            
        Returns:
            Dictionary mapping symbols to their PriceData (or None if failed)
        """
        results = {}
        for symbol in symbols:
            results[symbol] = self.get_price(symbol)
        return results
