"""Command-line interface for Portfolio Monitor."""

import argparse
import sys
from typing import Optional

from .alerts import AlertManager
from .models import AlertType
from .monitor import run_monitor
from .portfolio import Portfolio
from .price_fetcher import PriceFetcher


def format_currency(value: float) -> str:
    """Format a number as currency."""
    return f"${value:,.2f}"


def format_percent(value: float) -> str:
    """Format a number as percentage with color indicator."""
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:.2f}%"


def print_portfolio_overview(portfolio: Portfolio, fetcher: PriceFetcher) -> None:
    """Display portfolio overview with current values."""
    investments = portfolio.get_all_investments()
    
    if not investments:
        print("\nNo investments in portfolio. Use 'add' command to add some.")
        return
    
    symbols = portfolio.get_symbols()
    prices = fetcher.get_prices(symbols)
    valuations = portfolio.calculate_value(prices)
    
    print("\n" + "=" * 80)
    print("PORTFOLIO OVERVIEW")
    print("=" * 80)
    print(f"{'Symbol':<8} {'Name':<20} {'Shares':>10} {'Price':>12} {'Value':>14} {'Gain/Loss':>14}")
    print("-" * 80)
    
    for symbol in symbols:
        val = valuations.get(symbol, {})
        inv = val.get("investment")
        
        if "error" in val:
            print(f"{symbol:<8} {inv.name:<20} {inv.shares:>10.2f} {'N/A':>12} {'N/A':>14} {'N/A':>14}")
        else:
            gain_loss_str = f"{format_currency(val['gain_loss'])} ({format_percent(val['gain_loss_percent'])})"
            print(f"{symbol:<8} {inv.name[:20]:<20} {inv.shares:>10.2f} {format_currency(val['current_price']):>12} {format_currency(val['current_value']):>14} {gain_loss_str:>14}")
    
    print("-" * 80)
    totals = valuations.get("_total", {})
    print(f"{'TOTAL':<8} {'':<20} {'':<10} {'':<12} {format_currency(totals.get('total_value', 0)):>14} {format_currency(totals.get('total_gain_loss', 0))} ({format_percent(totals.get('total_gain_loss_percent', 0))})")
    print("=" * 80)


def print_alerts(alert_manager: AlertManager) -> None:
    """Display all alerts."""
    alerts = alert_manager.get_all_alerts()
    
    if not alerts:
        print("\nNo alerts configured. Use 'alert add' command to create one.")
        return
    
    print("\n" + "=" * 60)
    print("PRICE ALERTS")
    print("=" * 60)
    print(f"{'#':<4} {'Symbol':<8} {'Type':<8} {'Threshold':>12} {'Status':<12}")
    print("-" * 60)
    
    for i, alert in enumerate(alerts):
        status = "TRIGGERED" if alert.triggered else ("Active" if alert.enabled else "Disabled")
        print(f"{i:<4} {alert.symbol:<8} {alert.alert_type.value:<8} {format_currency(alert.threshold):>12} {status:<12}")
    
    print("=" * 60)


def check_alerts(alert_manager: AlertManager, fetcher: PriceFetcher, symbols: list[str]) -> None:
    """Check alerts and display any that were triggered."""
    if not symbols:
        print("No symbols to check alerts for.")
        return
    
    prices = fetcher.get_prices(symbols)
    triggered = alert_manager.check_alerts(prices)
    
    if triggered:
        print("\n" + "!" * 60)
        print("ALERT TRIGGERED!")
        print("!" * 60)
        for alert, price_data in triggered:
            direction = "above" if alert.alert_type == AlertType.ABOVE else "below"
            print(f"  {alert.symbol}: Price {format_currency(price_data.current_price)} is {direction} {format_currency(alert.threshold)}")
        print("!" * 60)
    else:
        print("\nNo alerts triggered.")


def cmd_add(args, portfolio: Portfolio) -> None:
    """Add an investment to portfolio."""
    investment = portfolio.add_investment(
        symbol=args.symbol,
        name=args.name,
        shares=args.shares,
        purchase_price=args.price,
        purchase_date=args.date,
    )
    print(f"Added {investment.shares} shares of {investment.symbol} ({investment.name})")


def cmd_remove(args, portfolio: Portfolio) -> None:
    """Remove an investment from portfolio."""
    if portfolio.remove_investment(args.symbol):
        print(f"Removed {args.symbol} from portfolio")
    else:
        print(f"Investment {args.symbol} not found in portfolio")


def cmd_list(args, portfolio: Portfolio, fetcher: PriceFetcher) -> None:
    """List portfolio with current prices."""
    print_portfolio_overview(portfolio, fetcher)


def cmd_price(args, fetcher: PriceFetcher) -> None:
    """Get current price for a symbol."""
    price_data = fetcher.get_price(args.symbol)
    if price_data:
        print(f"\n{args.symbol.upper()}")
        print(f"  Current Price: {format_currency(price_data.current_price)}")
        print(f"  Day Change: {format_currency(price_data.change)} ({format_percent(price_data.change_percent)})")
        print(f"  Day High: {format_currency(price_data.day_high)}")
        print(f"  Day Low: {format_currency(price_data.day_low)}")
        print(f"  Volume: {price_data.volume:,}")
    else:
        print(f"Could not fetch price for {args.symbol}")


