#!/usr/bin/env python3
"""
Portfolio Tracker CLI
A real-time portfolio tracking tool for Public.com accounts
"""

import asyncio
import gc
import getpass
import platform
import select
import sys
import time
import tty
import termios
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import requests
import yfinance as yf
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console()

# Security and API constants
API_TIMEOUT = 30  # seconds
API_VERIFY_SSL = True  # Always verify SSL certificates
TOKEN_EXPIRY_BUFFER = 3300  # seconds (55 minutes)
YAHOO_BATCH_SIZE = 3  # symbols per batch
YAHOO_BATCH_DELAY = 0.5  # seconds between batches
OPTION_MULTIPLIER = 100  # options contract multiplier
DISPLAY_FPS = 20  # frames per second for UI updates

class PortfolioTracker:
    def __init__(self):
        self.api_secret: Optional[str] = None
        self.access_token: Optional[str] = None
        self.account_id: Optional[str] = None
        self.assets: List[Dict] = []
        self.sort_column = 'symbol'
        self.sort_direction = 'asc'
        self.use_yahoo = False
        self.running = True
        self.base_url = "https://api.public.com"
        self.token_expiry = 0
        self.last_update_time = None
        self.sort_needs_update = False
        self.is_updating = False
        self.cancel_update = False  # Flag to cancel ongoing updates
        self.hide_cents = False
        self.show_diff = False  # Toggle for Y-P diff column
        self.last_error = None  # Track last API error
        self.yahoo_prices_cache = {}  # Cache Yahoo prices for comparison
        self.public_prices_cache = {}  # Cache Public prices for comparison
        self.yahoo_rate_limited_until = None  # Track when Yahoo rate limit expires
        
        # Get local timezone
        try:
            self.local_tz = datetime.now().astimezone().tzinfo
        except:
            self.local_tz = None
    
    # ========== Helper Methods ==========
    
    def _clean_symbol(self, symbol: str) -> str:
        """Remove -OPTION suffix from symbol"""
        return symbol.replace("-OPTION", "")
    
    def _get_current_time(self) -> datetime:
        """Get current time with timezone handling"""
        return datetime.now().astimezone() if self.local_tz else datetime.now()
    
    def _format_percentage(self, value: float) -> str:
        """Format percentage with sign"""
        return f"{'+' if value >= 0 else ''}{value:.2f}%"
    
    def _format_signed_value(self, value: float, formatted: str) -> str:
        """Add +/- sign to formatted value"""
        return f"{'+' if value >= 0 else ''}{formatted}"
    
    def _extract_yahoo_price(self, ticker_info: dict) -> Optional[dict]:
        """Extract price data from Yahoo ticker info"""
        if not ticker_info:
            return None
        
        current = ticker_info.get("currentPrice") or ticker_info.get("regularMarketPrice")
        prev_close = ticker_info.get("previousClose")
        
        if current and prev_close:
            change_pct = ((current - prev_close) / prev_close) * 100
            return {
                "price": current,
                "changePercent": change_pct
            }
        return None
    
    def _apply_prices_from_cache(self, price_cache: Dict, use_daily_gain: bool = False, preserve_existing: bool = False):
        """Apply prices from cache to assets with optional fallback to avg price
        
        Args:
            price_cache: Dict of symbol -> price data
            use_daily_gain: If True, use dailyGainPercent from asset (Public.com mode)
            preserve_existing: If True, keep existing price if symbol not in cache (for incremental updates)
        """
        current_time = self._get_current_time()
        for asset in self.assets:
            clean_symbol = self._clean_symbol(asset["symbol"])
            if clean_symbol in price_cache:
                if use_daily_gain:
                    # Public.com - price is direct value
                    asset["currentPrice"] = price_cache[clean_symbol]
                    asset["oneDayReturnPct"] = asset.get("dailyGainPercent", 0)
                    # Update Public timestamp
                    asset["lastUpdated"] = current_time
                    asset["publicUpdated"] = current_time
                else:
                    # Yahoo - price is in dict
                    new_price = price_cache[clean_symbol]["price"]
                    asset["currentPrice"] = new_price
                    asset["oneDayReturnPct"] = price_cache[clean_symbol].get("changePercent", 0)
                    # Update Yahoo timestamp
                    asset["lastUpdated"] = current_time
                    asset["yahooUpdated"] = current_time
            elif not preserve_existing:
                # Fallback to average price (only if not preserving existing)
                asset["currentPrice"] = asset["avgBuyPrice"]
                asset["oneDayReturnPct"] = 0
                asset["lastUpdated"] = current_time
    
    def _calculate_asset_values(self):
        """Calculate derived values for all assets (value, G/L, etc.)"""
        for asset in self.assets:
            multiplier = OPTION_MULTIPLIER if asset["type"] == "OPTION" else 1
            asset["currentValue"] = asset["currentPrice"] * asset["quantity"] * multiplier
            asset["cost"] = asset["avgBuyPrice"] * asset["quantity"] * multiplier
            asset["gainLoss"] = asset["currentValue"] - asset["cost"]
            asset["gainLossPct"] = (asset["gainLoss"] / asset["cost"] * 100) if asset["cost"] > 0 else 0
            asset["oneDayReturnValue"] = (asset["oneDayReturnPct"] / 100) * asset["currentValue"]
    
    # ========== End Helper Methods ==========
    
    def cleanup_secrets(self):
        """Clear sensitive data from memory
        
        Note: Python strings are immutable, so true memory overwriting isn't possible.
        This method clears references and triggers garbage collection as a best effort.
        For production use, consider using ctypes.memmove or similar for true memory wiping.
        """
        # Clear references to sensitive data
        if self.api_secret:
            # Overwrite reference (note: original string still in memory until GC)
            self.api_secret = '0' * len(self.api_secret)
            del self.api_secret
            self.api_secret = None
        
        if self.access_token:
            self.access_token = '0' * len(self.access_token)
            del self.access_token
            self.access_token = None
        
        # Force garbage collection to clean up unreferenced objects
        gc.collect()
        
    def show_disclaimer(self) -> bool:
        """Show disclaimer and get user acceptance"""
        disclaimer = """
[bold]BAWSSPPPT - Because AWS Sucks Public.com Portfolio Price Tracker[/bold]

[bold red]DISCLAIMER - READ CAREFULLY[/bold red]

This software is provided "AS IS" without warranty of any kind.
The developers assume NO LIABILITY for:
- Financial losses or damages
- Data accuracy or completeness
- Trading decisions made using this tool
- API connectivity or reliability issues

By using this software, you acknowledge that:
- You are solely responsible for your investment decisions
- This tool is for informational purposes only
- You should verify all data independently
- Past performance does not guarantee future results
- Public.com API secrets do not have configurable permissions
- Public.com API secrets allow full access to trading on your account
- You probably shouldn't use Public's API at all.
- NEVER share your API key with ANYONE!

[bold yellow]Do you accept these terms?[/bold yellow] (yes/no): """
        
        console.print(Panel(disclaimer, title="⚠️  IMPORTANT NOTICE", border_style="red"))
        response = input().strip().lower()
        return response in ['yes', 'y']
    
    def get_api_secret(self) -> str:
        """Prompt user for API secret"""
        console.print("\n[cyan]Enter your Public.com API Secret Key:[/cyan]")
        console.print("[dim](This will not be stored permanently - shows as asterisks)[/dim]")
        console.print("Secret: ", end='', style="")
        
        # Try to use custom input with asterisks
        try:
            fd = sys.stdin.fileno()
            old_settings = termios.tcgetattr(fd)
            
            secret = []
            try:
                tty.setraw(sys.stdin.fileno())
                while True:
                    char = sys.stdin.read(1)
                    
                    # Enter key
                    if char in ('\n', '\r'):
                        print('')  # New line
                        break
                    # Backspace
                    elif char in ('\x7f', '\x08'):
                        if secret:
                            secret.pop()
                            # Move cursor back, print space, move back again
                            sys.stdout.write('\b \b')
                            sys.stdout.flush()
                    # Ctrl+C
                    elif char == '\x03':
                        print('')
                        raise KeyboardInterrupt
                    # Regular character
                    elif char >= ' ':
                        secret.append(char)
                        sys.stdout.write('*')
                        sys.stdout.flush()
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
            
            return ''.join(secret).strip()
        except:
            # Fallback to getpass if custom input fails
            return getpass.getpass().strip()
    
    async def get_access_token(self) -> bool:
        """Get access token from Public API"""
        if self.access_token and time.time() < self.token_expiry:
            return True
            
        try:
            response = requests.post(
                f"{self.base_url}/userapiauthservice/personal/access-tokens",
                json={
                    "validityInMinutes": 60,
                    "secret": self.api_secret
                },
                headers={"Content-Type": "application/json"},
                timeout=API_TIMEOUT,
                verify=API_VERIFY_SSL
            )
            
            if response.status_code == 200:
                data = response.json()
                self.access_token = data.get("accessToken")
                # Tokens typically expire in 1 hour
                self.token_expiry = time.time() + TOKEN_EXPIRY_BUFFER
                return True
            else:
                console.print(f"[red]Failed to authenticate: {response.status_code}[/red]")
                console.print(f"[red]Response: {response.text}[/red]")
                return False
        except Exception as e:
            console.print(f"[red]Authentication error: {e}[/red]")
            return False
    
    async def get_account_id(self) -> bool:
        """Get account ID"""
        if self.account_id:
            return True
            
        try:
            response = requests.get(
                f"{self.base_url}/userapigateway/trading/account",
                headers={
                    "Authorization": f"Bearer {self.access_token}",
                    "Content-Type": "application/json"
                },
                timeout=API_TIMEOUT,
                verify=API_VERIFY_SSL
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("accounts"):
                    self.account_id = data["accounts"][0]["accountId"]
                    console.print(f"[green]✓ Connected to account: {self.account_id}[/green]")
                    return True
            
            console.print(f"[red]Failed to get account: {response.status_code}[/red]")
            console.print(f"[red]Response: {response.text}[/red]")
            return False
        except Exception as e:
            console.print(f"[red]Error getting account: {e}[/red]")
            return False
    
    async def fetch_portfolio(self) -> bool:
        """Fetch portfolio from Public.com"""
        try:
            if not await self.get_access_token():
                return False
            if not await self.get_account_id():
                return False
            
            response = requests.get(
                f"{self.base_url}/userapigateway/trading/{self.account_id}/portfolio/v2",
                headers={
                    "Authorization": f"Bearer {self.access_token}",
                    "Content-Type": "application/json"
                },
                timeout=API_TIMEOUT,
                verify=API_VERIFY_SSL
            )
            
            if response.status_code == 200:
                data = response.json()
                positions = data.get("positions", [])
                
                self.assets = []
                for pos in positions:
                    qty = float(pos.get("quantity", 0))
                    if qty > 0:
                        symbol = pos["instrument"]["symbol"]
                        asset_type = pos["instrument"]["type"]
                        
                        asset = {
                            "symbol": symbol,
                            "name": pos["instrument"].get("name", symbol),
                            "type": asset_type,
                            "quantity": qty,
                            "avgBuyPrice": float(pos.get("costBasis", {}).get("unitCost", 0)),
                            "dailyGainPercent": float(pos.get("positionDailyGain", {}).get("gainPercentage", 0)) if pos.get("positionDailyGain") else 0,
                            "dailyGainValue": float(pos.get("positionDailyGain", {}).get("gainValue", 0)) if pos.get("positionDailyGain") else 0,
                        }
                        self.assets.append(asset)
                
                return True
            return False
        except Exception as e:
            console.print(f"[red]Error fetching portfolio: {e}[/red]")
            return False
    
    async def get_quotes(self) -> Dict:
        """Get live quotes from Public.com"""
        if not self.assets:
            return {}
        
        try:
            instruments = []
            for asset in self.assets:
                symbol = self._clean_symbol(asset["symbol"])
                asset_type = "OPTION" if asset["type"] == "OPTION" else "EQUITY"
                instruments.append({"symbol": symbol, "type": asset_type})
            
            response = requests.post(
                f"{self.base_url}/userapigateway/marketdata/{self.account_id}/quotes",
                json={"instruments": instruments},
                headers={
                    "Authorization": f"Bearer {self.access_token}",
                    "Content-Type": "application/json"
                },
                timeout=API_TIMEOUT,
                verify=API_VERIFY_SSL
            )
            
            if response.status_code == 200:
                data = response.json()
                quotes = {}
                for quote in data.get("quotes", []):
                    if quote.get("outcome") == "SUCCESS" and quote.get("last"):
                        symbol = quote["instrument"]["symbol"]
                        bid = float(quote["bid"]) if quote.get("bid") else None
                        ask = float(quote["ask"]) if quote.get("ask") else None
                        last = float(quote["last"])
                        
                        # Use mid price like Public dashboard
                        if bid and ask:
                            price = (bid + ask) / 2
                        else:
                            price = last
                        
                        quotes[symbol] = {
                            "price": price,
                            "bid": bid,
                            "ask": ask
                        }
                return quotes
            else:
                raise Exception(f"HTTP {response.status_code}: {response.text[:100]}")
        except Exception as e:
            raise Exception(f"Failed to get quotes: {str(e)}")
        return {}
    
    def _fetch_yahoo_batch_sync(self, symbols: List[str]) -> Dict:
        """Synchronous Yahoo Finance batch fetch - runs in thread pool"""
        prices = {}
        
        # Use yfinance download which is more reliable
        try:
            import pandas as pd
            # Download current data for all symbols at once
            data = yf.download(symbols, period='1d', interval='1d', progress=False, show_errors=False)
            
            if data.empty:
                return prices
            
            # Handle single vs multiple symbols
            if len(symbols) == 1:
                symbol = symbols[0]
                if not data.empty and 'Close' in data.columns:
                    current_price = data['Close'].iloc[-1]
                    prev_close = data['Open'].iloc[-1] if 'Open' in data.columns else current_price
                    if pd.notna(current_price) and pd.notna(prev_close) and prev_close > 0:
                        change_pct = ((current_price - prev_close) / prev_close) * 100
                        prices[symbol] = {"price": float(current_price), "changePercent": float(change_pct)}
            else:
                # Multiple symbols
                for symbol in symbols:
                    try:
                        if 'Close' in data.columns and symbol in data['Close'].columns:
                            current_price = data['Close'][symbol].iloc[-1]
                            prev_close = data['Open'][symbol].iloc[-1] if 'Open' in data.columns else current_price
                            if pd.notna(current_price) and pd.notna(prev_close) and prev_close > 0:
                                change_pct = ((current_price - prev_close) / prev_close) * 100
                                prices[symbol] = {"price": float(current_price), "changePercent": float(change_pct)}
                    except Exception:
                        continue
        except Exception as e:
            # Check for rate limiting
            if "429" in str(e) or "rate limit" in str(e).lower():
                raise Exception("Yahoo Finance rate limit exceeded")
        
        return prices
    
    async def get_yahoo_prices(self, symbols: List[str], incremental_callback=None) -> Dict:
        """Get prices from Yahoo Finance - with rate limiting to avoid 429 errors
        
        Args:
            symbols: List of symbols to fetch
            incremental_callback: Optional callback to call after each batch with partial results
        """
        if not symbols:
            return {}
        
        # Smaller batches and sequential processing to avoid rate limits
        batches = [symbols[i:i + YAHOO_BATCH_SIZE] for i in range(0, len(symbols), YAHOO_BATCH_SIZE)]
        
        loop = asyncio.get_event_loop()
        
        # Process batches sequentially with delays to avoid rate limiting
        prices = {}
        for i, batch in enumerate(batches):
            # Check if update was cancelled
            if self.cancel_update:
                break
            
            # Add delay between batches (except first one)
            if i > 0:
                await asyncio.sleep(YAHOO_BATCH_DELAY)
            
            # Fetch this batch
            batch_prices = await loop.run_in_executor(None, self._fetch_yahoo_batch_sync, batch)
            prices.update(batch_prices)
            
            # Call incremental callback if provided (for live updates)
            if incremental_callback and batch_prices:
                # Pass both full cache and just the new batch symbols
                incremental_callback(prices, list(batch_prices.keys()))
        
        return prices
    
    async def update_prices(self):
        """Update prices for all assets"""
        self.is_updating = True
        self.cancel_update = False  # Clear cancel flag at start
        try:
            self.last_update_time = self._get_current_time()
            self.last_error = None  # Clear previous errors
            
            # Fetch prices based on active source
            symbols = [self._clean_symbol(a["symbol"]) for a in self.assets]
            
            if self.use_yahoo:
                # Check if we're still rate limited
                if self.yahoo_rate_limited_until:
                    if self._get_current_time() < self.yahoo_rate_limited_until:
                        # Still rate limited, skip this update
                        self.last_error = f"Yahoo: Rate limited until {self.yahoo_rate_limited_until.strftime('%H:%M:%S')}"
                        return
                    else:
                        # Rate limit expired
                        self.yahoo_rate_limited_until = None
                
                # Yahoo Finance - fetch with incremental updates
                is_first_yahoo_fetch = not self.yahoo_prices_cache
                
                def update_yahoo_cache(partial_prices, batch_symbols):
                    """Callback to update cache and apply prices as batches arrive
                    
                    Args:
                        partial_prices: Full accumulated price cache
                        batch_symbols: List of symbols just fetched in this batch
                    """
                    self.yahoo_prices_cache = partial_prices
                    # Only apply prices for the symbols in this batch
                    batch_cache = {sym: partial_prices[sym] for sym in batch_symbols if sym in partial_prices}
                    # Always preserve existing prices during incremental updates
                    self._apply_prices_from_cache(batch_cache, use_daily_gain=False, preserve_existing=True)
                    # Recalculate values after prices update
                    self._calculate_asset_values()
                
                try:
                    yahoo_prices = await self.get_yahoo_prices(symbols, incremental_callback=update_yahoo_cache)
                    # Update cache with final complete results (in case callback missed anything)
                    if yahoo_prices:
                        self.yahoo_prices_cache.update(yahoo_prices)
                except Exception as e:
                    error_str = str(e)
                    self.last_error = f"Yahoo: {error_str}"
                    
                    # If rate limited, set timeout for 60 seconds
                    if "429" in error_str or "rate limit" in error_str.lower():
                        from datetime import timedelta
                        self.yahoo_rate_limited_until = self._get_current_time() + timedelta(seconds=60)
                        self.last_error = f"Yahoo: Rate limited. Pausing for 60s until {self.yahoo_rate_limited_until.strftime('%H:%M:%S')}"
                    
                    # Keep existing cache on error - don't clear it
                
                # Also fetch Public prices in background for comparison (if diff column enabled)
                if self.show_diff:
                    try:
                        public_quotes = await self.get_quotes()
                        self.public_prices_cache = {k: v["price"] for k, v in public_quotes.items()}
                    except Exception:
                        pass  # Keep existing cache on error
            else:
                # Public.com - single fast API call
                try:
                    public_quotes = await self.get_quotes()
                    self.public_prices_cache = {k: v["price"] for k, v in public_quotes.items()}
                    
                    if not self.public_prices_cache:
                        self.last_error = "Public.com: No quotes returned"
                    
                    self._apply_prices_from_cache(self.public_prices_cache, use_daily_gain=True)
                    self._calculate_asset_values()
                except Exception as e:
                    self.last_error = f"Public.com: {str(e)}"
                
                # Also fetch Yahoo prices in background for comparison (if diff column enabled)
                if self.show_diff:
                    def update_yahoo_timestamps(partial_prices, batch_symbols):
                        """Update Yahoo timestamps for background fetch"""
                        self.yahoo_prices_cache.update(partial_prices)
                        # Update Yahoo timestamps for fetched symbols
                        current_time = self._get_current_time()
                        for asset in self.assets:
                            clean_symbol = self._clean_symbol(asset["symbol"])
                            if clean_symbol in batch_symbols and clean_symbol in partial_prices:
                                asset["yahooUpdated"] = current_time
                    
                # Start a single background Yahoo fetch task if none is running
                if not getattr(self, "yahoo_bg_task", None) or self.yahoo_bg_task.done():
                    async def fetch_yahoo_background():
                        try:
                            yahoo_prices = await self.get_yahoo_prices(symbols, incremental_callback=update_yahoo_timestamps)
                            if yahoo_prices:
                                self.yahoo_prices_cache.update(yahoo_prices)
                        except Exception:
                            pass  # Silently fail background fetch
                    self.yahoo_bg_task = asyncio.create_task(fetch_yahoo_background())
        finally:
            self.is_updating = False
    
    def sort_assets(self):
        """Sort assets by current column"""
        column_map = {
            'symbol': 'symbol',
            'quantity': 'quantity',
            'avgCost': 'avgBuyPrice',
            'price': 'currentPrice',
            'value': 'currentValue',
            'pctChange': 'gainLossPct',
            '1dValue': 'oneDayReturnValue',
            '1dPct': 'oneDayReturnPct',
            'totalGL': 'gainLoss',
            'glPct': 'gainLossPct'
        }
        
        key = column_map.get(self.sort_column, 'symbol')
        reverse = self.sort_direction == 'desc'
        
        try:
            self.assets.sort(key=lambda x: x.get(key, 0), reverse=reverse)
        except:
            pass
    
    def format_color(self, value: float, text: str) -> Text:
        """Format text with color based on positive/negative value"""
        if value > 0:
            return Text(text, style="green")
        elif value < 0:
            return Text(text, style="red")
        else:
            return Text(text, style="white")
    
    def format_quantity(self, qty: float) -> str:
        """Format quantity - hide decimals if .00"""
        if qty == int(qty):
            return f"{int(qty)}"
        else:
            return f"{qty:.2f}"
    
    def format_currency(self, value: float) -> str:
        """Format currency - conditionally hide cents based on hide_cents flag"""
        if self.hide_cents:
            formatted = f"{value:,.0f}"
        else:
            formatted = f"{value:,.2f}"
        return formatted
    
    def create_table(self) -> Table:
        """Create the portfolio table"""
        table = Table(title=f"Portfolio Tracker - {datetime.now().strftime('%H:%M:%S')}", 
                     title_style="bold cyan",
                     show_header=True,
                     header_style="bold white on blue")
        
        # Add columns - conditionally include Y price and Y-P diff columns
        columns = [
            ("1 Symbol", "symbol", 20),
            ("2 Qty", "quantity", 10),
            ("3 AvgCost", "avgCost", 10),
            ("4 Price", "price", 10),
        ]
        
        # Add Y Price and Y-P Diff columns if enabled
        if self.show_diff:
            columns.append(("Y Price", "yPrice", 10))
            columns.append(("Y-P Diff", "ypDiff", 14))
        
        columns.extend([
            ("5 Value", "value", 12),
            ("6 %Chg", "pctChange", 10),
            ("7 1D$", "1dValue", 10),
            ("8 1D%", "1dPct", 10),
            ("9 G/L$", "totalGL", 12),
            ("0 G/L%", "glPct", 10),
        ])
        
        # Add updated columns - split into P/Y when diff is shown
        if self.show_diff:
            columns.append(("P Updated", "pUpdated", 10))
            columns.append(("Y Updated", "yUpdated", 10))
        else:
            columns.append(("Updated", "updated", 10))
        
        for col_name, col_key, width in columns:
            sort_ind = ""
            if self.sort_column == col_key:
                sort_ind = " ↑" if self.sort_direction == "asc" else " ↓"
            table.add_column(f"{col_name}{sort_ind}", justify="right" if col_key != "symbol" else "left", width=width)
        
        # Add rows
        for asset in self.assets:
            symbol = self._clean_symbol(asset["symbol"])
            
            # Build row
            row = [
                symbol,
                self.format_quantity(asset['quantity']),
                f"{asset['avgBuyPrice']:.2f}",
                f"{asset['currentPrice']:.2f}",
            ]
            
            # Add Y Price and Y-P diff columns if enabled
            if self.show_diff:
                yahoo_price = self.yahoo_prices_cache.get(symbol, {}).get("price", None)
                public_price = self.public_prices_cache.get(symbol, None)
                
                # Y Price column
                if yahoo_price is not None:
                    row.append(f"{yahoo_price:.2f}")
                else:
                    row.append("N/A")
                
                # Y-P Diff column
                if yahoo_price is not None and public_price is not None:
                    diff = yahoo_price - public_price
                    diff_pct = (diff / public_price * 100) if public_price > 0 else 0
                    diff_text = f"{diff:+.2f} ({diff_pct:+.1f}%)"
                    row.append(self.format_color(diff, diff_text))
                else:
                    row.append("N/A")
            
            # Value
            row.append(self.format_currency(asset['currentValue']))
            
            # %Chg
            pct_text = self.format_color(asset['gainLossPct'],
                self._format_percentage(asset['gainLossPct']))
            row.append(pct_text)
            
            # 1D Return $
            day_val = self.format_color(asset['oneDayReturnValue'],
                self.format_currency(asset['oneDayReturnValue']))
            row.append(day_val)
            
            # 1D Return %
            day_pct = self.format_color(asset['oneDayReturnPct'],
                self._format_percentage(asset['oneDayReturnPct']))
            row.append(day_pct)
            
            # Total G/L $
            gl_formatted = self.format_currency(asset['gainLoss'])
            gl_text = self.format_color(asset['gainLoss'],
                self._format_signed_value(asset['gainLoss'], gl_formatted))
            row.append(gl_text)
            
            # G/L %
            gl_pct_text = self.format_color(asset['gainLossPct'],
                self._format_percentage(asset['gainLossPct']))
            row.append(gl_pct_text)
            
            # Last Updated timestamp(s)
            if self.show_diff:
                # Show separate P and Y updated times
                if asset.get("publicUpdated"):
                    p_time = asset["publicUpdated"].strftime("%H:%M:%S")
                    row.append(Text(p_time, style="dim"))
                else:
                    row.append(Text("--:--:--", style="dim"))
                
                if asset.get("yahooUpdated"):
                    y_time = asset["yahooUpdated"].strftime("%H:%M:%S")
                    row.append(Text(y_time, style="dim"))
                else:
                    row.append(Text("--:--:--", style="dim"))
            else:
                # Show single updated time
                if asset.get("lastUpdated"):
                    updated_time = asset["lastUpdated"].strftime("%H:%M:%S")
                    row.append(Text(updated_time, style="dim"))
                else:
                    row.append(Text("--:--:--", style="dim"))
            
            table.add_row(*row)
        
        # Add totals
        if self.assets:
            total_value = sum(a['currentValue'] for a in self.assets)
            total_cost = sum(a['cost'] for a in self.assets)
            total_gl = total_value - total_cost
            total_gl_pct = (total_gl / total_cost * 100) if total_cost > 0 else 0
            total_day_val = sum(a['oneDayReturnValue'] for a in self.assets)
            # Calculate 1D% as: 1D$Total / TotalValue * 100
            total_day_pct = (total_day_val / total_value * 100) if total_value > 0 else 0
            
            table.add_section()
            # Totals row
            totals = [
                Text("TOTAL", style="bold white"),
                "",
                "",
                "",
            ]
            
            # Add empty columns for Y Price and Y-P Diff if enabled
            if self.show_diff:
                totals.append("")  # Y Price column
                totals.append("")  # Y-P Diff column
            
            totals.extend([
                Text(self.format_currency(total_value), style="bold white"),
                self.format_color(total_gl_pct, self._format_percentage(total_gl_pct)),
                self.format_color(total_day_val, self.format_currency(total_day_val)),
                self.format_color(total_day_pct, self._format_percentage(total_day_pct)),
                self.format_color(total_gl, self._format_signed_value(total_gl, self.format_currency(total_gl))),
                self.format_color(total_gl_pct, self._format_percentage(total_gl_pct)),
            ])
            
            # Add empty cells for Updated column(s)
            if self.show_diff:
                totals.append("")  # P Updated column
                totals.append("")  # Y Updated column
            else:
                totals.append("")  # Single Updated column
            table.add_row(*totals)
        
        return table
    
    def create_status_panel(self) -> Panel:
        """Create status panel with controls"""
        source = "[yellow]Yahoo Finance (slow)[/yellow]" if self.use_yahoo else "[blue]Public.com[/blue]"
        
        # Get current time with timezone
        now = self._get_current_time()
        tz_name = now.strftime("%Z") if self.local_tz else "Local"
        current_time = now.strftime("%H:%M:%S")
        
        # Show spinner when updating
        spinner = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
        spinner_char = spinner[int(time.time() * 10) % len(spinner)] if self.is_updating else ""
        last_update = self.last_update_time.strftime("%H:%M:%S") if self.last_update_time else "Never"
        update_status = f"{spinner_char} {last_update}" if self.is_updating else last_update
        
        cents_status = "[dim](hidden)[/dim]" if self.hide_cents else ""
        
        # Add error message if present
        error_line = ""
        if self.last_error:
            error_line = f"\n[bold red]⚠ Error:[/bold red] {self.last_error}"
        
        diff_status = "[dim](shown)[/dim]" if self.show_diff else ""
        
        controls = f"""
[bold]Current Price Data Source:[/bold] {source}
[bold]Current Time:[/bold] {current_time} {tz_name}  |  [bold]Last Updated:[/bold] {update_status}{error_line}

[bold]Controls:[/bold]
[yellow]0-9[/yellow]: Sort by column  |  [yellow]C[/yellow]: Toggle cents {cents_status}  |  [yellow]D[/yellow]: Toggle Y-P diff {diff_status}  |  [yellow]Z[/yellow]: Switch data provider (Public / Yahoo)  |  [yellow]R[/yellow]: Refresh  |  [red]Q[/red]: Quit
        """
        return Panel(controls, title="Status & Controls", border_style="cyan")
    
    def handle_key(self, char):
        """Handle keyboard input"""
        try:
            if char == 'q':
                self.running = False
                self.cancel_update = True  # Cancel any ongoing updates immediately
            elif char == 'c':
                # Toggle cents display
                self.hide_cents = not self.hide_cents
            elif char == 'd':
                # Toggle Y-P diff column (Yahoo prices auto-fetch in background when enabled)
                self.show_diff = not self.show_diff
            elif char == 'z':
                # Toggle data provider
                self.cancel_update = True  # Cancel any ongoing Yahoo fetch
                self.use_yahoo = not self.use_yahoo
            elif char == 'r':
                # Trigger manual refresh (will happen on next update cycle)
                pass
            elif char in '1234567890':
                # Map numbers to columns: symbol, qty, avg cost, price, value, %chg, 1d$, 1d%, g/l$, g/l%
                columns = ['symbol', 'quantity', 'avgCost', 'price', 'value', 
                          'pctChange', '1dValue', '1dPct', 'totalGL', 'glPct']
                idx = int(char) if char != '0' else 10
                if 1 <= idx <= len(columns):
                    new_col = columns[idx - 1]
                    if self.sort_column == new_col:
                        self.sort_direction = 'desc' if self.sort_direction == 'asc' else 'asc'
                    else:
                        self.sort_column = new_col
                        self.sort_direction = 'asc'
                    # Trigger immediate update
                    self.sort_needs_update = True
        except:
            pass
    
    def check_keyboard_input(self):
        """Check for keyboard input without blocking"""
        if select.select([sys.stdin], [], [], 0)[0]:
            char = sys.stdin.read(1).lower()
            self.handle_key(char)
    
    async def run(self):
        """Main run loop"""
        try:
            # Show disclaimer
            if not self.show_disclaimer():
                console.print("[red]You must accept the terms to continue.[/red]")
                return
            
            # Get API secret
            self.api_secret = self.get_api_secret()
            if not self.api_secret:
                console.print("[red]API secret is required.[/red]")
                return
            
            # Initial sync with timer
            from rich.progress import Progress, SpinnerColumn, TextColumn
            console.print("")
            with Progress(
                SpinnerColumn(),
                TextColumn("[cyan]Syncing portfolio..."),
                console=console,
            ) as progress:
                task = progress.add_task("sync", total=None)
                start_time = time.time()
                
                if not await self.fetch_portfolio():
                    console.print("[red]Failed to sync portfolio. Check your API secret.[/red]")
                    return
                
                await self.update_prices()
                self.sort_assets()
                
                elapsed = time.time() - start_time
            
            console.print(f"[green]✓ Portfolio synced successfully in {elapsed:.1f}s![/green]\n")
            
            # Ensure updating flag is cleared after initial sync
            self.is_updating = False
            
            # Set terminal to raw mode for non-blocking keyboard input
            fd = sys.stdin.fileno()
            old_settings = termios.tcgetattr(fd)
            tty.setcbreak(fd)
            
            # Live display loop - increased refresh rate for smoother updates
            from rich.console import Group
            
            # Create initial display before entering Live context
            try:
                table = self.create_table()
                status = self.create_status_panel()
                display = Group(table, status)
            except Exception as e:
                console.print(f"[red]Error creating initial display: {e}[/red]")
                import traceback
                traceback.print_exc()
                return
            
            # Create Live display and start it manually
            live = Live(display, console=console, refresh_per_second=10)
            console.print("[dim]About to start Live display...[/dim]")
            live.start()
            console.print("[dim]Live display started![/dim]")
            
            try:
                last_update = 0
                update_task = None
                
                while self.running:
                    # Check for keyboard input
                    self.check_keyboard_input()
                    
                    # Always yield control to allow background tasks to run
                    await asyncio.sleep(0)  # Yield immediately
                    
                    current_time = time.time()
                    
                    # Start price update task every 1 second (non-blocking)
                    if current_time - last_update >= 1:
                        # If previous update is still running, let it finish
                        if update_task is None or update_task.done():
                            last_update = current_time
                            # Create background task for price updates (does NOT include sorting)
                            update_task = asyncio.create_task(self.update_prices())
                    
                    # Check if sort was changed - sort immediately (instant operation)
                    if self.sort_needs_update:
                        self.sort_assets()
                        self.sort_needs_update = False
                        # Force immediate render after sort
                        table = self.create_table()
                        status = self.create_status_panel()
                        display = Group(table, status)
                        live.update(display)
                        continue  # Skip to next iteration immediately
                    
                    # Render display - happens every loop iteration (10 times per second)
                    table = self.create_table()
                    status = self.create_status_panel()
                    display = Group(table, status)
                    live.update(display)
                    
                    await asyncio.sleep(1.0 / DISPLAY_FPS)
                
                # Wait for final update to complete
                if update_task and not update_task.done():
                    await update_task
            except Exception as e:
                console.print(f"\n[red]Error in display loop: {e}[/red]")
                # Print traceback for debugging
                import traceback
                traceback.print_exc()
            finally:
                live.stop()
                # Restore terminal settings
                termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        finally:
            # Securely clean up secrets before exit - always runs
            console.print("\n[dim]Cleaning up...[/dim]")
            self.cleanup_secrets()
            console.print("[cyan]Exited securely.[/cyan]")


async def main():
    """Entry point"""
    console.print(Panel.fit(
        "[bold cyan]Portfolio Tracker CLI[/bold cyan]\n"
        "[dim]Real-time portfolio tracking for Public.com[/dim]",
        border_style="cyan"
    ))
    
    tracker = PortfolioTracker()
    await tracker.run()


if __name__ == "__main__":
    tracker = None
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
    finally:
        # Ensure cleanup happens even on unexpected exit
        # Note: tracker instance cleanup is handled in the run() method
        console.print("[dim]Final cleanup complete.[/dim]")
        sys.exit(0)
