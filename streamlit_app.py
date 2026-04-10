import streamlit as st
import json
import pandas as pd
import altair as alt
import _snowflake
from datetime import datetime
from snowflake.snowpark.context import get_active_session

SEMANTIC_MODEL_FILE = "@HACKATHON.PUBLIC.CORTEX_STAGE/fred_semantic_model.yaml"

session = get_active_session()

st.set_page_config(page_title="Talk to FRED", layout="wide")
st.title("Talk to FRED")
st.caption("Powered by Cortex Analyst + Semantic Model (Stage YAML)")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "history" not in st.session_state:
    st.session_state.history = []


def call_analyst(user_question):
    messages_payload = list(st.session_state.history)
    messages_payload.append({
        "role": "user",
        "content": [{"type": "text", "text": user_question}]
    })
    body = {
        "messages": messages_payload,
        "semantic_model_file": SEMANTIC_MODEL_FILE,
    }
    resp = _snowflake.send_snow_api_request(
        "POST",
        "/api/v2/cortex/analyst/message",
        {},
        {},
        body,
        {},
        30000,
    )
    if resp["status"] == 200:
        parsed = json.loads(resp["content"])
        return parsed
    else:
        st.error(f"Analyst API error (HTTP {resp['status']}): {resp.get('content','')}")
        return None


def process_response(result):
    analyst_msg = result.get("message", {})
    content_blocks = analyst_msg.get("content", [])

    text_parts = []
    sql_statement = None
    suggestions = []

    for block in content_blocks:
        if block["type"] == "text":
            text_parts.append(block["text"])
        elif block["type"] == "sql":
            sql_statement = block["statement"]
        elif block["type"] == "suggestions":
            suggestions = block.get("suggestions", [])

    return text_parts, sql_statement, suggestions


def run_sql(sql):
    try:
        df = session.sql(sql).to_pandas()
        return df
    except Exception as e:
        st.error(f"SQL execution error: {e}")
        return None


def build_chart(df):
    if df is None or df.empty:
        return None

    cols = df.columns.tolist()
    num_cols = df.select_dtypes(include=["number", "float", "int"]).columns.tolist()
    date_cols = [c for c in cols if "date" in c.lower() or "time" in c.lower()]
    year_cols = [c for c in cols if "year" in c.lower()]
    cat_cols = [c for c in cols if c not in num_cols and c not in date_cols]
    name_cols = [c for c in cat_cols if "name" in c.lower() or "series" in c.lower() or "id" in c.lower()]

    if len(num_cols) == 0:
        return

    y_col = [c for c in num_cols if c not in year_cols][0] if [c for c in num_cols if c not in year_cols] else num_cols[0]

    if date_cols and len(df) > 1:
        x_col = date_cols[0]
        df[x_col] = pd.to_datetime(df[x_col], errors="coerce")
        if name_cols:
            color_col = name_cols[0]
            chart = alt.Chart(df).mark_line(point=True).encode(
                x=alt.X(f"{x_col}:T", title=x_col.replace("_", " ").title()),
                y=alt.Y(f"{y_col}:Q", title=y_col.replace("_", " ").title()),
                color=alt.Color(f"{color_col}:N", title=color_col.replace("_", " ").title()),
                tooltip=[x_col, color_col, y_col]
            ).properties(height=400).interactive()
        else:
            chart = alt.Chart(df).mark_area(opacity=0.5, line=True).encode(
                x=alt.X(f"{x_col}:T", title=x_col.replace("_", " ").title()),
                y=alt.Y(f"{y_col}:Q", title=y_col.replace("_", " ").title()),
                tooltip=[x_col, y_col]
            ).properties(height=400).interactive()
        return chart

    if year_cols and len(df) > 1:
        x_col = year_cols[0]
        chart = alt.Chart(df).mark_bar().encode(
            x=alt.X(f"{x_col}:O", title="Year"),
            y=alt.Y(f"{y_col}:Q", title=y_col.replace("_", " ").title()),
            tooltip=[x_col, y_col]
        ).properties(height=400)
        return chart

    if cat_cols and len(df) <= 10 and len(num_cols) == 1:
        x_col = cat_cols[0]
        chart = alt.Chart(df).mark_arc(innerRadius=50).encode(
            theta=alt.Theta(f"{y_col}:Q"),
            color=alt.Color(f"{x_col}:N", title=x_col.replace("_", " ").title()),
            tooltip=[x_col, y_col]
        ).properties(height=400)
        return chart

    if cat_cols and len(df) <= 30:
        x_col = cat_cols[0]
        chart = alt.Chart(df).mark_bar().encode(
            x=alt.X(f"{x_col}:N", title=x_col.replace("_", " ").title(), sort="-y"),
            y=alt.Y(f"{y_col}:Q", title=y_col.replace("_", " ").title()),
            tooltip=[x_col, y_col]
        ).properties(height=400)
        return chart

    if len(num_cols) >= 1:
        chart = alt.Chart(df.reset_index()).mark_bar().encode(
            x=alt.X("index:O", title="Row"),
            y=alt.Y(f"{y_col}:Q", title=y_col.replace("_", " ").title()),
            tooltip=[y_col]
        ).properties(height=400)
        return chart
    return None


