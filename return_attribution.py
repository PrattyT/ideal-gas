"""
Return Attribution: decompose a stock's cumulative return into
Market + Sector + Idiosyncratic, using rolling 21-day hierarchical OLS betas.

Reproduces the bottom panel of the TradingView "Combined Return Shading" /
return-attribution indicator.

Usage:
    python return_attribution.py                 # GOOGL vs SPY/XLC, 3y (synthetic data)
    python return_attribution.py NVDA SPY SMH 3y
"""

import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

WINDOW = 21


def rolling_slope(y: pd.Series, x: pd.Series, window: int) -> pd.Series:
    """OLS slope of y on x over a trailing window: Cov(y,x)/Var(x)."""
    cov = y.rolling(window).cov(x)
    var = x.rolling(window).var()
    return cov / var


def attribute(stock: pd.Series, market: pd.Series, sector: pd.Series,
              window: int = WINDOW) -> pd.DataFrame:
    """Returns a frame of daily + cumulative market/sector/idio contributions."""
    rs = stock.pct_change()
    rm = market.pct_change()
    rx = sector.pct_change()
    df = pd.DataFrame({"rs": rs, "rm": rm, "rx": rx}).dropna()

    # 1. market beta (stock on market)
    b_mkt = rolling_slope(df["rs"], df["rm"], window)
    # 2. purge market from sector; keep the residual
    gamma = rolling_slope(df["rx"], df["rm"], window)
    s_pure = df["rx"] - gamma * df["rm"]
    # 3. sector beta: stock's market-residual on purged sector
    u1 = df["rs"] - b_mkt * df["rm"]
    b_sec = rolling_slope(u1, s_pure, window)

    mkt = b_mkt * df["rm"]
    sec = b_sec * s_pure
    idio = df["rs"] - mkt - sec          # plug -> exact sum

    out = pd.DataFrame({
        "stock_ret": df["rs"],
        "market": mkt, "sector": sec, "idio": idio,
        "beta_mkt": b_mkt, "beta_sec": b_sec,
    }).dropna()

    for c in ["stock_ret", "market", "sector", "idio"]:
        out[c + "_cum"] = out[c].cumsum()
    return out


def synthetic_prices(n: int, drift: float, vol: float, seed: int,
                     start: str = "2022-06-01") -> pd.Series:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, periods=n)
    log_rets = rng.normal(drift / 252, vol / np.sqrt(252), n)
    prices = 100 * np.exp(np.cumsum(log_rets))
    return pd.Series(prices, index=dates)


def make_correlated_prices(n: int = 756, start: str = "2022-06-01"):
    """
    Construct synthetic GOOGL / SPY / XLC with realistic correlations.
    SPY: ~12% ann drift, 18% vol
    XLC: correlated heavily with SPY (~0.85), slightly higher vol
    GOOGL: correlated with both, plus idiosyncratic component
    """
    rng = np.random.default_rng(42)
    dates = pd.bdate_range(start, periods=n)

    # factor shocks
    mkt_shock = rng.normal(0.12 / 252, 0.18 / np.sqrt(252), n)
    sec_shock  = rng.normal(0.00 / 252, 0.08 / np.sqrt(252), n)
    idio_shock = rng.normal(0.06 / 252, 0.12 / np.sqrt(252), n)

    spy_ret  = mkt_shock + rng.normal(0, 0.02 / np.sqrt(252), n)
    xlc_ret  = 0.9 * mkt_shock + sec_shock + rng.normal(0, 0.03 / np.sqrt(252), n)
    # GOOGL: beta_mkt ~1.1, beta_sec ~0.7, + idio
    googl_ret = 1.1 * mkt_shock + 0.7 * sec_shock + idio_shock

    spy   = pd.Series(100 * np.exp(np.cumsum(spy_ret)),   index=dates, name="SPY")
    xlc   = pd.Series(100 * np.exp(np.cumsum(xlc_ret)),   index=dates, name="XLC")
    googl = pd.Series(100 * np.exp(np.cumsum(googl_ret)), index=dates, name="GOOGL")
    return googl, spy, xlc


def plot(out: pd.DataFrame, ticker: str, market_ticker: str,
         sector_ticker: str, period: str, out_path: str):
    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(13, 6))
    x = out.index
    cyan, orange, magenta = "#26C6DA", "#FB8C00", "#D500F9"

    ax.fill_between(x, 0, out["market_cum"] * 100,
                    color=cyan, alpha=.55, label=f"Market ({market_ticker})")
    ax.fill_between(x, out["market_cum"] * 100,
                    (out["market_cum"] + out["sector_cum"]) * 100,
                    color=orange, alpha=.55, label=f"Sector ({sector_ticker})")
    ax.fill_between(x, (out["market_cum"] + out["sector_cum"]) * 100,
                    (out["market_cum"] + out["sector_cum"] + out["idio_cum"]) * 100,
                    color=magenta, alpha=.45, label="Idiosyncratic")
    ax.plot(x, out["stock_ret_cum"] * 100, color="white", lw=1.8,
            label=f"{ticker} total")
    ax.axhline(0, color="gray", lw=.6)
    ax.set_title(
        f"{ticker} — cumulative return attribution  "
        f"(rolling {WINDOW}d betas · {period} · synthetic data)",
        fontsize=12,
    )
    ax.set_ylabel("cumulative contribution (%)")
    ax.legend(loc="upper left", framealpha=.2)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    print(f"saved {out_path}")


def main():
    args = sys.argv[1:]
    ticker = args[0] if len(args) > 0 else "GOOGL"
    market = args[1] if len(args) > 1 else "SPY"
    sector = args[2] if len(args) > 2 else "XLC"
    period = args[3] if len(args) > 3 else "3y"

    # try live data, fall back to synthetic
    try:
        import yfinance as yf
        data = yf.download([ticker, market, sector], period=period,
                           auto_adjust=True, progress=False)["Close"]
        if data.empty or data.isnull().all().any():
            raise ValueError("empty download")
        stock_px, market_px, sector_px = data[ticker], data[market], data[sector]
        data_source = "live"
    except Exception:
        print("Note: live data unavailable — using synthetic prices.")
        stock_px, market_px, sector_px = make_correlated_prices()
        data_source = "synthetic"

    out = attribute(stock_px, market_px, sector_px)

    last = out.iloc[-1]
    print(f"\n=== {ticker} return attribution ({period}, {data_source}) ===")
    print(f"Total return : {last['stock_ret_cum']*100:7.2f}%")
    print(f"  Market     : {last['market_cum']*100:7.2f}%")
    print(f"  Sector     : {last['sector_cum']*100:7.2f}%")
    print(f"  Idio       : {last['idio_cum']*100:7.2f}%")
    print(f"Current betas: market {last['beta_mkt']:.2f}, sector {last['beta_sec']:.2f}")

    out_path = f"{ticker}_attribution.png"
    plot(out, ticker, market, sector, period, out_path)


if __name__ == "__main__":
    main()
