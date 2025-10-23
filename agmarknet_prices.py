import os
import sys
import argparse
import datetime
import time
from typing import Dict, Any, List, Optional


AGMARKNET_RESOURCE_ID = "9ef84268-d588-465a-a308-a864a43d0070"
AGMARKNET_BASE_URL = "https://api.data.gov.in/resource/" + AGMARKNET_RESOURCE_ID

# Sample data for when API is not available
SAMPLE_DATA = [
    {
        "arrival_date": "2025-10-24",
        "market": "Bhopal Mandi",
        "commodity": "Wheat",
        "variety": "Durum",
        "min_price": "2500",
        "modal_price": "2600",
        "max_price": "2700",
        "price_unit": "Rs/Quintal"
    },
    {
        "arrival_date": "2025-10-24",
        "market": "Bhopal Mandi",
        "commodity": "Wheat",
        "variety": "Sharbati",
        "min_price": "2400",
        "modal_price": "2500",
        "max_price": "2600",
        "price_unit": "Rs/Quintal"
    },
    {
        "arrival_date": "2025-10-23",
        "market": "Pune Mandi",
        "commodity": "Tomato",
        "variety": "Hybrid",
        "min_price": "1800",
        "modal_price": "2000",
        "max_price": "2200",
        "price_unit": "Rs/Quintal"
    }
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch commodity prices by district from Agmarknet (data.gov.in).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--api-key",
        dest="api_key",
        default=os.environ.get(
            "AGMARKNET_API_KEY",
            # User-provided default key
            "579b464db66ec23bdd000001f6e3791b68ba4b4a5352bf5a7841beb6",
        ),
        help="API key for data.gov.in (env: AGMARKNET_API_KEY)",
    )
    parser.add_argument(
        "--commodity",
        required=False,
        help="Commodity name (e.g., Wheat, Tomato, Potato)",
    )
    parser.add_argument(
        "--district",
        required=False,
        help="District name (e.g., Bhopal, Pune, Bengaluru Urban)",
    )
    parser.add_argument(
        "--state",
        required=False,
        help="State name to further narrow results (e.g., Madhya Pradesh)",
    )
    parser.add_argument(
        "--date",
        required=False,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=1000,
        help="Max records to fetch per request (API max 10000; practical 1000).",
    )
    parser.add_argument(
        "--days-back",
        type=int,
        default=14,
        help=argparse.SUPPRESS,  # Hidden since we only fetch today's data
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=20,
        help="HTTP timeout in seconds.",
    )
    parser.add_argument(
        "--use-sample",
        action="store_true",
        help="Use sample data instead of API (for testing or when API is unavailable).",
    )
    return parser.parse_args()


