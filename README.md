# Portfolio Monitor

A Python CLI tool to track your investment portfolio and set price alerts.

## Features

- **Portfolio tracking**: Add and manage your investments
- **Real-time prices**: Fetch current prices from Yahoo Finance
- **Price alerts**: Set alerts when prices go above or below thresholds
- **Portfolio valuation**: See current value, gain/loss for each investment

## Installation

```bash
# Install dependencies
pip install -r requirements.txt
```

## Usage

### Portfolio Management

```bash
# Add an investment
python main.py add AAPL "Apple Inc" 10 150.00 --date 2024-01-15

# List portfolio with current values
python main.py list

# Remove an investment
python main.py remove AAPL

# Check current price for any symbol
python main.py price MSFT
```

### Price Alerts

```bash
# Add alert when price goes above threshold
python main.py alert add AAPL above 200.00

# Add alert when price goes below threshold
python main.py alert add TSLA below 150.00

# List all alerts
python main.py alert list

# Check alerts against current prices
python main.py alert check

# Reset a triggered alert
python main.py alert reset 0

# Remove an alert
python main.py alert remove 0
```

## Data Storage

Portfolio and alert data are stored in JSON files in the `data/` directory:
- `data/portfolio.json` - Your investments
- `data/alerts.json` - Your price alerts

## Future Enhancements

- [ ] Continuous monitoring mode
- [ ] Email/SMS notifications
- [ ] Historical price charts
- [ ] Web/mobile frontend
