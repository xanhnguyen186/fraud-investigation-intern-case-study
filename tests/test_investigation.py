import unittest

import pandas as pd

from src.investigation import analyse


class InvestigationTests(unittest.TestCase):
    def setUp(self):
        # Each test starts with three valid sample transactions.
        self.transactions = pd.DataFrame({
            "#": [1, 2, 3],
            "Customer": ["Lan", "Lan", "Lan"],
            "Time (GMT+7)": ["2020-09-01 08:00", "2020-09-01 09:00", "2020-09-01 10:00"],
            "Latitude": [21.0, 21.5, 22.0],
            "Longitude": [105.0, 105.5, 106.0],
            "IP address": ["192.0.2.1", "192.0.2.2", "192.0.2.3"],
        })

    def test_invalid_latitude(self):
        self.transactions.loc[1, "Latitude"] = -92.253425
        result = analyse(self.transactions)
        self.assertEqual(result["valid_latitude"].tolist(), [True, False, True])

    def test_invalid_longitude(self):
        self.transactions.loc[1, "Longitude"] = 181
        result = analyse(self.transactions)
        self.assertEqual(result["valid_longitude"].tolist(), [True, False, True])

    def test_invalid_ipv4(self):
        self.transactions.loc[1, "IP address"] = "156.33.341.9"
        result = analyse(self.transactions)
        self.assertEqual(result["valid_ip"].tolist(), [True, False, True])