def render_chart(df):
    chart = build_chart(df)
    if chart:
        st.altair_chart(chart, use_container_width=True)
    return chart


def generate_narrative(df, question):
    if df is None or df.empty:
        return "No data returned."
    preview = df.head(20).to_string(index=False)
    prompt = (
        f"You are a senior economic analyst. A user asked: \"{question}\"\n\n"
        f"Here is the data returned (up to 20 rows):\n{preview}\n\n"
        "Write a 2-3 sentence executive summary of the key insight from this data. "
        "Include specific numbers. Be concise and professional."
    )
    try:
        escaped = prompt.replace("\\", "\\\\").replace("'", "\\'")
        result = session.sql(
            f"SELECT SNOWFLAKE.CORTEX.COMPLETE('mistral-large2', '{escaped}') AS summary"
        ).collect()
        return result[0]["SUMMARY"]
    except Exception as e:
        st.caption(f"_LLM summary unavailable: {e}_")
        rows, cols_count = df.shape
        num_cols = df.select_dtypes(include=["number", "float", "int"]).columns.tolist()
        parts = [f"The query returned **{rows} row(s)** across **{cols_count} column(s)**."]
        for c in num_cols[:3]:
            parts.append(f"- **{c}**: min={df[c].min():.4g}, max={df[c].max():.4g}, avg={df[c].mean():.4g}")
        return "\n".join(parts)