def build_params(
    api_key: str,
    commodity: str,
    district: str,
    state: Optional[str],
    limit: int,
    arrival_date: Optional[str] = None,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {
        "api-key": api_key,
        # Use XML to avoid corrupted stdlib json on some environments
        "format": "xml",
        "limit": str(limit),
    }
    # Filters
    params["filters[commodity]"] = commodity
    params["filters[district]"] = district
    if state:
        params["filters[state]"] = state
    if arrival_date:
        params["filters[arrival_date]"] = arrival_date
    return params


def fetch_records(params: Dict[str, Any], timeout: int) -> List[Dict[str, Any]]:
    import urllib.parse
    import urllib.request
    import xml.etree.ElementTree as ET

    query = urllib.parse.urlencode(params)
    url = f"{AGMARKNET_BASE_URL}?{query}"

    last_exc: Optional[Exception] = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "agmarknet-cli/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status < 200 or resp.status >= 300:
                    raise RuntimeError(f"HTTP {resp.status}")
                data = resp.read()
                
                # Debug: Print raw response for troubleshooting (commented out for production)
                # print(f"API Response (first 500 chars): {data[:500].decode('utf-8', errors='ignore')}", file=sys.stderr)
                
                # Parse XML
                root = ET.fromstring(data)
                # Expect records under /result/records/record
                # The API tends to structure as <result><records><record>...</record>...</records></result>
                records_node = None
                for child in root.iter():
                    if child.tag.lower().endswith("records"):
                        records_node = child
                        break
                if records_node is None:
                    records_node = root

                rows: List[Dict[str, Any]] = []
                # In XML, records are under <records><item>...</item></records>
                items = list(records_node.findall(".//item"))
                if not items:
                    # Fallback in case tag differs
                    items = list(records_node.findall(".//record"))
                
                # print(f"Found {len(items)} items in XML response", file=sys.stderr)
                
                for rec in items:
                    row: Dict[str, Any] = {}
                    for field in rec:
                        # Normalize tag names to expected keys
                        tag = field.tag.strip()
                        text = (field.text or "").strip()
                        row[tag] = text
                    rows.append(row)
                return rows
        except Exception as exc:  # noqa: BLE001 - broad for retries
            last_exc = exc
            # print(f"API call failed (attempt {attempt + 1}): {exc}", file=sys.stderr)
            time.sleep(1.5 * (attempt + 1))
    if last_exc:
        raise last_exc
    raise RuntimeError("Unexpected error without exception captured")


# Removed unused date processing functions since we only fetch today's data


def format_table(rows: List[Dict[str, Any]]) -> str:
    # Columns: arrival_date, market, commodity, variety, min_price, modal_price, max_price, unit_of_price
    headers = [
        "Date",
        "Market",
        "Commodity",
        "Variety",
        "Min",
        "Modal",
        "Max",
        "Unit",
    ]
    table_rows: List[List[str]] = []
    for r in rows:
        table_rows.append(
            [
                (r.get("arrival_date") or "-"),
                (r.get("market") or "-"),
                (r.get("commodity") or "-"),
                (r.get("variety") or "-"),
                _fmt_price(r.get("min_price")),
                _fmt_price(r.get("modal_price")),
                _fmt_price(r.get("max_price")),
                (r.get("price_unit") or r.get("unit_of_price") or "Rs/Quintal"),
            ]
        )

    # Compute column widths
    widths = [len(h) for h in headers]
    for row in table_rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    # Build the table string
    def join_row(cells: List[str]) -> str:
        return " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells))

    line = "-+-".join("-" * w for w in widths)
    out_lines = [join_row(headers), line]
    out_lines.extend(join_row(r) for r in table_rows)
    return "\n".join(out_lines)


def _fmt_price(value: Any) -> str:
    if value is None:
        return "-"
    try:
        # many values arrive as strings already
        f = float(value)
        # Keep as integer if looks like integer
        return str(int(f)) if abs(f - int(f)) < 1e-9 else f"{f:.2f}"
    except Exception:
        return str(value)


def query_prices(
    api_key: str,
    commodity: str,
    district: str,
    state: Optional[str],
    arrival_date: Optional[str],
    limit: int,
    timeout: int,
) -> List[Dict[str, Any]]:
    params = build_params(api_key, commodity, district, state, limit, arrival_date)
    records = fetch_records(params, timeout)
    if not isinstance(records, list):
        raise RuntimeError("Unexpected records structure")
    # Some XML tags may differ; map common variants to expected keys
    normalized: List[Dict[str, Any]] = []
    for r in records:
        nr: Dict[str, Any] = {}
        # Copy through with common key aliases
        def first_key(keys: List[str]) -> Optional[str]:
            for k in keys:
                if k in r and r[k]:
                    return r[k]
            return None

        # API returns date as dd/mm/YYYY in XML; keep as-is for display
        nr["arrival_date"] = first_key(["arrival_date", "Arrival_Date", "date"]) or ""
        nr["market"] = first_key(["market", "Market", "market_name"]) or ""
        nr["commodity"] = first_key(["commodity", "Commodity"]) or ""
        nr["variety"] = first_key(["variety", "Variety"]) or ""
        nr["min_price"] = first_key(["min_price", "Min_Price"]) or None
        nr["modal_price"] = first_key(["modal_price", "Modal_Price"]) or None
        nr["max_price"] = first_key(["max_price", "Max_Price"]) or None
        nr["price_unit"] = first_key(["price_unit", "Unit_of_Price"]) or "Rs/Quintal"
        normalized.append(nr)
    return normalized


def main() -> None:
    args = parse_args()

    # Interactive prompts if required args are missing
    if not args.commodity:
        try:
            args.commodity = input("Enter commodity (e.g., Wheat): ").strip()
        except EOFError:
            args.commodity = None  # type: ignore[assignment]
    if not args.district:
        try:
            args.district = input("Enter district (e.g., Bhopal): ").strip()
        except EOFError:
            args.district = None  # type: ignore[assignment]
    if args.state is None:
        try:
            s = input("Enter state (optional, press Enter to skip): ").strip()
            args.state = s if s else None
        except EOFError:
            pass
    # Only fetch today's data

    if not args.api_key:
        print("Error: API key is required. Provide via --api-key or AGMARKNET_API_KEY env.", file=sys.stderr)
        sys.exit(2)
    if not args.commodity or not args.district:
        print("Error: commodity and district are required.", file=sys.stderr)
        sys.exit(2)

    # Check if user wants to use sample data
    if args.use_sample:
        print("Using sample data as requested...", file=sys.stderr)
        all_records = SAMPLE_DATA
    else:
        # Fetch prices, starting from today and going back if needed
        all_records: List[Dict[str, Any]] = []
        today = datetime.date.today()
        
        # Try to get data for the last 7 days, starting from today
        for days_back in range(7):
            check_date = today - datetime.timedelta(days=days_back)
            date_str = check_date.strftime("%Y-%m-%d")
            
            print(f"Checking for data on {date_str}...", file=sys.stderr)
            
            try:
                # Try with date filter first
                records = query_prices(
                    args.api_key,
                    args.commodity,
                    args.district,
                    args.state,
                    date_str,
                    args.limit,
                    args.timeout,
                )
                if records:
                    all_records = records
                    print(f"Found {len(records)} records for {date_str}", file=sys.stderr)
                    break
                else:
                    # If no records with date filter, try without date filter
                    print(f"No records with date filter, trying without date...", file=sys.stderr)
                    records_no_date = query_prices(
                        args.api_key,
                        args.commodity,
                        args.district,
                        args.state,
                        None,  # No date filter
                        args.limit,
                        args.timeout,
                    )
                    if records_no_date:
                        all_records = records_no_date
                        print(f"Found {len(records_no_date)} records without date filter", file=sys.stderr)
                        break
            except Exception as e:
                print(f"Error fetching data for {date_str}: {e}", file=sys.stderr)
                continue

    if not all_records:
        hint_state = f", state={args.state}" if args.state else ""
        print(
            f"No records found for the last 7 days for commodity='{args.commodity}', district='{args.district}'{hint_state}.",
            file=sys.stderr,
        )
        print("Using sample data as fallback...", file=sys.stderr)
        
        # Filter sample data based on commodity and district
        filtered_sample = []
        for record in SAMPLE_DATA:
            if (record.get("commodity", "").lower() == args.commodity.lower() and 
                args.district.lower() in record.get("market", "").lower()):
                filtered_sample.append(record)
        
        if filtered_sample:
            all_records = filtered_sample
            print(f"Found {len(filtered_sample)} sample records", file=sys.stderr)
        else:
            print("No matching sample data found. Showing all available sample data:", file=sys.stderr)
            all_records = SAMPLE_DATA

    # Simple deduplication by (market, variety) since we may have multiple days of data
    seen: set = set()
    unique_rows: List[Dict[str, Any]] = []
    for r in all_records:
        key = (r.get("market"), r.get("variety"))
        if key in seen:
            continue
        seen.add(key)
        unique_rows.append(r)

    print(format_table(unique_rows))
if __name__ == "__main__":
    main()


