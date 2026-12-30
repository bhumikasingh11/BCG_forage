#!/usr/bin/env python3
"""Rule-based financial chatbot for financials_cleaned.csv (BCG GenAI, Task 2).

Every figure comes straight from a CSV cell. Blank cells are reported as
unavailable; nothing is estimated, filled or extrapolated.

Usage: python chatbot.py [path/to/financials_cleaned.csv]
"""
import re
import sys
from pathlib import Path

import pandas as pd

UNIT_NOTE = "USD figures are assumed to be in millions (the CSV has no unit column)."

# key: (column, label, kind, yoy column)
METRICS = {
    "revenue": ("total_revenue", "total revenue", "usd", "total_revenue_yoy_pct"),
    "net_income": ("net_income", "net income", "usd", "net_income_yoy_pct"),
    "assets": ("total_assets", "total assets", "usd", "total_assets_yoy_pct"),
    "liabilities": ("total_liabilities", "total liabilities", "usd", "total_liabilities_yoy_pct"),
    "equity": ("implied_equity", "implied equity", "usd", None),
    "ocf": ("cash_flow_from_operating_activities", "operating cash flow", "usd",
            "cash_flow_from_operating_activities_yoy_pct"),
    "net_margin": ("net_margin_pct", "net margin", "pct", None),
    "ocf_margin": ("ocf_margin_pct", "operating cash flow margin", "pct", None),
    "leverage": ("liabilities_to_assets_pct", "liabilities-to-assets ratio", "pct", None),
    "roa": ("roa_pct", "return on assets", "pct", None),
}

# Checked in order, so longer phrases win (e.g. "net margin" before "margin").
METRIC_PATTERNS = [
    (r"liabilit(?:y|ies)[ -]to[ -]assets?(?: ratio)?|leverage(?: ratios?)?|debt ratio", ["leverage"]),
    (r"return on assets|\broa\b", ["roa"]),
    (r"(?:operating )?cash ?flow margin|\bocf margin", ["ocf_margin"]),
    (r"(?:net )?(?:profit|income) margin|net margin", ["net_margin"]),
    (r"\bmargins?\b", ["net_margin", "ocf_margin"]),
    (r"\bratios?\b", ["net_margin", "ocf_margin", "leverage", "roa"]),
    (r"(?:cash ?flows? (?:from )?)?operating activities|(?:operating )?cash ?flows?|\bocf\b", ["ocf"]),
    (r"balance sheet", ["assets", "liabilities", "equity"]),
    (r"(?:implied |shareholders'? |stockholders'? )?equity", ["equity"]),
    (r"net (?:income|profit|earnings)|\bprofits?\b|\bearnings\b", ["net_income"]),
    (r"(?:total )?(?:revenues?|sales|turnover)", ["revenue"]),
    (r"(?:total )?liabilit(?:y|ies)|\bdebt\b", ["liabilities"]),
    (r"(?:total )?assets?", ["assets"]),
    (r"overview|summary|summarise|summarize|financials|performance",
     ["revenue", "net_income", "assets", "liabilities", "equity", "ocf"]),
]

# Things people ask for that the CSV does not contain.
NOT_IN_DATA = (r"\beps\b|earnings per share|gross (?:margin|profit)|operating (?:margin|income|profit)|"
               r"ebitda|free cash ?flow|r&d|research|stock|share price|market cap|dividends?|"
               r"quarter(?:ly)?|\bq[1-4]\b|forecast|predict\w*|projection|next year")

ALIASES = {"apple": ["aapl"], "microsoft": ["msft"], "tesla": ["tsla"]}
OTHER_COMPANIES = r"\b(amazon|google|alphabet|meta|nvidia|netflix|ibm|intel|samsung|oracle)\b"

FILLER = set("""a about all am an and are as at be between both by can company companies compare
comparison could did do does each fiscal for from fy give had has have how i in is it its last
latest list many me more most much of on or over please recent s show tell than that the their
them there these this those time to total trend trends versus vs was were what when which who
whose will with would year years you yoy change changed changes growth grow grew increase
increased decrease decreased highest lowest largest smallest biggest best worst higher lower
bigger smaller rank ranking history historical every much least""".split())

CANNED = {
    "1": "What was each company's total revenue?",
    "2": "How has Microsoft's net income changed over the years?",
    "3": "Show Tesla's balance sheet",
    "4": "What is Apple's operating cash flow over the years?",
    "5": "Compare net margin for all companies",
    "6": "Which company has the highest leverage?",
}