with st.sidebar:
    st.header("Sample Questions")
    sample_prompts = [
        "What is the current Federal Funds Rate?",
        "How has inflation changed since 2020?",
        "Show the yield curve spread trend in 2025",
        "What is the current 10-year Treasury yield?",
        "When were the last US recessions?",
        "What is the current 30-year mortgage rate?",
        "Compare Fed Funds Rate vs mortgage rate over 5 years",
        "What was unemployment during COVID in 2020?",
        "What is the current USD to EUR exchange rate?",
        "What is the USD to JPY trend this year?",
    ]
    for p in sample_prompts:
        if st.button(p, key=p, use_container_width=True):
            st.session_state.pending_question = p

    if st.button("Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.history = []
        st.rerun()

    if st.session_state.messages:
        def build_html_export():
            vega_import = '<script src="https://cdn.jsdelivr.net/npm/vega@5"></script><script src="https://cdn.jsdelivr.net/npm/vega-lite@5"></script><script src="https://cdn.jsdelivr.net/npm/vega-embed@6"></script>'
            html = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>FRED Chat Export</title>{vega_import}<style>body{{font-family:Arial,sans-serif;max-width:900px;margin:auto;padding:20px;background:#f9f9f9}}'
            html += '.msg{{margin:16px 0;padding:16px;border-radius:8px}}.user{{background:#e3f2fd;border-left:4px solid #1976d2}}.assistant{{background:#fff;border-left:4px solid #4caf50}}'
            html += 'pre{{background:#263238;color:#aed581;padding:12px;border-radius:6px;overflow-x:auto}}table{{border-collapse:collapse;width:100%;margin:8px 0}}th,td{{border:1px solid #ddd;padding:6px 10px;text-align:left}}th{{background:#e0e0e0}}'
            html += 'h3{{margin:10px 0 4px}}.narrative{{background:#fff8e1;padding:10px;border-radius:6px;border-left:3px solid #ff9800}}</style></head><body>'
            html += f'<h1>Talk to FRED — Chat Export</h1><p>Exported: {datetime.now().strftime("%Y-%m-%d %H:%M")}</p><hr>'
            chart_idx = 0
            for msg in st.session_state.messages:
                if msg["role"] == "user":
                    html += f'<div class="msg user"><strong>You:</strong><p>{msg["content"]}</p></div>'
                else:
                    html += '<div class="msg assistant"><strong>Analyst:</strong>'
                    if msg.get("text"):
                        html += f'<p>{msg["text"]}</p>'
                    if msg.get("sql"):
                        html += f'<h3>SQL Query</h3><pre>{msg["sql"]}</pre>'
                    if msg.get("df") is not None and not msg["df"].empty:
                        html += f'<h3>Data ({len(msg["df"])} rows)</h3>'
                        html += msg["df"].head(50).to_html(index=False)
                    if msg.get("chart_spec"):
                        div_id = f"vis_{chart_idx}"
                        html += f'<h3>Chart</h3><div id="{div_id}"></div>'
                        html += f'<script>vegaEmbed("#{div_id}", {msg["chart_spec"]}, {{"actions": false}}).catch(console.warn);</script>'
                        chart_idx += 1
                    if msg.get("narrative"):
                        html += f'<h3>LLM Summarization</h3><div class="narrative">{msg["narrative"]}</div>'
                    html += '</div>'
            html += '</body></html>'
            return html

        st.download_button(
            "Download Chat (HTML)",
            data=build_html_export(),
            file_name="fred_chat_export.html",
            mime="text/html",
            use_container_width=True,
        )

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg["role"] == "user":
            st.markdown(msg["content"])
        else:
            if msg.get("text"):
                st.markdown(msg["text"])
            if msg.get("df") is not None and not msg["df"].empty:
                tab_chart, tab_data = st.tabs(["Chart", "Data"])
                with tab_chart:
                    chart = render_chart(msg["df"])
                    if chart and not msg.get("chart_spec"):
                        msg["chart_spec"] = chart.to_dict()
                with tab_data:
                    st.dataframe(msg["df"], use_container_width=True)
            if msg.get("narrative"):
                st.subheader("LLM Summarization")
                st.markdown(msg["narrative"])
            if msg.get("sql"):
                with st.expander("SQL Query"):
                    st.code(msg["sql"], language="sql")
            if msg.get("suggestions"):
                st.markdown("**Suggestions:**")
                for s in msg["suggestions"]:
                    st.markdown(f"- {s}")

user_input = st.chat_input("Ask a question about US economic indicators...")

question = None
if user_input:
    question = user_input
elif "pending_question" in st.session_state:
    question = st.session_state.pop("pending_question")

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Analyzing..."):
            result = call_analyst(question)

        if result:
            text_parts, sql_statement, suggestions = process_response(result)

            analyst_content = result.get("message", {}).get("content", [])
            st.session_state.history.append({
                "role": "user",
                "content": [{"type": "text", "text": question}]
            })
            st.session_state.history.append({
                "role": "analyst",
                "content": analyst_content
            })

            assistant_msg = {"role": "assistant", "text": "", "sql": None, "df": None, "narrative": None, "suggestions": None}

            if text_parts:
                full_text = "\n\n".join(text_parts)
                st.markdown(full_text)
                assistant_msg["text"] = full_text

            if sql_statement:
                df = run_sql(sql_statement)
                assistant_msg["sql"] = sql_statement
                if df is not None and not df.empty:
                    assistant_msg["df"] = df
                    tab_chart, tab_data = st.tabs(["Chart", "Data"])
                    with tab_chart:
                        chart_obj = render_chart(df)
                        if chart_obj:
                            assistant_msg["chart_spec"] = json.dumps(chart_obj.to_dict(), default=str)
                    with tab_data:
                        st.dataframe(df, use_container_width=True)

                    narrative = generate_narrative(df, question)
                    st.subheader("LLM Summarization")
                    st.markdown(narrative)
                    assistant_msg["narrative"] = narrative

                with st.expander("SQL Query"):
                    st.code(sql_statement, language="sql")

            if suggestions:
                assistant_msg["suggestions"] = suggestions
                st.markdown("**Suggestions:**")
                for s in suggestions:
                    st.markdown(f"- {s}")

            st.session_state.messages.append(assistant_msg)
