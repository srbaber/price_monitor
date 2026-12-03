# price_monitor
A simple vibe coded python script for checking the price of a car on a dealer website.

Run the price extractor with the default Bob Steele Chevrolet listing:

```powershell
python extract_price.py
```

Pass another inventory URL as the first argument to check a different listing:

```powershell
python extract_price.py "https://example.com/inventory/vehicle/"
```

The script uses Python's standard library and reads schema.org offer data or
common price metadata from the page. Some dealer sites block automated requests
or render prices only in JavaScript; in those cases, it reports the HTTP error
or that no structured price was found.
