import os
import stat
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from xlcli.provider_config import write_config


@unittest.skipUnless(os.name == "posix", "POSIX permission bits are unavailable")
class ProviderConfigPermissionsTests(unittest.TestCase):
    def test_session_file_and_existing_settings_directory_are_private(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "xlcli"
            directory.mkdir(mode=0o755)
            directory.chmod(0o755)
            with patch("xlcli.provider_config.config_dir", return_value=directory):
                write_config({"access_token": "secret"}, "chatgpt.json")

            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
            session = directory / "chatgpt.json"
            self.assertEqual(stat.S_IMODE(session.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
