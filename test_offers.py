import json
from pathlib import Path
import tempfile
import unittest

from Offer import Offer
from input_formatter import load_offer
from offer_store import OfferLimitError, OfferStore


class OfferStoreTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "offers.json"
        self.store = OfferStore(self.path)
        self.required = {
            "Base_pay": 90000,
            "Bonus": 0,
            "Equity_value": 0,
            "Remote_policy": "hybrid",
        }

    def test_reopen_all_offers_with_their_details_in_original_order(self):
        self.assertEqual(self.store.list_offers(), [])
        first = self.store.add_offer(self.required)
        second = self.store.add_offer({
            **self.required,
            "Base_pay": 105000,
            "Company_name": "Example Company",
            "Health_coverage": False,
            "PTO_days": 15,
            "Role": "full",
            "Benefits_notes": "Dental and vision",
            "Growth_notes": "Review after six months",
        })

        reopened = OfferStore(self.path).list_offers()
        self.assertEqual(reopened, [first, second])
        self.assertIsInstance(first, Offer)
        self.assertEqual(reopened[0].Bonus, 0)
        self.assertEqual(reopened[0].Equity_value, 0)
        self.assertEqual(reopened[1].Base_pay, 105000)
        self.assertIs(reopened[1].Health_coverage, False)
        self.assertEqual(reopened[1].Benefits_notes, "Dental and vision")
        self.assertEqual(reopened[1].Growth_notes, "Review after six months")

    def test_ten_offers_persist_after_attempting_an_eleventh(self):
        expected = []
        for index in range(10):
            offer = self.store.add_offer({**self.required, "Company_name": f"Company {index}"})
            expected.append(offer)

        reopened = OfferStore(self.path)
        self.assertEqual(reopened.list_offers(), expected)
        with self.assertRaisesRegex(OfferLimitError, r"10|ten"):
            reopened.add_offer({**self.required, "Company_name": "Eleventh company"})
        self.assertEqual(OfferStore(self.path).list_offers(), expected)

    def test_required_fields_and_invalid_values(self):
        self.store.add_offer(self.required)
        saved = self.path.read_bytes()
        for field in self.required:
            with self.subTest(missing=field), self.assertRaises(ValueError):
                data = self.required.copy()
                del data[field]
                self.store.add_offer(data)
        for field, value in [
            ("Base_pay", None), ("Bonus", True), ("Equity_value", -1),
            ("Remote_policy", ""), ("Remote_policy", "unknown"),
        ]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.store.add_offer({**self.required, field: value})
        self.assertEqual(self.path.read_bytes(), saved)

    def test_corrupt_collection_is_preserved(self):
        original = b'[{"Base_pay":'
        self.path.write_bytes(original)

        with self.assertRaises(ValueError):
            self.store.list_offers()
        with self.assertRaises(ValueError):
            self.store.add_offer(self.required)
        self.assertEqual(self.path.read_bytes(), original)

    def test_delete_offer_removes_only_the_requested_offer(self):
        first = self.store.add_offer({**self.required, "Company_name": "Amazon"})
        second = self.store.add_offer({**self.required, "Company_name": "Google"})
        third = self.store.add_offer({**self.required, "Company_name": "Meta"})

        self.assertEqual(self.store.delete_offer(1), second)
        self.assertEqual(self.store.list_offers(), [first, third])
        with self.assertRaises(IndexError):
            self.store.delete_offer(4)
        self.assertEqual(self.store.list_offers(), [first, third])

    def test_update_offer_changes_only_the_requested_offer(self):
        first = self.store.add_offer({**self.required, "Company_name": "Amazon"})
        second = self.store.add_offer({**self.required, "Company_name": "Google"})
        updated = self.store.update_offer(0, {
            **self.required, "Company_name": "Amazon Updated", "Base_pay": 175000,
        })

        self.assertEqual(updated.Company_name, "Amazon Updated")
        self.assertEqual(updated.Base_pay, 175000)
        self.assertEqual(self.store.list_offers(), [updated, second])
        with self.assertRaises(IndexError):
            self.store.update_offer(2, self.required)
        self.assertEqual(self.store.list_offers(), [updated, second])


class LegacyOfferTests(unittest.TestCase):
    def test_original_single_offer_file_still_loads(self):
        sample = Path(__file__).with_name("offer.json")
        original = json.loads(sample.read_text(encoding="utf-8"))
        loaded = load_offer(sample)

        self.assertIsInstance(loaded, Offer)
        for field, value in original.items():
            with self.subTest(field=field):
                self.assertEqual(getattr(loaded, field), value)


if __name__ == "__main__":
    unittest.main()
