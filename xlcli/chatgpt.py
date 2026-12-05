"""Official Sign in with ChatGPT flow for locally hosted open source clients."""

import base64
import hashlib
import json
import secrets
import time
import uuid
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
import jwt

from .provider_config import config_lock, read_config, write_config

ISSUER = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
TOKEN = ISSUER + "/api/accounts/oauth/token"
DISCOVERY = ISSUER + "/.well-known/openid-configuration"
SCOPE = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
SESSIONS = "chatgpt.json"
CALLBACK_PATH = "/auth/callback"


def _json_request(method, url, **kwargs):
    try:
        response = httpx.request(method, url, timeout=20, **kwargs)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError
        return data
    except httpx.HTTPStatusError as exc:
        raise ValueError(f"ChatGPT request returned HTTP {exc.response.status_code}.") from None
    except (ValueError, httpx.RequestError):
        raise ValueError("Could not read the response from ChatGPT.") from None


def _metadata_url(field):
    url = _json_request("GET", DISCOVERY).get(field, "")
    if not isinstance(url, str) or not url.startswith(ISSUER + "/"):
        raise ValueError("ChatGPT returned invalid sign in metadata.")
    return url


def _verify_identity(id_token, client_id, nonce):
    try:
        header = jwt.get_unverified_header(id_token)
        keys = _json_request("GET", _metadata_url("jwks_uri"))["keys"]
        matching = [key for key in keys if key.get("kid") == header.get("kid")]
        if len(matching) != 1 or header.get("alg") != "RS256":
            raise ValueError
        claims = jwt.decode(
            id_token, jwt.PyJWK(matching[0], algorithm="RS256").key,
            algorithms=["RS256"], audience=client_id, issuer=ISSUER,
            options={"require": ["exp", "iat", "sub", "nonce"]},
        )
        if claims["nonce"] != nonce or claims.get("azp", client_id) != client_id:
            raise ValueError
        return claims
    except (jwt.PyJWTError, ValueError, KeyError, TypeError):
        raise ValueError("Could not verify the ChatGPT account identity.") from None


def _token_fields(data, previous=None):
    previous = previous or {}
    try:
        scopes = data.get("scope", previous.get("scope", "")).split()
        if not {"chatgpt.tokens.use.direct", "resource.invoke"}.issubset(scopes):
            raise ValueError("The ChatGPT account did not grant plan usage.")
        expires = int(data["expires_in"])
        access = data["access_token"]
        refresh = data["refresh_token"]
        if expires <= 0 or not all(isinstance(t, str) and t for t in (access, refresh)):
            raise TypeError
        return {
            "access_token": access,
            "refresh_token": refresh,
            "scope": " ".join(scopes),
            "expires_at": time.time() + expires,
            "earliest_refresh_at": data.get("earliest_refresh_at"),
        }
    except (KeyError, TypeError, AttributeError):
        raise ValueError("ChatGPT did not return a renewable session.") from None


def _browser_callback(params, announce):
    result = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # Callback URLs contain authorization codes.

        def do_GET(self):
            url = urlsplit(self.path)
            values = parse_qs(url.query)
            state = values.get("state", [])
            if url.path != CALLBACK_PATH or state != [params["state"]]:
                self.send_error(400, "Invalid sign in callback")
                return
            result.update({key: values[key][0] for key in ("error", "code", "client_id")
                           if len(values.get(key, [])) == 1})
            result["received"] = True
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b"Return to XLCLI to finish connecting your account.")

    class CallbackServer(HTTPServer):
        def get_request(self):
            connection, address = super().get_request()
            connection.settimeout(2)
            return connection, address

    with CallbackServer(("127.0.0.1", 0), Callback) as server:
        redirect = f"http://127.0.0.1:{server.server_port}{CALLBACK_PATH}"
        url = ISSUER + "/api/accounts/authorize?" + urlencode({**params, "redirect_uri": redirect})
        if not webbrowser.open(url):
            # Reauthorization URLs may contain an ID token hint.
            raise ValueError("Could not open a browser. Run setup from a local desktop session.")
        announce("Complete sign in in your browser to use your ChatGPT plan.")
        deadline = time.monotonic() + 180
        while not result and time.monotonic() < deadline:
            server.timeout = min(1, max(0, deadline - time.monotonic()))
            server.handle_request()
    if result.get("error") or not result.get("code"):
        raise ValueError("ChatGPT sign in was declined, incomplete, or timed out.")
    return result, redirect


