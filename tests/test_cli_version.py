import unittest
from importlib.metadata import PackageNotFoundError
from unittest.mock import patch

from click.testing import CliRunner

from xlcli.cli import _package_version, cli


class VersionTests(unittest.TestCase):
    def test_version_option_matches_package_version(self):
        result = CliRunner().invoke(cli, ["--version"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(result.output.strip(), f"xlcli, version {_package_version()}")

    def test_banner_uses_distribution_metadata(self):
        with patch("xlcli.cli.version", return_value="2.4.0") as version:
            result = CliRunner().invoke(cli)
        self.assertEqual(result.exit_code, 0, result.output)
        version.assert_called_once_with("xlcli-ai")
        self.assertIn("Version 2.4.0", result.output)

    def test_missing_distribution_has_source_checkout_fallback(self):
        with patch("xlcli.cli.version", side_effect=PackageNotFoundError):
            self.assertEqual(_package_version(), "unknown")
