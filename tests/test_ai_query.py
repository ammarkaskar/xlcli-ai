import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

from xlcli.ai_query import natural_language_to_sql


class QueryResponseTests(unittest.TestCase):
    def query(self, choices):
        with patch("xlcli.ai_query.Groq") as groq:
            groq.return_value.chat.completions.create.return_value = SimpleNamespace(
                choices=choices
            )
            return natural_language_to_sql(
                "Show sales", pd.DataFrame({"Sales": [10]}), api_key="test"
            )

    def choice(self, content, finish_reason="stop"):
        return SimpleNamespace(
            message=SimpleNamespace(content=content), finish_reason=finish_reason
        )

    def test_empty_responses_have_an_actionable_error(self):
        for choices in ([], [self.choice(None)], [self.choice("   ")]):
            with self.subTest(choices=choices):
                with self.assertRaisesRegex(ValueError, "Groq returned no SQL"):
                    self.query(choices)

    def test_rejects_a_truncated_select(self):
        with self.assertRaisesRegex(ValueError, "Groq returned incomplete SQL"):
            self.query([self.choice("SELECT Sales FROM", finish_reason="length")])

    def test_accepts_complete_fenced_sql(self):
        self.assertEqual(
            self.query([self.choice("```sql\nSELECT Sales FROM df\n```")]),
            "SELECT Sales FROM df",
        )
