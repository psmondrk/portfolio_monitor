"""Data models for portfolio investments and alerts."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class AlertType(Enum):
    """Type of price alert."""
    ABOVE = "above"  # Trigger when price goes above threshold
    BELOW = "below"  # Trigger when price goes below threshold


@dataclass
class Investment:
    """Represents a single investment in the portfolio."""
    symbol: str  # Ticker symbol (e.g., "AAPL", "MSFT")
    name: str  # Company/asset name
    shares: float  # Number of shares owned
    purchase_price: float  # Price per share when purchased
    purchase_date: Optional[str] = None  # Date of purchase (YYYY-MM-DD)
    
    @property
    def cost_basis(self) -> float:
        """Total amount invested."""
        return self.shares * self.purchase_price


@dataclass
class PriceAlert:
    """Represents a price alert for an investment."""
    symbol: str  # Ticker symbol
    alert_type: AlertType  # Above or below threshold
    threshold: float  # Price threshold
    enabled: bool = True  # Whether alert is active
    triggered: bool = False  # Whether alert has been triggered
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class PriceData:
    """Current price information for a symbol."""
    symbol: str
    current_price: float
    previous_close: float
    day_high: float
    day_low: float
    volume: int
    sector: str = ""
    market_cap: float = 0  # in billions
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    
    @property
    def change(self) -> float:
        """Price change from previous close."""
        return self.current_price - self.previous_close
    
    @property
    def change_percent(self) -> float:
        """Percentage change from previous close."""
        if self.previous_close == 0:
            return 0.0
        return (self.change / self.previous_close) * 100
