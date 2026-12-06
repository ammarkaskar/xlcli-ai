import base64
import hashlib
import json
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlencode, urlsplit
from unittest.mock import patch

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from xlcli import chatgpt
from xlcli.provider_config import read_config, write_config


def tokens():
    return {"access_token": "access", "refresh_token": "refresh", "expires_in": 3600,
            "scope": chatgpt.SCOPE}


class ChatGPTTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        config = patch("xlcli.provider_config.config_dir", return_value=Path(directory.name))
        config.start()
        self.addCleanup(config.stop)

    def test_callback_validates_state_and_keeps_callback_on_loopback(self):
        results = []

        def open_browser(auth_url):
            redirect = parse_qs(urlsplit(auth_url).query)["redirect_uri"][0]

            def browser():
                for state in ("wrong", "correct"):
                    response = httpx.get(redirect + "?" + urlencode(
                        {"state": state, "code": "example", "client_id": "oaiapp_example"}
                    ), trust_env=False, timeout=5)
                    results.append(response.status_code)

            thread = threading.Thread(target=browser, daemon=True)
            thread.start()
            self.addCleanup(thread.join, 5)
            return True

        with patch("xlcli.chatgpt.webbrowser.open", side_effect=open_browser):
            result, redirect = chatgpt._browser_callback({"state": "correct"}, lambda msg: None)
        self.assertTrue(redirect.startswith("http://127.0.0.1:"))
        self.assertEqual(result["code"], "example")
        self.doCleanups()
        self.assertEqual(results, [400, 200])

    def test_sign_in_uses_pkce_and_checks_identity_before_saving(self):
        def callback(params, announce):
            self.assertEqual(params["client_id"], "dynamic_agent_client")
            self.assertEqual(params["resource"], chatgpt.RESOURCE)
            self.challenge = params["code_challenge"]
            return {"client_id": "oaiapp_example", "code": "code"}, "http://127.0.0.1:123/auth/callback"

        with patch("xlcli.chatgpt._browser_callback", side_effect=callback), patch(
            "xlcli.chatgpt._json_request", return_value={**tokens(), "id_token": "id-token"}
        ) as request, patch("xlcli.chatgpt._verify_identity", return_value={"sub": "subject"}):
            account = chatgpt.sign_in(None, lambda msg: None)
        form = request.call_args.kwargs["data"]
        challenge = base64.urlsafe_b64encode(hashlib.sha256(form["code_verifier"].encode()).digest())
        self.assertEqual(challenge.decode().rstrip("="), self.challenge)
        self.assertEqual(form["client_id"], account)
        self.assertEqual(chatgpt.accounts()[account]["subject"], "subject")
        self.assertEqual(chatgpt.accounts()[account]["refresh_token"], "refresh")

    def test_identity_checks_signature_issuer_audience_and_nonce(self):
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        key = jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
        key["kid"] = "example"
        claims = {"sub": "subject", "iss": chatgpt.ISSUER, "aud": "oaiapp_example",
                  "nonce": "nonce", "iat": int(time.time()), "exp": int(time.time()) + 60}
        encoded = jwt.encode(claims, private_key, "RS256", headers={"kid": "example"})
        with patch("xlcli.chatgpt._metadata_url", return_value=chatgpt.ISSUER + "/jwks"), patch(
            "xlcli.chatgpt._json_request", return_value={"keys": [key]}
        ):
            self.assertEqual(chatgpt._verify_identity(encoded, "oaiapp_example", "nonce")["sub"], "subject")
            with self.assertRaisesRegex(ValueError, "verify"):
                chatgpt._verify_identity(encoded, "different-client", "nonce")
            with self.assertRaisesRegex(ValueError, "verify"):
                chatgpt._verify_identity(encoded, "oaiapp_example", "incorrect")

    def test_refresh_rotation_and_logout(self):
        record = {**chatgpt._token_fields(tokens()), "expires_at": 0,
                  "subject": "subject", "email": "example@example.invalid"}
        write_config({"accounts": {"client": record}}, chatgpt.SESSIONS)
        with patch("xlcli.chatgpt._json_request", return_value={
            **tokens(), "access_token": "next-access", "refresh_token": "next-refresh"
        }) as request:
            self.assertEqual(chatgpt.access_token("client"), "next-access")
            self.assertEqual(chatgpt.access_token("client"), "next-access")
            request.assert_called_once()
        self.assertEqual(read_config(chatgpt.SESSIONS)["accounts"]["client"]["refresh_token"], "next-refresh")
        with patch("xlcli.chatgpt._metadata_url", side_effect=ValueError):
            self.assertFalse(chatgpt.sign_out("client"))
        self.assertNotIn("refresh_token", chatgpt.accounts()["client"])

    def test_logout_clears_only_the_active_chatgpt_provider(self):
        record = {**chatgpt._token_fields(tokens()), "expires_at": time.time() + 3600,
                  "subject": "subject"}
        write_config({"accounts": {"client": record}}, chatgpt.SESSIONS)
        write_config({"provider": "chatgpt", "model": "model",
                      "chatgpt_account": "client"})
        with patch("xlcli.chatgpt._metadata_url", side_effect=ValueError):
            chatgpt.sign_out("client")
        self.assertNotIn("provider", read_config())
        self.assertEqual(chatgpt.accounts()["client"], {"subject": "subject"})

    def test_plan_inference_requires_completed_stream(self):
        write_config({"chatgpt_account": "client"})
        delta = "data: " + json.dumps({"type": "response.output_text.delta", "delta": "SELECT 1"})
        with patch("xlcli.chatgpt.access_token", return_value="access") as token, patch(
            "xlcli.chatgpt.httpx.stream"
        ) as stream:
            response = stream.return_value.__enter__.return_value
            response.iter_lines.return_value = [delta, 'data: {"type":"response.completed"}']
            self.assertEqual(chatgpt.complete_with_plan("model", "SQL only", "Question"), "SELECT 1")
            token.assert_called_once_with("client")
            payload = stream.call_args.kwargs["json"]
            self.assertFalse(payload["store"])
            self.assertTrue(payload["stream"])
            self.assertEqual(stream.call_args.args[1], chatgpt.RESOURCE + "/responses")
            response.iter_lines.return_value = [delta]
            with self.assertRaisesRegex(ValueError, "did not finish"):
                chatgpt.complete_with_plan("model", "SQL only", "Question")

    def test_sign_in_requires_plan_permission_before_saving(self):
        with patch("xlcli.chatgpt._browser_callback", return_value=(
            {"client_id": "client", "code": "code"}, "http://127.0.0.1:123/auth/callback"
        )), patch("xlcli.chatgpt._verify_identity", return_value={"sub": "subject"}), patch(
            "xlcli.chatgpt._json_request", return_value={**tokens(), "scope": "openid", "id_token": "id"}
        ):
            with self.assertRaisesRegex(ValueError, "did not grant plan usage"):
                chatgpt.sign_in(None, lambda msg: None)
        self.assertEqual(chatgpt.accounts(), {})
