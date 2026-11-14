import unittest

from Offer import Offer
from scoring import calculate_score


class TestScoring(unittest.TestCase):

    def test_sample_offer_score(self):
        offer = Offer(
            Company_name="Amazon",
            Base_pay=90000,
            Bonus=5000,
            Health_coverage=True,
            PTO_days=20,
            Role="full",
            Remote_policy="hybrid",
        )

        # Expected score: 67.5, rounded to 68
        self.assertEqual(calculate_score(offer), 68)

    def test_offer_at_or_above_benchmarks_scores_100(self):
        offer = Offer(
            Company_name="Test Company",
            Base_pay=200000,
            Bonus=30000,
            Health_coverage=True,
            PTO_days=30,
            Role="full",
            Remote_policy="remote",
        )

        self.assertEqual(calculate_score(offer), 100)

    def test_offer_with_empty_values_scores_zero(self):
        offer = Offer(
            Company_name="Test Company",
            Base_pay=None,
            Bonus=None,
            Health_coverage=None,
            PTO_days=None,
            Role=None,
            Remote_policy=None,
        )

        self.assertEqual(calculate_score(offer), 0)


if __name__ == "__main__":
    unittest.main()