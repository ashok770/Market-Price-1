Agmarknet Price Fetcher
=======================

Small Python CLI to fetch commodity prices by district from the data.gov.in Agmarknet dataset.

Requirements
------------

- Python 3.8+
- Install dependencies:

```bash
pip install -r requirements.txt
```

Usage
-----

You can pass the API key with `--api-key` or via the `AGMARKNET_API_KEY` environment variable. Your API key is already set in the script as a default, but you can override it.

Examples (Windows PowerShell):

```powershell
python .\agmarknet_prices.py --commodity Wheat --district Bhopal --state "Madhya Pradesh"
```

If the API is not available, the script will automatically fall back to sample data. You can also force the use of sample data for testing:

```powershell
python .\agmarknet_prices.py --commodity Wheat --district Bhopal --state "Madhya Pradesh" --use-sample
```

Options
-------

```text
--api-key       API key for data.gov.in (or set AGMARKNET_API_KEY)
--commodity     Commodity name, e.g. Wheat, Tomato, Potato (required)
--district      District name, e.g. Bhopal, Pune (required)
--state         Optional state to narrow results
--limit         Max records per request (default 1000)
--timeout       HTTP timeout in seconds (default 20)
--use-sample    Use sample data instead of API (for testing or when API is unavailable)
```

Output
------

Tabular console output containing Date, Market, Commodity, Variety, Min/Modal/Max prices and Unit.

Notes
-----

- The script automatically tries to fetch data from the last 7 days if today's data is not available.
- If the API is not working, the script will automatically fall back to sample data.
- Use `--use-sample` flag to force the use of sample data for testing purposes.
- Prices are typically in Rs/Quintal. Fields may vary slightly; the tool normalizes common ones.

