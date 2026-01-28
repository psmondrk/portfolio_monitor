"""Price alert management and checking."""

import json
from pathlib import Path
from typing import Optional

from .models import AlertType, PriceAlert, PriceData


class AlertManager:
    """Manages price alerts for portfolio investments."""
    
    def __init__(self, data_file: str = "data/alerts.json"):
        self.data_file = Path(data_file)
        self.alerts: list[PriceAlert] = []
        self._load()
    
    def _load(self) -> None:
        """Load alerts from JSON file."""
        if self.data_file.exists():
            try:
                with open(self.data_file, "r") as f:
                    data = json.load(f)
                    for item in data.get("alerts", []):
                        item["alert_type"] = AlertType(item["alert_type"])
                        self.alerts.append(PriceAlert(**item))
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Error loading alerts: {e}")
    
    def _save(self) -> None:
        """Save alerts to JSON file."""
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "alerts": [
                {
                    "symbol": alert.symbol,
                    "alert_type": alert.alert_type.value,
                    "threshold": alert.threshold,
                    "enabled": alert.enabled,
                    "triggered": alert.triggered,
                    "created_at": alert.created_at,
                }
                for alert in self.alerts
            ]
        }
        with open(self.data_file, "w") as f:
            json.dump(data, f, indent=2)
    
    def add_alert(
        self,
        symbol: str,
        alert_type: AlertType,
        threshold: float,
    ) -> PriceAlert:
        """Add a new price alert."""
        alert = PriceAlert(
            symbol=symbol.upper(),
            alert_type=alert_type,
            threshold=threshold,
        )
        self.alerts.append(alert)
        self._save()
        return alert
    
    def remove_alert(self, index: int) -> bool:
        """Remove an alert by index."""
        if 0 <= index < len(self.alerts):
            self.alerts.pop(index)
            self._save()
            return True
        return False
    
    def get_alerts_for_symbol(self, symbol: str) -> list[PriceAlert]:
        """Get all alerts for a specific symbol."""
        symbol = symbol.upper()
        return [a for a in self.alerts if a.symbol == symbol]
    
    def get_all_alerts(self) -> list[PriceAlert]:
        """Get all alerts."""
        return self.alerts
    
    def check_alerts(
        self, prices: dict[str, Optional[PriceData]]
    ) -> list[tuple[PriceAlert, PriceData]]:
        """
        Check all alerts against current prices.
        
        Args:
            prices: Dictionary of symbol -> PriceData
            
        Returns:
            List of (alert, price_data) tuples for triggered alerts
        """
        triggered = []
        
        for alert in self.alerts:
            if not alert.enabled:
                continue
                
            price_data = prices.get(alert.symbol)
            if not price_data:
                continue
            
            current_price = price_data.current_price
            is_triggered = False
            
            if alert.alert_type == AlertType.ABOVE and current_price >= alert.threshold:
                is_triggered = True
            elif alert.alert_type == AlertType.BELOW and current_price <= alert.threshold:
                is_triggered = True
            
            if is_triggered and not alert.triggered:
                alert.triggered = True
                triggered.append((alert, price_data))
        
        if triggered:
            self._save()
        
        return triggered
    
    def reset_alert(self, index: int) -> bool:
        """Reset a triggered alert so it can trigger again."""
        if 0 <= index < len(self.alerts):
            self.alerts[index].triggered = False
            self._save()
            return True
        return False
    
    def enable_alert(self, index: int, enabled: bool = True) -> bool:
        """Enable or disable an alert."""
        if 0 <= index < len(self.alerts):
            self.alerts[index].enabled = enabled
            self._save()
            return True
        return False