def sign_in(account, announce):
    with config_lock(SESSIONS):
        state = read_config(SESSIONS)
        if not state.get("host_id"):
            state["host_id"] = "urn:uuid:" + str(uuid.uuid4())
            write_config(state, SESSIONS)
        saved = state.get("accounts", {}).get(account) if account else None
        if account and saved is None:
            raise ValueError("Unknown ChatGPT account. See 'xlcli provider accounts'.")
        host_id = state["host_id"]

    verifier = secrets.token_urlsafe(48)
    nonce = secrets.token_urlsafe(24)
    params = {
        "client_id": account or "dynamic_agent_client",
        "ext_agent_host_id": host_id,
        "response_type": "code", "scope": SCOPE, "resource": RESOURCE,
        "state": secrets.token_urlsafe(24), "nonce": nonce,
        "code_challenge_method": "S256",
        "code_challenge": base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode()).digest()
        ).decode().rstrip("="),
    }
    if saved:
        if saved.get("id_token"):
            params["id_token_hint"] = saved["id_token"]
        elif saved.get("email"):
            params["login_hint"] = saved["email"]
    else:
        params["agent_name_hint"] = "XLCLI"

    callback, redirect = _browser_callback(params, announce)
    client_id = callback.get("client_id") or account
    if not client_id or client_id == "dynamic_agent_client" or (account and client_id != account):
        raise ValueError("ChatGPT returned an unexpected client registration.")
    data = _json_request("POST", TOKEN, data={
        "grant_type": "authorization_code", "client_id": client_id, "code": callback["code"],
        "redirect_uri": redirect, "code_verifier": verifier, "resource": RESOURCE,
    })
    identity = _verify_identity(data.get("id_token", ""), client_id, nonce)
    if saved and identity["sub"] != saved["subject"]:
        raise ValueError("Signed in to a different ChatGPT account. Use setup without --account.")
    record = {**_token_fields(data), "subject": identity["sub"], "email": identity.get("email"),
              "id_token": data["id_token"]}
    with config_lock(SESSIONS):
        state = read_config(SESSIONS)
        accounts = state.setdefault("accounts", {})
        if accounts.get(client_id) != saved:
            raise ValueError("This ChatGPT account changed during sign in. Try again.")
        accounts[client_id] = record
        write_config(state, SESSIONS)
    return client_id


def accounts():
    return read_config(SESSIONS).get("accounts", {})


def access_token(account):
    with config_lock(SESSIONS):
        state = read_config(SESSIONS)
        record = state.get("accounts", {}).get(account, {})
        if not record.get("refresh_token"):
            raise ValueError("Connect ChatGPT with 'xlcli provider setup chatgpt'.")
        now = time.time()
        if record["expires_at"] > now + 60:
            return record["access_token"]
        earliest = record.get("earliest_refresh_at")
        if isinstance(earliest, str):
            try:
                earliest = datetime.fromisoformat(earliest.replace("Z", "+00:00"))
                earliest = earliest.astimezone(timezone.utc).timestamp()
            except ValueError:
                earliest = None
        if isinstance(earliest, (int, float)) and earliest > now:
            if record["expires_at"] > now:
                return record["access_token"]
            raise ValueError("ChatGPT cannot renew this session yet. Reconnect with provider setup.")
        try:
            data = _json_request("POST", TOKEN, data={
                "grant_type": "refresh_token", "client_id": account,
                "refresh_token": record["refresh_token"], "resource": RESOURCE,
            })
            record.update(_token_fields(data, record))
        except ValueError:
            raise ValueError("Could not renew ChatGPT. Run 'xlcli provider setup chatgpt --account "
                             + account + "' to reconnect.") from None
        write_config(state, SESSIONS)
        return record["access_token"]


def sign_out(account):
    with config_lock(SESSIONS):
        state = read_config(SESSIONS)
        record = state.get("accounts", {}).get(account, {})
        if not record.get("refresh_token"):
            raise ValueError("No connected ChatGPT session for that account.")
        revoked = False
        try:
            response = httpx.post(_metadata_url("revocation_endpoint"), timeout=20, data={
                "token": record["refresh_token"], "token_type_hint": "refresh_token",
                "client_id": account,
            })
            response.raise_for_status()
            revoked = True
        except (httpx.HTTPError, ValueError):
            pass
        state["accounts"][account] = {
            key: record[key] for key in ("email", "subject") if key in record
        }
        write_config(state, SESSIONS)
    with config_lock("provider.json"):
        settings = read_config()
        if settings.get("provider") == "chatgpt" and settings.get("chatgpt_account") == account:
            settings.pop("provider", None)
            settings.pop("model", None)
            settings.pop("chatgpt_account", None)
            write_config(settings)
    return revoked


def list_models(account):
    token = access_token(account)
    data = _json_request("GET", RESOURCE + "/models", headers={"Authorization": f"Bearer {token}"})
    models = [(model["slug"], model.get("display_name") or model["slug"])
              for model in data.get("models", []) if model.get("visibility") == "list"]
    if not models:
        raise ValueError("No models are available on this ChatGPT plan.")
    return models


def complete_with_plan(model, system, prompt):
    account = read_config().get("chatgpt_account")
    token = access_token(account)
    parts = []
    with httpx.stream(
        "POST", RESOURCE + "/responses", headers={"Authorization": f"Bearer {token}"},
        json={"model": model, "store": False, "stream": True, "input": [
            {"role": "developer", "content": system}, {"role": "user", "content": prompt},
        ]}, timeout=120,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data: "):
                continue
            try:
                event = json.loads(line[6:])
            except ValueError:
                continue
            kind = event.get("type")
            if kind == "response.output_text.delta":
                parts.append(event["delta"])
            elif kind == "response.completed":
                output = "".join(parts)
                if output.strip():
                    return output
                raise ValueError("ChatGPT returned no SQL. Try rephrasing your question.")
            elif kind in {"response.failed", "response.incomplete", "error"}:
                break
    raise ValueError("ChatGPT did not finish generating SQL. Try again or choose another model.")
