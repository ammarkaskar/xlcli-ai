import unittest

import pandas as pd

from xlcli.data_cleaning import clean_dataframe


class CleanDataframeTests(unittest.TestCase):
    def test_headers_that_collide_after_trimming(self):
        source = pd.DataFrame([[" a ", " b "]], columns=[" Name", "Name "])
        expected = pd.DataFrame([["a", "b"]], columns=["Name", "Name"])
        pd.testing.assert_frame_equal(clean_dataframe(source), expected)
        self.assertEqual(source.iloc[0, 0], " a ")

    def test_duplicate_mixed_type_headers(self):
        source = pd.DataFrame([[" a ", 42]], columns=["Name", "Name"])
        expected = pd.DataFrame([["a", 42]], columns=["Name", "Name"])
        pd.testing.assert_frame_equal(clean_dataframe(source), expected)

    def test_trimming_disabled(self):
        source = pd.DataFrame([[" a "]], columns=[" Name "])
        pd.testing.assert_frame_equal(
            clean_dataframe(source, trim_whitespace=False), source
        )