def cmd_alert_add(args, alert_manager: AlertManager) -> None:
    """Add a price alert."""
    alert_type = AlertType.ABOVE if args.type == "above" else AlertType.BELOW
    alert = alert_manager.add_alert(args.symbol, alert_type, args.threshold)
    print(f"Added alert: {alert.symbol} {alert.alert_type.value} {format_currency(alert.threshold)}")


def cmd_alert_remove(args, alert_manager: AlertManager) -> None:
    """Remove a price alert."""
    if alert_manager.remove_alert(args.index):
        print(f"Removed alert #{args.index}")
    else:
        print(f"Alert #{args.index} not found")


def cmd_alert_list(args, alert_manager: AlertManager) -> None:
    """List all alerts."""
    print_alerts(alert_manager)


def cmd_alert_check(args, alert_manager: AlertManager, fetcher: PriceFetcher, portfolio: Portfolio) -> None:
    """Check alerts against current prices."""
    # Get symbols from both portfolio and alerts
    symbols = set(portfolio.get_symbols())
    for alert in alert_manager.get_all_alerts():
        symbols.add(alert.symbol)
    
    check_alerts(alert_manager, fetcher, list(symbols))


def cmd_alert_reset(args, alert_manager: AlertManager) -> None:
    """Reset a triggered alert."""
    if alert_manager.reset_alert(args.index):
        print(f"Reset alert #{args.index}")
    else:
        print(f"Alert #{args.index} not found")


def cmd_monitor(args, portfolio: Portfolio, alert_manager: AlertManager, fetcher: PriceFetcher) -> None:
    """Start continuous monitoring of portfolio and alerts."""
    run_monitor(portfolio, alert_manager, fetcher, args.interval)


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser."""
    parser = argparse.ArgumentParser(
        prog="portfolio-monitor",
        description="Track your investments and set price alerts",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Add investment
    add_parser = subparsers.add_parser("add", help="Add an investment")
    add_parser.add_argument("symbol", help="Ticker symbol (e.g., AAPL)")
    add_parser.add_argument("name", help="Company/asset name")
    add_parser.add_argument("shares", type=float, help="Number of shares")
    add_parser.add_argument("price", type=float, help="Purchase price per share")
    add_parser.add_argument("--date", help="Purchase date (YYYY-MM-DD)")
    
    # Remove investment
    remove_parser = subparsers.add_parser("remove", help="Remove an investment")
    remove_parser.add_argument("symbol", help="Ticker symbol to remove")
    
    # List portfolio
    subparsers.add_parser("list", help="List portfolio with current values")
    
    # Get price
    price_parser = subparsers.add_parser("price", help="Get current price for a symbol")
    price_parser.add_argument("symbol", help="Ticker symbol")
    
    # Alert commands
    alert_parser = subparsers.add_parser("alert", help="Manage price alerts")
    alert_subparsers = alert_parser.add_subparsers(dest="alert_command", help="Alert commands")
    
    # Alert add
    alert_add = alert_subparsers.add_parser("add", help="Add a price alert")
    alert_add.add_argument("symbol", help="Ticker symbol")
    alert_add.add_argument("type", choices=["above", "below"], help="Alert when price goes above/below threshold")
    alert_add.add_argument("threshold", type=float, help="Price threshold")
    
    # Alert remove
    alert_remove = alert_subparsers.add_parser("remove", help="Remove an alert")
    alert_remove.add_argument("index", type=int, help="Alert index (from 'alert list')")
    
    # Alert list
    alert_subparsers.add_parser("list", help="List all alerts")
    
    # Alert check
    alert_subparsers.add_parser("check", help="Check alerts against current prices")
    
    # Alert reset
    alert_reset = alert_subparsers.add_parser("reset", help="Reset a triggered alert")
    alert_reset.add_argument("index", type=int, help="Alert index")
    
    # Monitor command
    monitor_parser = subparsers.add_parser("monitor", help="Continuously monitor portfolio and alerts")
    monitor_parser.add_argument(
        "--interval",
        type=int,
        default=10,
        help="Refresh interval in seconds (default: 10)"
    )
    
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args(argv)
    
    if not args.command:
        parser.print_help()
        return 0
    
    # Initialize components
    portfolio = Portfolio()
    alert_manager = AlertManager()
    fetcher = PriceFetcher()
    
    # Route to command handler
    if args.command == "add":
        cmd_add(args, portfolio)
    elif args.command == "remove":
        cmd_remove(args, portfolio)
    elif args.command == "list":
        cmd_list(args, portfolio, fetcher)
    elif args.command == "price":
        cmd_price(args, fetcher)
    elif args.command == "alert":
        if not args.alert_command:
            print("Use 'alert add', 'alert remove', 'alert list', 'alert check', or 'alert reset'")
            return 1
        if args.alert_command == "add":
            cmd_alert_add(args, alert_manager)
        elif args.alert_command == "remove":
            cmd_alert_remove(args, alert_manager)
        elif args.alert_command == "list":
            cmd_alert_list(args, alert_manager)
        elif args.alert_command == "check":
            cmd_alert_check(args, alert_manager, fetcher, portfolio)
        elif args.alert_command == "reset":
            cmd_alert_reset(args, alert_manager)
    elif args.command == "monitor":
        cmd_monitor(args, portfolio, alert_manager, fetcher)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
