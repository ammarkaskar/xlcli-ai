import unittest

import pandas as pd
from click.testing import CliRunner
from xlcli.cli import cli
from xlcli.query_engine import run_sql_on_dataframe


class SmokeTests(unittest.TestCase):
    def test_help(self):
        result = CliRunner().invoke(cli, ["--help"])
        self.assertEqual(result.exit_code, 0, result.output)

    def test_query(self):
        result = run_sql_on_dataframe(
            "SELECT SUM(amount) AS total FROM df",
            pd.DataFrame({"amount": [2, 3]}),
        )
        self.assertEqual(result.iloc[0, 0], 5)
