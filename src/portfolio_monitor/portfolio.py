"""Portfolio management - add, remove, and track investments."""

import json
from pathlib import Path
from typing import Optional

from .models import Investment, PriceData


class Portfolio:
    """Manages a collection of investments."""
    
    def __init__(self, data_file: str = "data/portfolio.json"):
        self.data_file = Path(data_file)
        self.investments: dict[str, Investment] = {}
        self._load()
    
    def _load(self) -> None:
        """Load portfolio from JSON file."""
        if self.data_file.exists():
            try:
                with open(self.data_file, "r") as f:
                    data = json.load(f)
                    for item in data.get("investments", []):
                        inv = Investment(**item)
                        self.investments[inv.symbol.upper()] = inv
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Error loading portfolio: {e}")
    
    def _save(self) -> None:
        """Save portfolio to JSON file."""
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "investments": [
                {
                    "symbol": inv.symbol,
                    "name": inv.name,
                    "shares": inv.shares,
                    "purchase_price": inv.purchase_price,
                    "purchase_date": inv.purchase_date,
                }
                for inv in self.investments.values()
            ]
        }
        with open(self.data_file, "w") as f:
            json.dump(data, f, indent=2)
    
    def add_investment(
        self,
        symbol: str,
        name: str,
        shares: float,
        purchase_price: float,
        purchase_date: Optional[str] = None,
    ) -> Investment:
        """Add a new investment to the portfolio."""
        symbol = symbol.upper()
        investment = Investment(
            symbol=symbol,
            name=name,
            shares=shares,
            purchase_price=purchase_price,
            purchase_date=purchase_date,
        )
        self.investments[symbol] = investment
        self._save()
        return investment
    
    def remove_investment(self, symbol: str) -> bool:
        """Remove an investment from the portfolio."""
        symbol = symbol.upper()
        if symbol in self.investments:
            del self.investments[symbol]
            self._save()
            return True
        return False
    
    def get_investment(self, symbol: str) -> Optional[Investment]:
        """Get a specific investment by symbol."""
        return self.investments.get(symbol.upper())
    
    def get_all_investments(self) -> list[Investment]:
        """Get all investments in the portfolio."""
        return list(self.investments.values())
    
    def get_symbols(self) -> list[str]:
        """Get all symbols in the portfolio."""
        return list(self.investments.keys())
    
    def calculate_value(
        self, prices: dict[str, Optional[PriceData]]
    ) -> dict[str, dict]:
        """
        Calculate current value and gain/loss for all investments.
        
        Args:
            prices: Dictionary of symbol -> PriceData
            
        Returns:
            Dictionary with valuation details for each investment
        """
        results = {}
        total_cost = 0.0
        total_value = 0.0
        
        for symbol, investment in self.investments.items():
            price_data = prices.get(symbol)
            if price_data:
                current_value = investment.shares * price_data.current_price
                gain_loss = current_value - investment.cost_basis
                gain_loss_pct = (gain_loss / investment.cost_basis) * 100 if investment.cost_basis > 0 else 0
                
                results[symbol] = {
                    "investment": investment,
                    "current_price": price_data.current_price,
                    "current_value": current_value,
                    "cost_basis": investment.cost_basis,
                    "gain_loss": gain_loss,
                    "gain_loss_percent": gain_loss_pct,
                    "day_change": price_data.change,
                    "day_change_percent": price_data.change_percent,
                }
                
                total_cost += investment.cost_basis
                total_value += current_value
            else:
                results[symbol] = {
                    "investment": investment,
                    "error": "Could not fetch price",
                }
        
        results["_total"] = {
            "total_cost": total_cost,
            "total_value": total_value,
            "total_gain_loss": total_value - total_cost,
            "total_gain_loss_percent": ((total_value - total_cost) / total_cost * 100) if total_cost > 0 else 0,
        }
        
        return results
