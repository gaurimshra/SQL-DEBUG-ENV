import importlib
import os
import unittest


class InferenceHelperTests(unittest.TestCase):
    def setUp(self):
        self.original_baseline_mode = os.environ.get("BASELINE_MODE")
        os.environ["BASELINE_MODE"] = "deterministic"
        self.inference = importlib.import_module("inference")
        self.inference = importlib.reload(self.inference)

    def tearDown(self):
        if self.original_baseline_mode is None:
            os.environ.pop("BASELINE_MODE", None)
        else:
            os.environ["BASELINE_MODE"] = self.original_baseline_mode

    def test_sanitize_model_sql_output_extracts_query(self):
        raw = "```sql\nSELECT city, name FROM users;\n```"
        self.assertEqual(
            self.inference.sanitize_model_sql_output(raw),
            "SELECT city, name FROM users",
        )

    def test_is_safe_select_query_rejects_mutation(self):
        self.assertTrue(self.inference.is_safe_select_query("SELECT * FROM users"))
        self.assertFalse(self.inference.is_safe_select_query("DELETE FROM users"))

    def test_deterministic_mode_uses_task_fallback(self):
        query = self.inference.choose_query(
            "medium_logic_fix",
            {
                "task_description": "Return completed revenue only.",
                "schema_info": "orders(...)",
                "broken_query": "SELECT SUM(amount) FROM orders",
            },
            step=1,
            history=[],
        )
        self.assertEqual(
            query,
            "SELECT SUM(amount) AS total_revenue FROM orders WHERE status = 'completed'",
        )


if __name__ == "__main__":
    unittest.main()
