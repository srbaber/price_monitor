import unittest

from extract_price import extract_price


class ExtractPriceTests(unittest.TestCase):
    def test_extracts_price_and_currency_from_product_offer(self):
        html = """
        <script type="application/ld+json">
        {"@type":"Product","offers":{"@type":"Offer",
        "price":"33995.00","priceCurrency":"USD"}}
        </script>
        """

        self.assertEqual(extract_price(html), ("33995.00", "USD"))

    def test_extracts_price_from_product_metadata(self):
        html = """
        <meta property="product:price:amount" content="34,250">
        <meta property="product:price:currency" content="USD">
        """

        self.assertEqual(extract_price(html), ("34250", "USD"))

    def test_reports_missing_price(self):
        with self.assertRaisesRegex(ValueError, "No price was found"):
            extract_price("<html><body>No listing price</body></html>")


if __name__ == "__main__":
    unittest.main()
