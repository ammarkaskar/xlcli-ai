"""CLI commands for selecting a model provider and managing ChatGPT accounts."""

import os

import click
from filelock import Timeout

from . import chatgpt
from .provider_config import config_lock, read_config, write_config
from .providers import PROVIDERS, complete, resolve_provider

PROVIDER_CHOICE = click.Choice(list(PROVIDERS), case_sensitive=False)


def _save(provider, model, account=None):
    with config_lock("provider.json"):
        config = read_config()
        config.update(provider=provider, model=model)
        if account:
            config["chatgpt_account"] = account
        write_config(config)


@click.group("provider")
def provider_cli():
    """Choose an AI provider and manage your connection."""


@provider_cli.command("list")
def list_providers():
    """List providers and the selected default."""
    try:
        active = os.getenv("XLCLI_PROVIDER") or read_config().get("provider")
    except ValueError as exc:
        raise click.ClickException(str(exc)) from None
    for name, (label, key, _) in PROVIDERS.items():
        details = f" [{key}]" if key else ""
        selected = " (selected)" if active == name else ""
        click.echo(f"{name:8} {label}{details}{selected}")


@provider_cli.command()
@click.argument("provider", type=PROVIDER_CHOICE, required=False)
@click.option("--model", help="Model name for this provider.")
@click.option("--account", help="Reconnect an existing ChatGPT account by its ID.")
def setup(provider, model, account):
    """Connect a provider and save it as the default for ask and chat."""
    if not provider:
        for name, (label, _, _) in PROVIDERS.items():
            click.echo(f"  {name}: {label}")
        provider = click.prompt("AI provider", type=PROVIDER_CHOICE)
    label, key, default_model = PROVIDERS[provider]
    if account and provider != "chatgpt":
        raise click.UsageError("--account applies to ChatGPT only.")
    try:
        if provider == "chatgpt":
            click.echo("Continue with ChatGPT to use eligible model access from your ChatGPT plan.")
            account = chatgpt.sign_in(account, click.echo)
            model = _choose_chatgpt_model(account, model)
        else:
            model = model or click.prompt("Model", default=default_model or None)
            if key and not os.getenv(key):
                raise click.ClickException(
                    f"Set {key} in your environment before selecting {label}."
                )
            if provider == "ollama":
                click.echo(f"Start Ollama locally and install the model with 'ollama pull {model}'.")
        if not model.strip():
            raise click.UsageError("Model cannot be empty.")
        _save(provider, model.strip(), account)
    except (ValueError, OSError, Timeout) as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(f"Selected {label} with model {model.strip()}.")


@provider_cli.command("test")
def test_connection():
    """Send a small request to the selected provider to verify connectivity."""
    try:
        provider, model, key = resolve_provider()
        response = complete(
            provider,
            model,
            key,
            "Reply exactly with: XLCLI connection successful",
            "Connection test. Reply exactly with: XLCLI connection successful",
        )
    except (ValueError, OSError, Timeout) as exc:
        raise click.ClickException(str(exc)) from None
    if not response.strip():
        raise click.ClickException("The provider returned an empty response.")
    click.echo(f"Connection to {PROVIDERS[provider][0]} succeeded ({model}).")


def _choose_chatgpt_model(account, model):
    choices = chatgpt.list_models(account)
    if model:
        if model not in {slug for slug, _ in choices}:
            raise click.UsageError("That model is unavailable on this ChatGPT plan.")
        return model
    for index, (slug, name) in enumerate(choices, 1):
        click.echo(f"{index}. {name} ({slug})")
    choice = click.prompt("Model number", type=click.IntRange(1, len(choices)), default=1)
    return choices[choice - 1][0]


@provider_cli.command("accounts")
def list_accounts():
    """Show saved ChatGPT accounts and their IDs."""
    try:
        config = read_config()
        records = chatgpt.accounts()
    except ValueError as exc:
        raise click.ClickException(str(exc)) from None
    if not records:
        click.echo("No saved ChatGPT accounts.")
    for account, record in records.items():
        status = "connected" if record.get("refresh_token") else "signed out"
        if config.get("chatgpt_account") == account:
            status += ", selected"
        click.echo(f"{account}  {record.get('email') or 'ChatGPT account'} ({status})")


@provider_cli.command("switch")
@click.argument("account")
@click.option("--model", help="Model available to this ChatGPT account.")
def switch_account(account, model):
    """Switch to an already connected ChatGPT account."""
    try:
        model = _choose_chatgpt_model(account, model)
        _save("chatgpt", model, account)
    except (ValueError, OSError, Timeout) as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(f"Selected ChatGPT with model {model}.")


@provider_cli.command("logout")
@click.argument("account", required=False)
def logout(account):
    """Disconnect a saved ChatGPT session."""
    try:
        revoked = chatgpt.sign_out(account or read_config().get("chatgpt_account"))
    except (ValueError, OSError, Timeout) as exc:
        raise click.ClickException(str(exc)) from None
    if revoked:
        click.echo("Signed out of ChatGPT.")
    else:
        click.echo("Removed the local session. Remote revocation could not be confirmed. "
                   "You can disconnect XLCLI in ChatGPT settings.")


def provider_options(command):
    command = click.option("--api-key", hidden=True)(command)
    command = click.option("--model", help="Override the selected model.")(command)
    return click.option("--provider", type=PROVIDER_CHOICE, help="Override the default AI provider.")(command)
