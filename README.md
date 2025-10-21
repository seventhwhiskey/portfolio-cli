# Portfolio CLI Tracker

## Backstory

AWS shit the bed yesterday (20251020), and price data across web trading platforms was broken all day. Cloud software "engineers" think you can just throw everything on AWS with no backup provider and it's cool. Public.com price data in was frozen at pre-market. This CLI script is to augment Public.com portfolio dashboard with price data using avg of bid/ask from the quotes API, which was unaffected during the outage. It also uses Yahoo Finance as a backup price data provider (free, but slow and rate limited so expect delays of ~250ms per position). I haven't tested this for extended hours pricing. Could be modified easily to work with other platforms (provided API access). I'm using this as a CLI test for playing with the APIs, so maybe will add a few if I get bored.

Created haphazardly with Windsurf and Claude Sonnet 4.5, but reviewed for security and general AI slop.

![Portfolio CLI Tracker Screenshot](pct_sample.jpg)

## Features

- **Real-time portfolio tracking** in your terminal with live updates
- **Dual price sources**: Public.com API (fast, <1s) and Yahoo Finance (free, rate-limited)
- **Price comparison mode** - Show both Public and Yahoo prices side-by-side with diff column
- **Smart rate limit handling** - Auto-pauses Yahoo fetches for 60s when rate limited
- **Interactive controls** for sorting, toggling display options, switching data sources
- Supports stocks and options
- Secure API key handling with cleanup on exit

## Installation

### Linux/Mac

```bash
# Clone repo
git clone https://github.com/seventhwhiskey/portfolio-cli-tracker.git
cd portfolio-cli-tracker

# Setup Python venv
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run
python cli_tracker.py
```

### Windows

**Use WSL (Windows Subsystem for Linux)** - This is a terminal app and works best in a Unix environment.

1. Install WSL: https://learn.microsoft.com/en-us/windows/wsl/install
2. Open WSL terminal
3. Follow the Linux/Mac instructions above

Native Windows Terminal has display issues with Rich's Live display. WSL provides the best experience.

### API Key Setup

On every run, you'll be prompted for your Public.com API key. Get it from [public.com/settings/v2/security/api](https://public.com/settings/v2/security/api).

**The key is NOT stored** - you'll need to enter it each time you run the script. It's kept in memory only and cleared on exit.

## Usage

### Controls

- `0-9` - Sort by column
- `C` - Toggle cents display
- `D` - Toggle Yahoo/Public price diff column
- `Z` - Switch between Public.com and Yahoo Finance
- `R` - Force refresh
- `Q` - Quit

### Columns

**Standard View:**
1. Symbol - Ticker
2. Quantity - Shares/contracts
3. Avg Cost - Your average buy price
4. Price - Current market price
5. Value - Current total value
6. %Chg - Percent change from cost
7. 1D$ - One-day dollar return
8. 1D% - One-day percent return
9. G/L$ - Total gain/loss dollars
10. G/L% - Total gain/loss percent
11. Updated - Last price update timestamp

**Diff View (Press D):**
- Adds **Y Price** column showing Yahoo Finance price
- Adds **Y-P Diff** column showing difference between Yahoo and Public prices
- Splits **Updated** into **P Updated** and **Y Updated** columns for independent tracking

### Price Sources

**Public.com** (default)
- Fast (<1s updates)
- Requires API key
- Uses average of bid/ask from quotes API

**Yahoo Finance**
- Free, no API key needed
- Slower (~250ms per batch of 3 symbols)
- Rate limited (auto-pauses 60s when hit)
- Updates incrementally as batches arrive

**Comparison Mode** (Press `D`)
- Shows both prices side-by-side
- Public updates every second
- Yahoo fetches in background with incremental updates
- Independent timestamps for each source

Press `Z` to switch primary data source between Public and Yahoo.

## Network Connections

This script connects to the following domains:

- `api.public.com` - Public.com API for authentication, portfolio data, and quotes
- `query1.finance.yahoo.com` - Yahoo Finance API for price data (via yfinance library)
- `query2.finance.yahoo.com` - Yahoo Finance API fallback endpoint

All connections use HTTPS with SSL verification enabled.

## Dependencies

- `requests>=2.31.0` - HTTP client
- `rich>=13.7.0` - Terminal UI
- `yfinance>=0.2.36` - Yahoo Finance API wrapper
- `pynput>=1.7.6` - Keyboard input
- `pytz>=2024.1` - Timezone handling

## Security

- API key input is hidden during entry (shows as asterisks)
- Key is NOT stored - only kept in memory during runtime
- Sensitive data cleared from memory on exit with garbage collection
- SSL verification always enabled
- No hardcoded credentials

## Troubleshooting

**"Authentication failed"** - Check your API key, regenerate if needed at [public.com/settings/v2/security/api](https://public.com/settings/v2/security/api)

**"Rate limit exceeded"** - Yahoo Finance has rate limits. The app auto-pauses for 60s when hit. Switch to Public.com (press `Z`) for faster updates.

**Yahoo prices show N/A in diff mode** - Yahoo fetches take a few seconds. Prices populate incrementally as batches arrive (3 at a time). Check the Y Updated timestamp to see progress.

**Prices not updating** - Press `R` to force refresh, or press `Z` to switch data sources

**App won't quit** - Press `Q` - it now cancels ongoing Yahoo fetches immediately

## License

MIT - See LICENSE file

## Contributing

See CONTRIBUTING.md.
