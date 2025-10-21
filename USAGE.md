# Portfolio Tracker CLI

A real-time command-line interface for tracking your Public.com portfolio.

## Features

- ✅ Real-time portfolio tracking (updates every 3 seconds)
- ✅ Live price feeds from Public.com or Yahoo Finance
- ✅ Color-coded gains/losses
- ✅ Keyboard-driven interface
- ✅ No database required (runs in-memory)
- ✅ Options contract support (with 100x multiplier)
- ✅ Bid/ask spread display
- ✅ 1-day return tracking

## Installation

1. **Install Python dependencies:**
   ```bash
   pip install -r requirements_cli.txt
   ```

2. **Make the script executable (optional):**
   ```bash
   chmod +x cli_tracker.py
   ```

## Usage

Run the tracker:
```bash
python cli_tracker.py
```

Or if made executable:
```bash
./cli_tracker.py
```

### First Launch

1. Read and accept the disclaimer
2. Enter your Public.com API Secret Key
3. Portfolio will sync automatically and begin live updates

### Keyboard Controls

| Key | Action |
|-----|--------|
| `1-9, 0` | Sort by column (1=Symbol, 2=Qty, 3=Avg Cost, etc.) |
| `R` | Manual refresh |
| `Y` | Switch to Yahoo Finance prices |
| `P` | Switch to Public.com prices (default) |
| `Q` | Quit |

### Column Layout

1. **Symbol** - Asset ticker symbol
2. **Qty** - Quantity owned
3. **Avg Cost** - Average purchase price
4. **Price** - Current price (mid-point of bid/ask for Public, last for Yahoo)
5. **Bid/Ask** - Current bid and ask prices
6. **Value** - Current market value
7. **Unreal%** - Unrealized gain/loss percentage
8. **1D%** - 1-day return percentage
9. **1D$** - 1-day return dollar value
10. **Total G/L** - Total gain/loss in dollars
11. **%Chg** - Total gain/loss percentage

## Price Sources

### Public.com (Default)
- Uses bid/ask midpoint like Public's dashboard
- Provides live quotes for stocks, ETFs, and options
- Includes daily gain/loss from portfolio data

### Yahoo Finance (Override)
- Fetches from Yahoo Finance API
- Useful when Public.com data is stale or frozen
- Press `Y` to activate

## Options Trading

Options contracts are automatically multiplied by 100 (standard contract size):
- 1 contract at $2.50 = $250 value
- Gain/loss and returns reflect this multiplier

## Troubleshooting

**Authentication failed:**
- Verify your Public.com API Secret Key is correct
- Check that your API access is enabled in Public.com settings

**No data showing:**
- Ensure you have positions in your Public.com account
- Try manual refresh with `R`

**Prices not updating:**
- Check your internet connection
- Try switching between Public (`P`) and Yahoo (`Y`) data sources

## Disclaimer

This software is provided "AS IS" without warranty. The developers assume no liability for financial losses, data accuracy, or trading decisions. Use at your own risk.

## Requirements

- Python 3.7+
- Active Public.com account with API access
- Internet connection

## License

Use at your own risk. No warranties provided.
