import unittest
import pandas as pd
from xlcli.query_engine import run_sql_on_dataframe

class QueryTests(unittest.TestCase):
    def test_select(self):
        result = run_sql_on_dataframe("SELECT SUM(x) AS total FROM df", pd.DataFrame({"x": [1, 2]}))
        self.assertEqual(result.iloc[0, 0], 3)

    def test_denied_statements(self):
        for sql in ("DELETE FROM df", "ATTACH DATABASE ':memory:' AS other", "PRAGMA user_version=1", "DROP TABLE df"):
            with self.subTest(sql=sql), self.assertRaises(pd.errors.DatabaseError):
                run_sql_on_dataframe(sql, pd.DataFrame({"x": [1]}))
