"""Convert a natural language question into SQL using the selected provider."""

from .providers import complete, resolve_provider


def build_schema_description(df) -> str:
    """Build a schema from column names and types without sending cell values."""
    lines = ["Table name: df", "Columns:"]
    for column, dtype in df.dtypes.items():
        lines.append(f"  {column!r} ({dtype})")
    return "\n".join(lines)


def natural_language_to_sql(question, df, api_key=None, *, provider=None, model=None):
    provider, model, key = resolve_provider(provider, model, api_key)
    system = (
        "Return only a SQLite SELECT statement without markdown or explanation. "
        "The table is named df. Quote column identifiers when needed."
    )
    prompt = f"Dataset schema:\n{build_schema_description(df)}\n\nQuestion: {question}"
    sql = complete(provider, model, key, system, prompt).strip()
    lines = sql.splitlines()
    if len(lines) >= 2 and lines[0].strip().lower() in ("```", "```sql") and lines[-1].strip() == "```":
        sql = "\n".join(lines[1:-1]).strip()

    if not sql or sql.split(None, 1)[0].lower() != "select":
        raise ValueError("The AI provider did not return a SQLite SELECT query.")
    return sql
