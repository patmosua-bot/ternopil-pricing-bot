"""National Bank of Ukraine official USD rate - free, public, no key."""
import requests

URL = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange"


def usd_rate() -> float:
    resp = requests.get(URL, params={"valcode": "USD", "json": ""}, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    return float(data[0]["rate"])
