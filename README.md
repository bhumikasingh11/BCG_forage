# 📊 Financial Chatbot

A rule-based chatbot that answers questions about **Apple, Microsoft and Tesla** financials, with both a command-line interface and a Streamlit web app. Every figure comes from a CSV file, and missing values are reported as unavailable, never estimated.

Built for the **BCG GenAI job simulation on Forage**, with AI assistance.

![Chat tab showing a balance sheet answer](screenshots/chat.png)

---

## Table of contents
- [Features](#features)
- [Screenshots](#screenshots)
- [Tech stack](#tech-stack)
- [Getting started](#getting-started)
- [Usage](#usage)
- [Supported metrics](#supported-metrics)
- [Dataset](#dataset)
- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Limitations](#limitations)
- [Future improvements](#future-improvements)

## Features
- **Preset and free-text questions**, including follow-ups such as "What about Tesla?"
- **Company comparisons and rankings**, such as "Which company has the highest leverage?"
- **Year-on-year (YoY) changes** where the dataset provides them
- **Structured answers:** takeaway, exact figures, notes, a chart idea and follow-up prompts
- **Grounded responses:** blank cells and missing years are clearly reported
- **Web app** with chat, data explorer, charts and CSV upload

## Screenshots

### Missing data is reported, not estimated
![Unavailable value answer](screenshots/unavailable.png)

### Data explorer
![Data explorer tab](screenshots/data_explorer.png)

### Charts
![Charts tab](screenshots/charts.png)

## Tech stack
| Tool | Used for |
|---|---|
| Python | Chatbot logic |
| pandas | Loading and cleaning data |
| Streamlit | Web interface |
| Matplotlib | Line and bar charts |

## Getting started

### Prerequisites
Python 3 with `pip`. Tested with Python 3.13.

### Installation
```bash
git clone https://github.com/bhumikasingh11/bcg-financial-chatbot.git
cd bcg-financial-chatbot
pip install -r requirements.txt
```

## Usage

### Command line
```bash
python chatbot.py
```
To use a different file with the same columns:
```bash
python chatbot.py path/to/data.csv
```
Type `help` to see the menu, or `quit` to exit.

### Web app
```bash
streamlit run app.py
```
Open the local address shown in the terminal (usually `http://localhost:8501`).

| Tab | What it does |
|---|---|
| Chat | Ask preset or free-text questions |
| Data Explorer | Filter by company and year, then download as CSV |
| Charts | Compare a metric across companies as a line or bar chart |

You can upload your own CSV from the sidebar.

### Preset questions
| No. | Question |
|---|---|
| 1 | What was each company's total revenue? |
| 2 | How has Microsoft's net income changed over the years? |
| 3 | Show Tesla's balance sheet |
| 4 | What is Apple's operating cash flow over the years? |
| 5 | Compare net margin for all companies |
| 6 | Which company has the highest leverage? |

### Example
```text
You: What was Apple's total revenue in 2025?

Bot:
TAKEAWAY: Apple's total revenue in FY2025 was $416,161M (YoY +6.43%).

Total revenue (USD millions)
  Apple FY2025: $416,161M (YoY +6.43%)
```

Questions outside the data are declined:
```text
You: What is Tesla's EPS?

Bot:
Unavailable: the dataset has nothing on eps, and I don't estimate or forecast.
```

## Supported metrics
| Metric | Definition | Example question |
|---|---|---|
| Total revenue | Reported value | "Tesla revenue 2024" |
| Net income | Reported value | "Microsoft net income trend" |
| Total assets | Reported value | "Apple total assets 2025" |
| Total liabilities | Reported value | "MSFT liabilities" |
| Operating cash flow | Reported value | "Apple cash flow over the years" |
| Implied equity | Assets − liabilities | "Tesla equity" |
| Net margin | Net income ÷ revenue | "Compare net margin" |
| Operating cash flow margin | Operating cash flow ÷ revenue | "Tesla cash flow margin" |
| Liabilities-to-assets | Liabilities ÷ assets | "Who has the highest leverage?" |
| Return on assets | Net income ÷ year-end assets | "Apple ROA" |

Ratios are stored as columns in the CSV. The chatbot reads them rather than recalculating them.

## Dataset
`financials_cleaned.csv` has one row per company per fiscal year.

| Company | Years covered | Gaps |
|---|---|---|
| Apple | FY2024–FY2026 | No balance sheet data for FY2024 |
| Microsoft | FY2024–FY2026 | No balance sheet or operating cash flow data for FY2024 |
| Tesla | FY2023–FY2025 | No balance sheet data for FY2023 |

Ratios and YoY values that depend on missing data are also blank. Figures are assumed to be in **USD millions**.

## How it works
1. **Load:** pandas reads the CSV, standardises company names and converts blank or non-numeric values to `NaN`.
2. **Parse:** keyword and pattern rules pick out companies, metrics and years.
3. **Remember:** the last company, metric and year are kept for follow-up questions.
4. **Look up:** values are read directly from the matching rows.
5. **Respond:** the answer is formatted with a takeaway, figures, notes and suggestions.

The chatbot does **not** use a language model or an external API.

## Project structure
```text
bcg-financial-chatbot/
├── chatbot.py               # Chatbot logic and command line
├── app.py                   # Streamlit web app
├── financials_cleaned.csv   # Dataset
├── requirements.txt         # Dependencies
├── screenshots/             # README images
├── .gitignore
└── README.md
```

## Limitations
- Keyword matching only, so typos and complex phrasing may fail.
- Fiscal year-ends differ between companies, so comparisons are not for identical periods.
- Growth rankings compare one year's change, not multi-year growth.
- Total liabilities is not the same as debt.
- Figures have not been checked against the company filings.
- This is a learning project, not financial advice.

## Future improvements
- Fill data gaps from official filings and record the sources
- Handle typos with fuzzy matching
- Add automated tests
- Add more companies and metrics
