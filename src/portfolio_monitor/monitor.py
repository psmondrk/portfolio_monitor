"""Background monitoring for continuous price updates and alert checking."""

import signal
import sys
import threading
import time
from datetime import datetime, timedelta
from typing import Optional

from .alerts import AlertManager
from .market_movers import MarketMoversFetcher
from .models import AlertType
from .news_fetcher import NewsFetcher
from .portfolio import Portfolio
from .price_fetcher import PriceFetcher


class BackgroundMonitor:
    """Monitors portfolio prices and alerts in the background."""
    
    def __init__(
        self,
        portfolio: Portfolio,
        alert_manager: AlertManager,
        fetcher: PriceFetcher,
        news_fetcher: Optional[NewsFetcher] = None,
        interval: int = 10,
    ):
        """
        Initialize the background monitor.
        
        Args:
            portfolio: Portfolio instance
            alert_manager: AlertManager instance
            fetcher: PriceFetcher instance
            news_fetcher: NewsFetcher instance (optional)
            interval: Refresh interval in seconds (default: 10)
        """
        self.portfolio = portfolio
        self.alert_manager = alert_manager
        self.fetcher = fetcher
        self.news_fetcher = news_fetcher or NewsFetcher()
        self.interval = interval
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._previous_prices = {}
        self._news_cache = {}
        # Track price history for trend analysis: {symbol: [(timestamp, price), ...]}
        self._price_history: dict[str, list[tuple[datetime, float]]] = {}
        # Track current trend: {symbol: (direction, start_time)} where direction is 'up', 'down', or 'flat'
        self._trends: dict[str, tuple[str, datetime]] = {}
        # Market movers fetcher
        self._market_movers_fetcher = MarketMoversFetcher()
        self._market_movers_cache = None
    
    def start(self) -> None:
        """Start the background monitoring."""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        
        # Set up signal handler for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
    
    def stop(self) -> None:
        """Stop the background monitoring."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
    
    def _signal_handler(self, signum, frame):
        """Handle Ctrl+C signal."""
        self.running = False
    
    def _monitor_loop(self) -> None:
        """Main monitoring loop that runs in background thread."""
        while self.running:
            try:
                self._update_prices()
                time.sleep(self.interval)
            except Exception as e:
                print(f"\nError during monitoring: {e}")
                time.sleep(self.interval)
    
    def _update_prices(self) -> None:
        """Fetch prices and check alerts."""
        with self._lock:
            # Collect all symbols to monitor
            symbols = set(self.portfolio.get_symbols())
            for alert in self.alert_manager.get_all_alerts():
                symbols.add(alert.symbol)
            
            if not symbols:
                return
            
            # Fetch current prices
            prices = self.fetcher.get_prices(list(symbols))
            
            # Fetch news for portfolio symbols
            self._news_cache = self.news_fetcher.get_news_for_symbols(list(symbols))
            
            # Fetch market movers (10 each)
            self._market_movers_cache = self._market_movers_fetcher.get_all_movers(count=10)
            
            # Check for alerts
            triggered = self.alert_manager.check_alerts(prices)
            
            # Update price history and trends
            self._update_trends(prices)
            
            # Display update
            self._display_update(prices, triggered, self._news_cache)
            
            # Store prices for next comparison
            self._previous_prices = {
                symbol: data.current_price 
                for symbol, data in prices.items() 
                if data is not None
            }
    
    def _update_trends(self, prices) -> None:
        """Update price history and trend tracking."""
        now = datetime.now()
        
        for symbol, price_data in prices.items():
            if price_data is None:
                continue
            
            current_price = price_data.current_price
            
            # Initialize history if needed
            if symbol not in self._price_history:
                self._price_history[symbol] = []
            
            # Add current price to history
            self._price_history[symbol].append((now, current_price))
            
            # Keep only last 30 minutes of history
            cutoff = now - timedelta(minutes=30)
            self._price_history[symbol] = [
                (ts, p) for ts, p in self._price_history[symbol] if ts > cutoff
            ]
            
            # Determine current direction
            if symbol in self._previous_prices:
                prev_price = self._previous_prices[symbol]
                if current_price > prev_price:
                    direction = 'up'
                elif current_price < prev_price:
                    direction = 'down'
                else:
                    direction = 'flat'
                
                # Update trend tracking
                if symbol not in self._trends:
                    self._trends[symbol] = (direction, now)
                else:
                    prev_direction, trend_start = self._trends[symbol]
                    if direction != prev_direction and direction != 'flat':
                        # Trend changed, reset start time
                        self._trends[symbol] = (direction, now)
                    elif direction == 'flat':
                        # Keep previous trend direction during flat periods
                        pass
            else:
                # First observation
                self._trends[symbol] = ('flat', now)
    
    def _get_trend_duration(self, symbol: str) -> str:
        """Get human-readable trend duration for a symbol."""
        if symbol not in self._trends:
            return "New"
        
        direction, start_time = self._trends[symbol]
        duration = datetime.now() - start_time
        
        if duration.total_seconds() < 60:
            return f"{int(duration.total_seconds())}s"
        elif duration.total_seconds() < 3600:
            return f"{int(duration.total_seconds() / 60)}m"
        else:
            return f"{duration.total_seconds() / 3600:.1f}h"
    
    def _get_change_pct(self, symbol: str, current_price: float) -> Optional[float]:
        """Calculate percentage change from previous price."""
        if symbol in self._previous_prices:
            prev_price = self._previous_prices[symbol]
            if prev_price > 0:
                return ((current_price - prev_price) / prev_price) * 100
        return None

    def _display_update(self, prices, triggered, news) -> None:
        """Display the current status."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Move cursor to home position only (no clear - overwrite in place)
        print("\033[H", end="")
        
        # Line width for padding (to overwrite previous content)
        WIDTH = 140
        
        print(f"{'=' * 120:<{WIDTH}}")
        print(f"{'PORTFOLIO MONITOR - Last Update: ' + timestamp:<{WIDTH}}")
        print(f"{'Refresh Interval: ' + str(self.interval) + ' seconds | Press Ctrl+C to stop':<{WIDTH}}")
        print(f"{'=' * 120:<{WIDTH}}")
        
        if not prices:
            print(f"{'No symbols to monitor. Add investments or alerts first.':<{WIDTH}}")
            return
        
        # Display prices
        print(f"{'Symbol':<8} {'Price':>11} {'Change':>14} {'Sector':<15} {'Mkt Cap':>10} {'Status':<12} {'News':<40}".ljust(WIDTH))
        print(f"{'-' * 130:<{WIDTH}}")
        
        for symbol, price_data in sorted(prices.items()):
            if price_data is None:
                print(f"{symbol:<8} {'N/A':>11} {'N/A':>14} {'Error fetching':<18} {'':60}".ljust(WIDTH))
                continue
            
            # Calculate change from previous price
            change_str = ""
            if symbol in self._previous_prices:
                prev_price = self._previous_prices[symbol]
                change = price_data.current_price - prev_price
                change_pct = (change / prev_price * 100) if prev_price > 0 else 0
                
                if change > 0:
                    change_str = f"+${change:.2f} (+{change_pct:.2f}%)"
                elif change < 0:
                    change_str = f"-${abs(change):.2f} ({change_pct:.2f}%)"
                else:
                    change_str = "No change"
            else:
                change_str = "First update"
            
            # Check if symbol has alerts
            symbol_alerts = self.alert_manager.get_alerts_for_symbol(symbol)
            status = ""
            if symbol_alerts:
                active_alerts = [a for a in symbol_alerts if a.enabled and not a.triggered]
                if active_alerts:
                    status = f"{len(active_alerts)} alert(s)"
            
            # Get sector and market cap
            sector = price_data.sector[:13] + ".." if len(price_data.sector) > 15 else price_data.sector
            if price_data.market_cap >= 1000:
                mkt_cap_str = f"${price_data.market_cap/1000:.1f}T"
            elif price_data.market_cap >= 1:
                mkt_cap_str = f"${price_data.market_cap:.1f}B"
            else:
                mkt_cap_str = f"${price_data.market_cap*1000:.0f}M"
            
            # Get latest news headline
            news_headline = ""
            news_item = news.get(symbol)
            if news_item:
                headline = news_item.headline
                if len(headline) > 38:
                    headline = headline[:35] + "..."
                news_headline = headline
            
            print(f"{symbol:<8} ${price_data.current_price:>10,.2f} {change_str:>14} {sector:<15} {mkt_cap_str:>10} {status:<12} {news_headline:<40}".ljust(WIDTH))
        
        # Display market-wide movers
        self._display_market_movers(WIDTH)
        
        # Display triggered alerts
        if triggered:
            print(f"{'!' * 120:<{WIDTH}}")
            print(f"{'ALERTS TRIGGERED!':<{WIDTH}}")
            print(f"{'!' * 120:<{WIDTH}}")
            for alert, price_data in triggered:
                direction = "above" if alert.alert_type == AlertType.ABOVE else "below"
                print(f"  🔔 {alert.symbol}: Price ${price_data.current_price:,.2f} is {direction} ${alert.threshold:,.2f}".ljust(WIDTH))
            print(f"{'!' * 120:<{WIDTH}}")
        
        print(f"{'=' * 120:<{WIDTH}}")
        # Clear any leftover lines from previous render
        print("\033[J", end="")
    
    def _format_trend_streak(self, streak: int) -> str:
        """Format trend streak for display."""
        if streak == 0:
            return "--"
        
        days = abs(streak)
        if streak > 0:
            return f"↑{days}d"
        else:
            return f"↓{days}d"
    
    def _extract_domain(self, url: str) -> str:
        """Extract short domain from URL."""
        try:
            # Remove protocol
            domain = url.split("://")[-1]
            # Get domain part
            domain = domain.split("/")[0]
            # Remove www.
            if domain.startswith("www."):
                domain = domain[4:]
            return domain
        except Exception:
            return "link"
    
    def _display_market_movers(self, width: int = 140) -> None:
        """Display market-wide top gainers and losers with news."""
        if not self._market_movers_cache:
            return
        
        gainers = self._market_movers_cache.get("gainers", {})
        losers = self._market_movers_cache.get("losers", {})
        
        # Combine US and EU movers
        all_gainers = gainers.get("US", []) + gainers.get("EU", [])
        all_losers = losers.get("US", []) + losers.get("EU", [])
        
        # Sort by change percentage
        all_gainers = sorted(all_gainers, key=lambda x: x.change_pct, reverse=True)[:10]
        all_losers = sorted(all_losers, key=lambda x: x.change_pct)[:10]
        
        # Fetch news for all mover symbols
        mover_symbols = [m.symbol for m in all_gainers + all_losers]
        mover_news = self.news_fetcher.get_news_for_symbols(mover_symbols)
        
        print(f"{'=' * 120:<{width}}")
        print(f"{'MARKET MOVERS (US & Europe)':<{width}}")
        print(f"{'=' * 120:<{width}}")
        
        # Helper to format market cap
        def fmt_mkt_cap(cap):
            if cap >= 1000:
                return f"${cap/1000:.1f}T"
            elif cap >= 1:
                return f"${cap:.1f}B"
            elif cap > 0:
                return f"${cap*1000:.0f}M"
            return "--"
        
        # Display gainers
        print(f"📈 TOP 10 GAINERS".ljust(width))
        print(f"  {'Symbol':<8} {'Name':<18} {'Sector':<12} {'Mkt Cap':>8} {'Price':>10} {'Chg%':>7} {'Trend':>5} {'News':<45}".ljust(width))
        print(f"{'-' * 130:<{width}}")
        if all_gainers:
            for mover in all_gainers:
                news_item = mover_news.get(mover.symbol)
                trend_str = self._format_trend_streak(mover.trend_streak)
                name = mover.name[:16] + ".." if len(mover.name) > 18 else mover.name
                sector = mover.sector[:10] + ".." if len(mover.sector) > 12 else mover.sector
                mkt_cap = fmt_mkt_cap(mover.market_cap)
                
                # Build compact news string with clickable hyperlink
                news_str = ""
                if news_item:
                    headline = news_item.headline[:43] + "..." if len(news_item.headline) > 46 else news_item.headline
                    if news_item.url:
                        # OSC 8 hyperlink: \033]8;;URL\033\TEXT\033]8;;\033\
                        news_str = f"\033]8;;{news_item.url}\033\\{headline}\033]8;;\033\\"
                    else:
                        news_str = headline
                
                print(f"  {mover.symbol:<8} {name:<18} {sector:<12} {mkt_cap:>8} ${mover.price:>8,.2f} +{mover.change_pct:>5.2f}% {trend_str:>5} {news_str}".ljust(width))
        else:
            print(f"  (no data available)".ljust(width))
        
        # Display losers
        print(f"📉 TOP 10 LOSERS".ljust(width))
        print(f"  {'Symbol':<8} {'Name':<18} {'Sector':<12} {'Mkt Cap':>8} {'Price':>10} {'Chg%':>7} {'Trend':>5} {'News':<45}".ljust(width))
        print(f"{'-' * 130:<{width}}")
        if all_losers:
            for mover in all_losers:
                news_item = mover_news.get(mover.symbol)
                trend_str = self._format_trend_streak(mover.trend_streak)
                name = mover.name[:16] + ".." if len(mover.name) > 18 else mover.name
                sector = mover.sector[:10] + ".." if len(mover.sector) > 12 else mover.sector
                mkt_cap = fmt_mkt_cap(mover.market_cap)
                
                # Build compact news string with clickable hyperlink
                news_str = ""
                if news_item:
                    headline = news_item.headline[:43] + "..." if len(news_item.headline) > 46 else news_item.headline
                    if news_item.url:
                        # OSC 8 hyperlink: \033]8;;URL\033\TEXT\033]8;;\033\
                        news_str = f"\033]8;;{news_item.url}\033\\{headline}\033]8;;\033\\"
                    else:
                        news_str = headline
                
                print(f"  {mover.symbol:<8} {name:<18} {sector:<12} {mkt_cap:>8} ${mover.price:>8,.2f} {mover.change_pct:>6.2f}% {trend_str:>5} {news_str}".ljust(width))
        else:
            print(f"  (no data available)".ljust(width))


def run_monitor(
    portfolio: Portfolio,
    alert_manager: AlertManager,
    fetcher: PriceFetcher,
    interval: int = 10,
) -> None:
    """
    Run the monitoring loop.
    
    Args:
        portfolio: Portfolio instance
        alert_manager: AlertManager instance
        fetcher: PriceFetcher instance
        interval: Refresh interval in seconds
    """
    monitor = BackgroundMonitor(portfolio, alert_manager, fetcher, interval=interval)
    
    print(f"Starting portfolio monitor (refreshing every {interval} seconds)...")
    print("Press Ctrl+C to stop\n")
    
    monitor.start()
    
    # Keep main thread alive
    try:
        while monitor.running:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n\nStopping monitor...")
        monitor.stop()
