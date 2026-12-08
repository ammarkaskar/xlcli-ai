import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from click.testing import CliRunner
from openpyxl import Workbook

from xlcli.cli import cli
from xlcli.provider_config import read_config, write_config
from xlcli.providers import CHAT_URLS, complete, resolve_provider


class ProviderTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        settings = patch("xlcli.provider_config.config_dir", return_value=self.directory / "config")
        settings.start()
        self.addCleanup(settings.stop)
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_no_groq_requirement_and_legacy_key_still_works(self):
        with self.assertRaisesRegex(ValueError, "provider setup"):
            resolve_provider()
        with patch.dict(os.environ, {"GROQ_API_KEY": "example"}):
            self.assertEqual(resolve_provider()[::2], ("groq", "example"))
        write_config({"provider": "claude", "model": "claude-model"})
        self.assertEqual(resolve_provider(api_key="legacy")[::2], ("groq", "legacy"))
        with self.assertRaisesRegex(ValueError, "Groq only"):
            resolve_provider(provider="claude", api_key="legacy")

    def test_switching_provider_does_not_reuse_saved_model_or_other_api_key(self):
        write_config({"provider": "groq", "model": "groq-model"})
        with patch.dict(os.environ, {"XLCLI_PROVIDER": "ollama", "GROQ_API_KEY": "example"}):
            with self.assertRaisesRegex(ValueError, "Choose a model"):
                resolve_provider()
            self.assertEqual(resolve_provider(model="local"), ("ollama", "local", None))

    def test_cloud_http_contracts(self):
        for provider in ("openai", "claude", "gemini", "groq"):
            with self.subTest(provider=provider), patch("xlcli.providers.httpx.post") as post:
                payload = {"choices": [{"finish_reason": "stop",
                                        "message": {"content": "SELECT 1"}}]}
                if provider == "claude":
                    payload = {"stop_reason": "end_turn",
                               "content": [{"type": "text", "text": "SELECT 1"}]}
                url = ("https://api.anthropic.com/v1/messages" if provider == "claude"
                       else CHAT_URLS[provider])
                post.return_value = httpx.Response(200, json=payload,
                                                   request=httpx.Request("POST", url))
                self.assertEqual(complete(provider, "chosen-model", "test-key", "system", "prompt"), "SELECT 1")
                self.assertEqual(post.call_args.args, (url,))
                args = post.call_args.kwargs
                self.assertEqual(args["json"]["model"], "chosen-model")
                if provider == "claude":
                    self.assertEqual(args["headers"]["x-api-key"], "test-key")
                else:
                    self.assertEqual(args["headers"]["Authorization"], "Bearer test-key")

    def test_empty_and_truncated_queries_have_clear_errors(self):
        for choices, error in (([], "no SQL"), (
            [{"finish_reason": "length", "message": {"content": "SELECT"}}], "incomplete SQL"
        )):
            with self.subTest(error=error), patch("xlcli.providers.httpx.post") as post:
                post.return_value = httpx.Response(200, json={"choices": choices},
                                                   request=httpx.Request("POST", CHAT_URLS["groq"]))
                with self.assertRaisesRegex(ValueError, error):
                    complete("groq", "model", "key", "system", "prompt")

    def test_setup_ollama_then_ask_and_chat_against_workbook(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["provider", "setup"], input="ollama\nlocal-model\n")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(read_config(), {"provider": "ollama", "model": "local-model"})
        result = runner.invoke(cli, ["provider", "list"])
        self.assertIn("Ollama (local, no key) (selected)", result.output)
        workbook = Workbook()
        workbook.active.append(["Sales"])
        workbook.active.append([987654321])
        path = self.directory / "sales.xlsx"
        workbook.save(path)

        with patch("xlcli.providers.httpx.post") as post:
            post.return_value = httpx.Response(
                200, json={"choices": [{"finish_reason": "stop", "message": {
                    "content": "```sql\nSELECT Sales FROM df\n```"}}]},
                request=httpx.Request("POST", CHAT_URLS["ollama"]),
            )
            for command, args, input_data in (
                ("ask", ["Show sales"], None),
                ("chat", [], "Show sales\nexit\n"),
            ):
                with self.subTest(command=command):
                    result = runner.invoke(cli, [command, str(path), *args], input=input_data)
                    self.assertEqual(result.exit_code, 0, result.output)
                    self.assertIn("987654321", result.output)
                    data = post.call_args.kwargs
                    self.assertNotIn("Authorization", data["headers"])
                    self.assertFalse(data["trust_env"])
                    self.assertEqual(data["json"]["model"], "local-model")
                    self.assertNotIn("987654321", json.dumps(data["json"]))

    def test_chatgpt_setup_lists_entitled_models_and_selects_account(self):
        with patch("xlcli.provider_cli.chatgpt.sign_in", return_value="client") as sign_in, patch(
            "xlcli.provider_cli.chatgpt.list_models", return_value=[("m1", "First"), ("m2", "Second")]
        ) as models:
            result = CliRunner().invoke(cli, ["provider", "setup", "chatgpt"], input="2\n")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Continue with ChatGPT", result.output)
        self.assertIn("2. Second (m2)", result.output)
        self.assertIsNone(sign_in.call_args.args[0])
        models.assert_called_once_with("client")
        self.assertEqual(read_config(), {
            "provider": "chatgpt", "model": "m2", "chatgpt_account": "client",
        })

    def test_setup_rejects_missing_provider_api_key_without_saving(self):
        result = CliRunner().invoke(cli, ["provider", "setup", "openai", "--model", "gpt-test"])
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("Set OPENAI_API_KEY", result.output)
        self.assertEqual(read_config(), {})

    def test_provider_test_sends_small_connection_prompt(self):
        write_config({"provider": "groq", "model": "test-model"})
        with patch.dict(os.environ, {"GROQ_API_KEY": "secret"}), patch(
            "xlcli.provider_cli.complete", return_value="XLCLI connection successful"
        ) as complete:
            result = CliRunner().invoke(cli, ["provider", "test"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Connection to Groq API", result.output)
        self.assertEqual(complete.call_args.args[:3], ("groq", "test-model", "secret"))
        self.assertNotIn("workbook", complete.call_args.args[4].lower())

    def test_provider_test_explains_missing_provider_configuration(self):
        result = CliRunner().invoke(cli, ["provider", "test"])
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("Choose an AI provider", result.output)
