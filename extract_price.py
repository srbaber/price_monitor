#!/usr/bin/env python3
"""Extract a vehicle's listed price from a dealer inventory page."""

import argparse
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
import json
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_URL = (
    "https://www.bobsteelechevy.com/inventory/"
    "new-2026-chevrolet-colorado-wt-rear-wheel-drive-crew-cab-"
    "1gcpsbek7t1330215/"
)
USER_AGENT = (
    "Mozilla/5.0 (compatible; PriceMonitor/1.0; "
    "+https://github.com/srbaber/price_monitor)"
)
PRICE_PATTERN = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?")


def _price_value(value):
    """Return a normalized decimal string from a schema or metadata value."""
    if value is None:
        return None

    match = PRICE_PATTERN.search(str(value).replace("\u00a0", " "))
    if not match:
        return None

    try:
        price = Decimal(match.group().replace(",", ""))
    except InvalidOperation:
        return None

    if not price.is_finite() or price < 0:
        return None

    return format(price, "f")


def _offer_prices(value):
    """Yield price and currency pairs from nested schema.org offers."""
    if isinstance(value, list):
        for item in value:
            yield from _offer_prices(item)
        return
    if not isinstance(value, dict):
        return

    types = value.get("@type", [])
    if isinstance(types, str):
        types = [types]
    if any(item in ("Offer", "AggregateOffer") for item in types):
        currency = value.get("priceCurrency")
        for key in ("price", "lowPrice"):
            price = _price_value(value.get(key))
            if price is not None:
                yield price, currency
                return
        if "priceSpecification" in value:
            yield from _offer_prices(value["priceSpecification"])

    for key, child in value.items():
        if key != "@context":
            yield from _offer_prices(child)


class _PagePriceParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.json_ld = []
        self.meta_prices = []
        self.itemprop_prices = []
        self.currency = None
        self._script_parts = None
        self._price_element = None
        self._price_text = []

    def handle_starttag(self, tag, attrs):
        attrs = {key.lower(): value for key, value in attrs if value is not None}
        if tag.lower() == "script" and attrs.get("type", "").lower() == "application/ld+json":
            self._script_parts = []

        if tag.lower() == "meta":
            key = (attrs.get("property") or attrs.get("name") or attrs.get("itemprop") or "").lower()
            content = attrs.get("content")
            if content and key in ("product:price:currency", "og:price:currency"):
                self.currency = content
            if content and (
                key in ("product:price:amount", "og:price:amount", "price")
                or key.endswith(":price:amount")
            ):
                currency = attrs.get("currency")
                self.meta_prices.append((content, currency))

        if attrs.get("itemprop", "").lower() == "price":
            content = attrs.get("content") or attrs.get("value")
            if content:
                self.itemprop_prices.append((content, None))
            else:
                self._price_element = tag.lower()
                self._price_text = []

        for key in ("data-price", "data-sale-price"):
            if attrs.get(key):
                self.meta_prices.append((attrs[key], None))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "script" and self._script_parts is not None:
            self.json_ld.append("".join(self._script_parts))
            self._script_parts = None
        if tag == self._price_element:
            text = "".join(self._price_text).strip()
            if text:
                self.itemprop_prices.append((text, None))
            self._price_element = None
            self._price_text = []

    def handle_data(self, data):
        if self._script_parts is not None:
            self._script_parts.append(data)
        if self._price_element is not None:
            self._price_text.append(data)


def extract_price(html):
    """Return the first structured price found as (amount, currency)."""
    parser = _PagePriceParser()
    parser.feed(html)

    for block in parser.json_ld:
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        for price, currency in _offer_prices(data):
            normalized = _price_value(price)
            if normalized is not None:
                return normalized, currency

    for candidates in (parser.meta_prices, parser.itemprop_prices):
        for value, currency in candidates:
            normalized = _price_value(value)
            if normalized is not None:
                return normalized, currency or parser.currency

    raise ValueError("No price was found in the page's structured data or metadata.")


def fetch_html(url, timeout):
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def main():
    argument_parser = argparse.ArgumentParser(
        description="Extract a vehicle listing price from a dealer inventory page."
    )
    argument_parser.add_argument("url", nargs="?", default=DEFAULT_URL)
    argument_parser.add_argument("--timeout", type=float, default=20.0)
    args = argument_parser.parse_args()

    try:
        price, currency = extract_price(fetch_html(args.url, args.timeout))
    except HTTPError as error:
        print(f"Could not fetch page: HTTP {error.code} ({error.reason}).", file=sys.stderr)
        return 1
    except (URLError, TimeoutError, ValueError) as error:
        print(f"Could not extract price: {error}", file=sys.stderr)
        return 1

    result = f"Price: {price}"
    if currency:
        result += f" {currency}"
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
