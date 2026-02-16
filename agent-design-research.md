# Agent Design Research: Financial Research Assistant

## Problem Statement

Designing an agent system where Claude Code acts as a personal research assistant
for financial data analysis. The workflow involves:

- Fetching market data (e.g., treasury rates by tenor)
- Computing statistics (mean, std dev, spreads)
- Plotting time series
- Iterative, exploratory analysis where each question builds on prior results

## Design Options Considered

### Option A: Curated Structured Tools

Define explicit tools for each operation:
- `get_rate(tenor, start_date, end_date)`
- `compute_mean(series, window)`
- `compute_std(series, window)`
- `compute_spread(series_a, series_b)`
- `plot_series(series, title, ...)`
- `push_image(path, destination)`

**Pros:**
- Deterministic, testable operations
- Controlled API access and auth

**Cons:**
- Rigid; every new question type requires a new tool
- State management between tool calls is complex
- Plotting tools either have too many parameters or too few
- You're reimplementing a worse version of pandas/numpy/matplotlib

### Option B: Code Execution (Recommended)

The model writes and executes Python directly. A thin tool layer handles only
data fetching and external integrations.

**Pros:**
- Fully flexible; handles any computation without new tool definitions
- State management is natural (Python variables/namespaces)
- Full power of pandas, numpy, matplotlib, scipy
- Plotting is trivial and infinitely customizable

**Cons:**
- Less deterministic (model writes varying code)
- Requires a Python environment with dependencies installed
- Security considerations if running untrusted code

## Recommended Architecture

```
Layer 1 - Structured Tools (thin):
  - fetch_treasury_rate(tenor, start_date, end_date)
    Handles: API auth, rate limiting, caching, response normalization
  - push_file(local_path, remote_destination)
    Handles: Auth to cloud storage / drive

Layer 2 - Code Execution (thick):
  - Model writes Python for ALL computation, statistics, and plotting
  - Uses pandas, numpy, matplotlib, scipy directly
  - State persists across the session via variables or serialization
```

## Implementation Options for Claude Code

### Option 1: MCP Server for Data + Bash for Python

Build a small MCP server exposing data-fetching tools. Claude Code discovers
them automatically. All computation happens via Python executed in bash.

```python
# MCP server exposes:
# - fetch_treasury_rate(tenor, start, end) -> JSON
# - push_file(path, destination) -> URL

# Claude Code then writes and runs Python:
# python3 script.py
```

### Option 2: Pure Python via Bash

Skip MCP. Embed API keys in environment variables. The model writes Python
scripts that handle everything including data fetching.

### Option 3: Jupyter-style Persistent Session

Use a long-running Python process (or Jupyter kernel) so state persists
naturally between queries without serialization.

## Key Design Principle

Build tools for **capabilities the model doesn't have**:
- Authenticated API access
- Pushing files to external services
- Accessing proprietary data sources

Do NOT build tools for **things the model can do by writing code**:
- Math and statistics
- Data manipulation
- Plotting and visualization
- String/date/format transformations

The model is a competent Python programmer. Let it program.
