"""Streamlit web UI for the financial chatbot. Run: streamlit run app.py"""
import hashlib
import io
import re

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from chatbot import CANNED, METRICS, UNIT_NOTE, FinancialChatbot, default_data_path, load_data

st.set_page_config(page_title="Financial chatbot", layout="wide")
st.title("Financial chatbot")

# ---------- data source ----------
upload = st.sidebar.file_uploader("Upload a CSV", type="csv")
st.sidebar.caption("Without an upload, financials_cleaned.csv is used. " + UNIT_NOTE)
try:
    path = default_data_path()
    raw = upload.getvalue() if upload else path.read_bytes()
    df = load_data(io.BytesIO(raw))
except (OSError, ValueError) as error:
    st.error(f"Could not load the data: {error}")
    st.stop()
st.sidebar.write("Source:", upload.name if upload else path.name)

# A different file starts a new conversation.
data_id = hashlib.sha256(raw).hexdigest()
if st.session_state.get("data_id") != data_id:
    st.session_state.data_id = data_id
    st.session_state.bot = FinancialChatbot(df)
    st.session_state.history = []
bot = st.session_state.bot


def ask(question):
    st.session_state.history.append((question, bot.reply(question)))


def label(key):
    return METRICS[key][1].capitalize()


chat_tab, data_tab, chart_tab = st.tabs(["Chat", "Data Explorer", "Charts"])

with chat_tab:
    st.write("Preset questions")
    columns = st.columns(2)
    for i, (key, question) in enumerate(CANNED.items()):
        columns[i % 2].button(question, key=f"preset{key}", on_click=ask, args=(question,))

    conversation = st.container()
    typed = st.chat_input("Ask about revenue, net income, cash flow...")
    if typed:
        ask(typed)

    with conversation:
        for question, answer in st.session_state.history:
            st.chat_message("user").text(question)
            st.chat_message("assistant").code(answer, language=None, wrap_lines=True)

    if st.session_state.history:
        last_answer = st.session_state.history[-1][1]
        for line in last_answer.splitlines():
            if line.startswith("Try next: "):
                for i, prompt in enumerate(re.findall(r"'(.+?)'(?= or |$)", line)):
                    st.button(prompt, key=f"follow{i}", on_click=ask, args=(prompt,))

flat = df.reset_index()
flat["company"] = flat["company"].str.title()
names = sorted(flat["company"].unique())

with data_tab:
    picked = st.multiselect("Company", names, default=names, key="data_companies")
    all_years = sorted(int(y) for y in flat["year"].unique())
    years = st.multiselect("Year", all_years, default=all_years, key="data_years")
    view = flat[flat["company"].isin(picked) & flat["year"].isin(years)]
    st.dataframe(view, hide_index=True)
    st.caption("Empty (None) cells are unavailable in the dataset. They are not zero and are not estimated.")
    st.download_button("Download filtered CSV", view.to_csv(index=False), "filtered_financials.csv", "text/csv")

with chart_tab:
    picked = st.multiselect("Company", names, default=names, key="chart_companies")
    metric = st.selectbox("Metric", list(METRICS), format_func=label)
    style = st.radio("Chart type", ["Line", "Bar"], horizontal=True)
    column, _, kind, _ = METRICS[metric]
    view = flat[flat["company"].isin(picked)]
    table = view.pivot(index="year", columns="company", values=column) if not view.empty else pd.DataFrame()

    if table.empty or table.isna().all().all():
        st.info("No values are available for this selection.")
    else:
        fig, ax = plt.subplots(figsize=(9, 4.5))
        x = list(range(len(table.index)))
        width = 0.8 / len(table.columns)
        for i, company in enumerate(table.columns):
            if style == "Line":
                ax.plot(x, table[company], marker="o", label=company)  # NaN leaves a gap
            else:
                offset = (i - (len(table.columns) - 1) / 2) * width
                ax.bar([p + offset for p in x], table[company], width, label=company)
        ax.set_xticks(x, [f"FY{int(y)}" for y in table.index])
        ax.set_ylabel("Percent" if kind == "pct" else "USD millions (assumed)")
        ax.set_title(label(metric))
        ax.axhline(0, color="grey", linewidth=0.8)
        ax.legend()
        st.pyplot(fig)
        plt.close(fig)

    missing = [f"{c} FY{int(y)}" for c in table.columns for y in table.index if pd.isna(table.at[y, c])]
    if missing:
        st.caption("Unavailable (not plotted): " + ", ".join(missing))