CHARTS = {
    "revenue": "a grouped bar chart of revenue by company and year",
    "net_income": "net income bars with a YoY % line",
    "assets": "stacked bars splitting assets into liabilities and equity",
    "liabilities": "stacked bars splitting assets into liabilities and equity",
    "equity": "stacked bars splitting assets into liabilities and equity",
    "ocf": "operating cash flow bars next to net income bars",
    "net_margin": "a line chart of net margin by year",
    "ocf_margin": "a line chart of cash flow margin by year",
    "leverage": "a bar chart of liabilities-to-assets by company",
    "roa": "a bar chart of return on assets by company",
}

RELATED = {
    "revenue": "net margin", "net_income": "operating cash flow", "assets": "return on assets",
    "liabilities": "leverage", "equity": "leverage", "ocf": "operating cash flow margin",
    "net_margin": "revenue", "ocf_margin": "net margin", "leverage": "balance sheet",
    "roa": "net income",
}


def load_data(path):
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip().str.lower()
    needed = {"company", "year"} | {m[0] for m in METRICS.values()} | {m[3] for m in METRICS.values() if m[3]}
    missing = needed - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {', '.join(sorted(missing))}")
    df = df.dropna(subset=["company"]).copy()
    df["company"] = df["company"].astype(str).str.strip().str.lower()
    df = df[df["company"] != ""]
    for col in df.columns.drop("company"):
        text = df[col].astype(str).str.replace(",", "", regex=False).str.strip()
        df[col] = pd.to_numeric(text, errors="coerce")  # anything non-numeric -> NaN
    df = df.dropna(subset=["year"]).astype({"year": int})
    if df.empty:
        raise ValueError("no data rows")
    if df.duplicated(["company", "year"]).any():
        raise ValueError("duplicate company/year rows")
    return df.set_index(["company", "year"]).sort_index()


def fmt(value, kind):
    if kind == "pct":
        return f"{value:.2f}%"
    return f"{'-' if value < 0 else ''}${abs(value):,.0f}M"


