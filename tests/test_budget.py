"""Testes do guardiao do teto de credito da Command Code (Requisito 8)."""

import unittest

from cristo_bench.budget import (
    FALLBACK_RATE_PER_1M,
    BudgetExceededError,
    CommandCodeBudget,
)

PRICING = {
    "models": {
        "claude-sonnet-5-5": {"input_per_1m": 2.0, "output_per_1m": 10.0},
    }
}


class TestCommandCodeBudget(unittest.TestCase):
    def test_rate_known_model(self):
        budget = CommandCodeBudget(PRICING)
        self.assertEqual(budget.rate("claude-sonnet-5-5"), (2.0, 10.0))

    def test_rate_unknown_model_uses_conservative_fallback(self):
        budget = CommandCodeBudget(PRICING)
        self.assertEqual(budget.rate("modelo-inexistente"), FALLBACK_RATE_PER_1M)

    def test_cost_from_usage(self):
        budget = CommandCodeBudget(PRICING)
        cost = budget.cost_from_usage("claude-sonnet-5-5", 1_000_000, 1_000_000)
        self.assertAlmostEqual(cost, 12.0)

    def test_estimate_usd(self):
        budget = CommandCodeBudget(PRICING)
        # 100 chars -> 25 tokens + 16 de folga = 41 tokens de entrada.
        estimate = budget.estimate_usd("claude-sonnet-5-5", 100, 8000)
        self.assertAlmostEqual(estimate, (41 * 2.0 + 8000 * 10.0) / 1_000_000)

    def test_check_blocks_when_already_near_ceiling(self):
        budget = CommandCodeBudget(PRICING, max_usd=30.0, prior_spend=29.6)
        with self.assertRaises(BudgetExceededError):
            budget.check_before_call("claude-sonnet-5-5", 100, 8000)

    def test_check_blocks_when_projection_exceeds_ceiling(self):
        budget = CommandCodeBudget(PRICING, max_usd=0.5, safety_buffer_usd=0.05, prior_spend=0.2)
        with self.assertRaises(BudgetExceededError):
            budget.check_before_call("modelo-inexistente", 100, 8000)

    def test_check_passes_below_ceiling(self):
        budget = CommandCodeBudget(PRICING, max_usd=30.0, prior_spend=1.0)
        estimate = budget.check_before_call("claude-sonnet-5-5", 100, 8000)
        self.assertGreater(estimate, 0.0)

    def test_record_raises_after_crossing_soft_limit(self):
        budget = CommandCodeBudget(PRICING, max_usd=30.0, prior_spend=28.45)
        with self.assertRaises(BudgetExceededError):
            budget.record_actual_spend(0.10)
        self.assertAlmostEqual(budget.spent_usd, 28.55)

    def test_record_ok_below_soft_limit(self):
        budget = CommandCodeBudget(PRICING, max_usd=30.0, prior_spend=10.0)
        self.assertAlmostEqual(budget.record_actual_spend(1.0), 11.0)

    def test_prior_spend_between_runs_counts(self):
        budget = CommandCodeBudget(PRICING, max_usd=1.0, safety_buffer_usd=0.1, prior_spend=0.95)
        with self.assertRaises(BudgetExceededError):
            budget.check_before_call("claude-sonnet-5-5", 10, 100)


if __name__ == "__main__":
    unittest.main()
