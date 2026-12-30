# Financial chatbot

A rule-based chatbot that answers questions about Apple, Microsoft and Tesla financials from a CSV file, with command-line and Streamlit interfaces. Built for the BCG GenAI job simulation on Forage, with AI assistance.

![Web app showing a balance sheet answer](screenshots/chat.png)

## Screenshots
**Unavailable data is reported, not estimated**
![Unavailable value answer](screenshots/unavailable.png)

**Data explorer**
![Data explorer tab](screenshots/data_explorer.png)

**Charts**
![Charts tab](screenshots/charts.png)

## Features
- Revenue, net income, assets, liabilities, equity, operating cash flow, margins, leverage and return on assets
- Preset and free-text questions, with follow-ups such as "What about Tesla?"
- Company comparisons and year-on-year changes
- Data explorer with CSV download, and line or bar charts

## Quick start
Python 3.10 or later.
```
git clone <this repository's URL>
cd <repository folder>
pip install -r requirements.txt
python chatbot.py          # command line
streamlit run app.py       # web app
```

## Example
```
You: What was Apple's total revenue in 2025?

Bot:
TAKEAWAY: Apple's total revenue in FY2025 was $416,161M (YoY +6.43%).
```

## How it works
pandas loads and cleans the CSV. Keyword rules match each question to companies, metrics and years, and the bot remembers the last question for follow-ups. It uses no language model.

## Data grounding
- Every figure is read from a CSV cell.
- Blank cells and missing years are reported as unavailable, never estimated.
- Questions the data can't answer (EPS, forecasts, other companies) are declined.

## Limitations
- Keyword matching only, so typos and complex phrasing may fail.
- Figures are assumed to be USD millions, as the CSV has no unit column.
- Fiscal year-ends differ between companies, and Tesla's data stops at FY2025.
- Growth rankings compare one year's change, not multi-year growth.
- Figures have not been checked against company filings.

## Files
| File | Purpose |
|---|---|
| `chatbot.py` | Chatbot logic and command line |
| `app.py` | Streamlit web app |
| `financials_cleaned.csv` | Data |