class FinancialChatbot:
    def __init__(self, df):
        self.df = df
        self.companies = sorted(df.index.get_level_values("company").unique())
        self.last_companies, self.last_metrics, self.last_years = [], [], []

    # ---------- data access ----------
    def years_for(self, company):
        """Years on file for a company; empty if the company is not loaded."""
        return sorted(int(y) for c, y in self.df.index if c == company)

    def value(self, company, year, column):
        """Return the cell, or None if the row or value is absent."""
        if (company, year) not in self.df.index:
            return None
        cell = self.df.at[(company, year), column]
        return None if pd.isna(cell) else float(cell)

    # ---------- understanding the question ----------
    def parse(self, message):
        text = message.lower().replace("’", "'")
        text = re.sub(r"'s\b", "", text)
        text = re.sub(r"\bfy ?'?(\d{2})\b", r"20\1", text)

        years = [int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", text)]
        span = re.search(r"\b((?:19|20)\d{2})\s*(?:-|–|to|through)\s*((?:19|20)\d{2})\b", text)
        if span:
            start, end = sorted(map(int, span.groups()))
            if end - start <= 20:
                years = list(range(start, end + 1))
        text = re.sub(r"\b(?:19|20)\d{2}\b", " ", text)

        unsupported = [m.group() for m in re.finditer(NOT_IN_DATA, text)]
        text = re.sub(NOT_IN_DATA, " ", text)
        others = re.findall(OTHER_COMPANIES, text)
        text = re.sub(OTHER_COMPANIES, " ", text)

        # Familiar companies that the loaded file lacks are reported, not looked up.
        for name, aliases in ALIASES.items():
            if name not in self.companies:
                pattern = r"\b(?:" + "|".join([name] + aliases) + r")\b"
                if re.search(pattern, text):
                    others.append(name)
                    text = re.sub(pattern, " ", text)

        companies = []
        for name in self.companies:
            pattern = r"\b(?:" + "|".join(map(re.escape, [name] + ALIASES.get(name, []))) + r")\b"
            if re.search(pattern, text):
                companies.append(name)
                text = re.sub(pattern, " ", text)

        metrics = []
        for pattern, keys in METRIC_PATTERNS:
            if re.search(pattern, text):
                metrics += [k for k in keys if k not in metrics]
                text = re.sub(pattern, " ", text)

        unknown = [w for w in re.findall(r"[a-z]+", text) if w not in FILLER]
        return companies, metrics, sorted(set(years)), unsupported, others, unknown

    # ---------- answering ----------
    def reply(self, message):
        message = CANNED.get(message.strip(), message)
        low = message.lower().strip()
        if low in ("help", "menu", "hi", "hello", ""):
            return self.help()

        companies, metrics, years, unsupported, others, unknown = self.parse(message)
        if unsupported:
            return (f"Unavailable: the dataset has nothing on {', '.join(unsupported)}, "
                    "and I don't estimate or forecast.\nType 'help' to see what I can answer.")
        if others:
            return (f"Unavailable: {', '.join(o.title() for o in others)} is not in the dataset. "
                    f"I only have {', '.join(c.title() for c in self.companies)}.")

        every = re.search(r"\b(all|each|which|who|companies)\b", low)
        compare = re.search(r"\b(compare|comparison|vs|versus)\b", low)
        rank = re.search(r"\b(highest|largest|biggest|most|higher|bigger|best|"
                         r"lowest|smallest|least|lower|smaller|worst)\b", low)
        history = re.search(r"\b(trends?|history|historical|over time|over the years|all years|every year)\b", low)
        change = re.search(r"\b(yoy|change[sd]?|growth|grow|grew|increased?|decreased?)\b", low)

        # Don't silently answer about the previous company if the question has unrecognised words.
        understood = companies or metrics or years or history or change or compare or rank
        if not understood or (unknown and not companies and not (metrics and every)):
            return (f"Sorry, I didn't understand {', '.join(repr(w) for w in unknown) or 'that'}.\n"
                    "Try 'Tesla net income 2025' or 'compare revenue', or type 'help'.")

        if not companies:
            companies = self.companies if (every or rank or compare) else self.last_companies
        elif compare and len(companies) == 1:
            companies = self.companies
        if not metrics:
            metrics = self.last_metrics or (["revenue", "net_income"] if companies else [])
        if not companies:
            return f"Which company? I have {', '.join(c.title() for c in self.companies)}."
        if not metrics:
            return "Which metric? Type 'help' for the list."

        growth_rank = bool(rank and change and len(companies) > 1)
        if history or (change and not years and not growth_rank):
            years, history = [], True  # each company's own years
        elif not years and not re.search(r"\b(latest|recent)\b", low):
            # carry the year over only for a follow-up that omits the metric
            if not self.parse(message)[1]:
                years = self.last_years
        self.last_companies, self.last_metrics, self.last_years = companies, metrics, years

        notes = []
        if unknown:
            notes.append(f"I ignored: {', '.join(unknown)}.")
        if "debt" in low and "debt ratio" not in low:
            notes.append("The dataset has no debt figure; total liabilities is shown and is broader than debt.")
        if not years and not history and len(companies) > 1:
            common = set.intersection(*(set(self.years_for(c)) for c in companies))
            if common:
                years = [max(common)]
                notes.append(f"Compared on FY{years[0]}, the latest year all these companies have.")
        return self.format(companies, metrics, years, rank, notes, history, growth_rank)

    def format(self, companies, metrics, years, rank, notes, history, growth_rank):
        lines, takeaways, gaps = [], [], 0
        for key in metrics:
            column, label, kind, yoy_col = METRICS[key]
            lines.append(f"\n{label.capitalize()}" + (" (USD millions)" if kind == "usd" else ""))
            found = {}
            for company in companies:
                own = self.years_for(company)
                for year in own if history else years or [max(own)]:
                    value = self.value(company, year, column)
                    name = f"{company.title()} FY{year}"
                    if value is None:
                        gaps += 1
                        why = "" if (company, year) in self.df.index else " (no row for that year)"
                        lines.append(f"  {name}: unavailable in the dataset{why}")
                        continue
                    text = fmt(value, kind)
                    if yoy_col:
                        yoy = self.value(company, year, yoy_col)
                        text += " (YoY unavailable)" if yoy is None else f" (YoY {yoy:+.2f}%)"
                    found[(company, year)] = (value, text)
                    lines.append(f"  {name}: {text}")
            if growth_rank and yoy_col and not history:
                takeaways.append(self.growth_takeaway(found, label, yoy_col, rank))
            else:
                takeaways.append(self.takeaway(companies, years, label, found, rank))

        first = metrics[0]
        out = ["TAKEAWAY: " + takeaways[0]] + ["          " + t for t in takeaways[1:]] + lines
        if gaps:
            notes.append("Unavailable values are blank or absent in the CSV and were not estimated.")
        if len(companies) > 1:
            notes.append("Fiscal year-ends differ between companies, so periods don't line up exactly.")
        if any(METRICS[m][2] == "usd" for m in metrics):
            notes.append(UNIT_NOTE)
        out += [""] + [f"Note: {n}" for n in notes]
        out.append(f"Chart idea: {CHARTS[first]}.")

        who = companies[0].title()
        follow = [f"'What about {RELATED[first]}?'"]
        follow.append(f"'Compare {METRICS[first][1]} for all companies'" if len(companies) == 1
                      else f"'{who} {METRICS[first][1]} over the years'")
        out.append("Try next: " + " or ".join(follow))
        return "\n".join(out)

    def growth_takeaway(self, found, label, yoy_col, rank):
        growth = {k: self.value(*k, yoy_col) for k in found}
        growth = {k: v for k, v in growth.items() if v is not None}
        if not growth:
            return f"The dataset has no YoY {label} growth for that period."
        low_wanted = re.match(r"low|small|least|worst", rank.group())
        company, year = (min if low_wanted else max)(growth, key=growth.get)
        return (f"{company.title()} had the {'lowest' if low_wanted else 'highest'} YoY {label} growth "
                f"in FY{year} among those with data: {growth[(company, year)]:+.2f}%.")

    def takeaway(self, companies, years, label, found, rank):
        if not found:
            who = " and ".join(c.title() for c in companies)
            when = ", ".join(f"FY{y}" for y in years) or "the latest year"
            return f"Unavailable: the dataset has no {label} value for {who} in {when}."
        if len(found) == 1:
            (company, year), (_, text) = next(iter(found.items()))
            tail = "" if len(companies) * max(len(years), 1) == 1 else " This is the only value available."
            verb = "were" if label in ("total assets", "total liabilities") else "was"
            return f"{company.title()}'s {label} in FY{year} {verb} {text}.{tail}"

        found_years = sorted({y for _, y in found})
        if len(companies) > 1 and len(found_years) == 1:
            low_wanted = rank and re.match(r"low|small|least|worst", rank.group())
            pick = min if low_wanted else max
            company, year = pick(found, key=lambda k: found[k][0])
            among = "" if len(found) == len(companies) else " among those with data"
            return (f"{company.title()} had the {'lowest' if low_wanted else 'highest'} {label}{among} "
                    f"in FY{year}: {found[(company, year)][1]}.")

        parts = []
        for company in companies:
            have = sorted(y for c, y in found if c == company)
            if not have:
                parts.append(f"{company.title()}: unavailable")
                continue
            start, end = found[(company, have[0])][0], found[(company, have[-1])][0]
            if len(have) == 1:
                parts.append(f"{company.title()}: only FY{have[0]} available")
                continue
            word = "rose" if end > start else "fell" if end < start else "was unchanged"
            kind = "pct" if "margin" in label or "ratio" in label or "return" in label else "usd"
            parts.append(f"{company.title()}'s {label} {word} from {fmt(start, kind)} (FY{have[0]}) "
                         f"to {fmt(end, kind)} (FY{have[-1]})")
        return "; ".join(parts) + "."

    def help(self):
        coverage = "; ".join(f"{c.title()} FY{min(self.years_for(c))}-{max(self.years_for(c))}"
                             for c in self.companies)
        menu = "\n".join(f"  {k}. {q}" for k, q in CANNED.items())
        return (f"Data: {coverage}\n"
                "Ask about revenue, net income, assets, liabilities, equity, operating cash flow,\n"
                "net margin, cash flow margin, leverage or return on assets.\n"
                f"Type a number for a preset question, or ask your own:\n{menu}\n"
                "Type 'quit' to exit.")


def default_data_path():
    """financials_cleaned.csv beside this script."""
    return Path(__file__).with_name("financials_cleaned.csv")


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_data_path()
    try:
        bot = FinancialChatbot(load_data(path))
    except (OSError, ValueError) as error:
        sys.exit(f"Could not load {path}: {error}")

    print("Financial chatbot ready.\n" + bot.help())
    while True:
        try:
            message = input("\nYou: ")
        except (EOFError, KeyboardInterrupt):
            break
        if not sys.stdin.isatty():
            print(message)  # echo piped input so transcripts are readable
        if message.strip().lower() in ("quit", "exit", "bye"):
            break
        print("\nBot:\n" + bot.reply(message))
    print("Goodbye!")


if __name__ == "__main__":
    main()
