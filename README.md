# XLcli-ai — Natural Language Excel Query CLI

![XLcli demo](docs/demo.gif)

[![PyPI version](https://img.shields.io/pypi/v/xlcli-ai.svg)](https://pypi.org/project/xlcli-ai/)
[![License](https://img.shields.io/github/license/ammarkaskar/xlcli-ai)](LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/ammarkaskar/xlcli-ai?style=social)](https://github.com/ammarkaskar/xlcli-ai)
![CLI](https://img.shields.io/badge/interface-CLI-blue)

Query Excel spreadsheets using **plain English directly from your terminal**.

XLcli converts natural language questions into SQL queries and runs them on your Excel file.

Connect your own AI provider or use a local Ollama model.

---

# ✨ Features

• Query Excel files using natural language
• AI converts questions → SQL automatically
• Interactive chat mode for exploring data
• Dataset insights and statistics
• Clean spreadsheet data with the `clean` command
• Clean terminal tables using `tabulate`
• Works locally with your Excel files

---

# 📦 Installation

Install from PyPI:

```
pip install xlcli-ai
```

---

# 🚀 Quick Start

Choose your AI provider, then ask a question about your Excel file:

```bash
xlcli provider setup
xlcli ask sales.xlsx "highest sales"
```

Save query results as a separate CSV or Excel file with `--output`:

```bash
xlcli ask sales.xlsx "highest sales" --output top-sales.csv
```

Formula-like text returned by a query is escaped in exported CSV and Excel files so spreadsheet applications treat it as text.

| Provider | How to connect |
| --- | --- |
| ChatGPT plan | Run `xlcli provider setup chatgpt` and continue with ChatGPT in your browser. Select a model available to your account. |
| OpenAI API | Set `OPENAI_API_KEY`, then run `xlcli provider setup openai`. API usage is separate from ChatGPT plan usage. |
| Claude | Set `ANTHROPIC_API_KEY`, then run `xlcli provider setup claude --model YOUR_MODEL`. Use a Claude Console API key. |
| Gemini | Set `GEMINI_API_KEY`, then run `xlcli provider setup gemini --model YOUR_MODEL`. Use a Google AI Studio API key, which can include free tier access where available. |
| Groq | Set `GROQ_API_KEY`, then run `xlcli provider setup groq`. Free usage depends on your account and model limits. |
| Ollama | Start Ollama locally, download a model, then run `xlcli provider setup ollama --model qwen2.5:7b`. No key is required. |

Claude and Gemini consumer subscriptions do not provide third party sign in for XLCLI.
ChatGPT plan sign in requires a local browser and an eligible account. See
[OpenAI plan usage](https://developers.openai.com/siwc/token-sharing-open-source),
[Anthropic authentication rules](https://code.claude.com/docs/en/legal-and-compliance),
and [Gemini authentication guidance](https://geminicli.com/docs/faq/#why-cant-i-use-third-party-software-like-claude-code-openclaw-or-opencode-with-gemini-cli).

`xlcli provider list` shows available providers. Use `--provider` and `--model`
with `ask` or `chat` for a single run, or set `XLCLI_PROVIDER` and `XLCLI_MODEL`
for scripts. An existing `GROQ_API_KEY` still works when no provider is selected.
Run `xlcli provider test` to verify the selected model responds. It sends a short
test prompt to that provider and may use account quota; it does not send workbook
data.

For ChatGPT, `xlcli provider accounts` lists saved account IDs.
`xlcli provider switch ACCOUNT_ID` selects a saved connection, and
`xlcli provider logout` disconnects the selected account. Use
`xlcli provider setup chatgpt --account ACCOUNT_ID` to reconnect it.
Preferences and ChatGPT sessions are saved in the local XLCLI user settings directory.
API keys are read from the environment and are never saved by XLCLI.

Cloud providers receive your question and the column names and types they need to
generate SQL. XLCLI does not send worksheet cell samples. SQL runs on your machine.
Use a locally installed Ollama model to keep inference local. The `view`, `insights`,
`edit`, and `clean` commands do not require an AI provider.

Ask a question:

```
xlcli ask sales.xlsx "highest sales"
```

Start interactive chat mode:

```
xlcli chat sales.xlsx
```

View dataset insights:

```
xlcli insights sales.xlsx
```

Insights include missing cell counts and percentages for each affected column.

View the spreadsheet:

```
xlcli view sales.xlsx
```

Limit a large terminal preview with `--limit`:

```bash
xlcli view sales.xlsx --limit 20
```

Clean whitespace in a worksheet and save a separate cleaned workbook:

```bash
xlcli clean sales.xlsx
```

Choose a worksheet by its zero-based index or name, and opt into removing
duplicate rows, removing rows with missing values, or filling missing cells:

```bash
xlcli clean sales.xlsx --sheet 1 --drop-duplicates
xlcli clean sales.xlsx --sheet "Sales 2025" --drop-missing
xlcli clean sales.xlsx --fill-missing "Unknown" --output sales-ready.xlsx
```

For a worksheet whose name is only digits, prefix its name with `name:` so it is
not read as a zero-based worksheet index. For example, use `--sheet name:2024`.

Use `--drop-missing` or `--fill-missing` for a worksheet, but not both together.

The selected worksheet is cleaned while the other worksheets' data is copied
to the output workbook. The source file is left unchanged. By default, output
is written beside it with a `_cleaned.xlsx` suffix.

---

# 💻 Example

### Ask a question

```
xlcli ask sales.xlsx "highest sales"
```

Output:

```
Generated SQL:
SELECT Name, Sales FROM df ORDER BY Sales DESC LIMIT 1

Result:

┌────────┬───────┐
│ Name   │ Sales │
├────────┼───────┤
│ Ammar  │ 523   │
└────────┴───────┘
```

---

# 💬 Chat Mode

```
xlcli chat sales.xlsx
```

Example:

```
> name and department

Alice   Sales
Bob     Engineering
Carol   Sales
David   Marketing
...
```

Type `exit` to quit chat mode.

---

# 📊 Dataset Insights

```
xlcli insights sales.xlsx
```

Example output:

```
Sales:
Highest : 523 (Ammar)
Average : 315.73
Lowest  : 95 (Eve)
```

Includes:

• column statistics
• department distribution
• region distribution

---

# 🧠 How It Works

1. Load Excel file with **pandas**
2. Ask the selected provider to generate SQL from your question and the worksheet schema
3. Execute SQL query on the dataframe
4. Display results in terminal tables

---

# 🛠 Project Structure

```
xlcli-ai
│
├── xlcli
│   ├── __init__.py
│   ├── main.py
│   ├── cli.py
│   ├── ai_query.py
│   ├── providers.py
│   ├── query_engine.py
│   └── data_cleaning.py
│
├── pyproject.toml
├── README.md
├── requirements.txt
└── sales.xlsx
```

---

# 📈 Roadmap

* [x] Data cleaning command
* [ ] Chart generation
* [ ] Multiple sheet support
* [ ] Streaming query results

---

# 🤝 Contributing

Pull requests are welcome.

Steps:

1. Fork the repository
2. Create a feature branch
3. Submit a pull request

---

# 📜 License

MIT License

---

# 👨‍💻 Author

**Ammar Kaskar**

GitHub:
https://github.com/ammarkaskar

---

⭐ If you like this project, consider giving it a star!
