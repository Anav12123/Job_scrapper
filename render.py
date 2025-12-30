import streamlit as st
import pandas as pd
import plotly.express as px
from serpapi import GoogleSearch
from datetime import datetime
import logging
import os
import sys

# ================= LOGGER (RENDER + STREAMLIT SAFE) =================

def get_logger():
    logger = logging.getLogger("job_scrapper")

    if logger.handlers:
        return logger  # prevent duplicate handlers on rerun

    logger.setLevel(logging.INFO)

    handler = logging.StreamHandler(sys.stdout)  # ✅ Render-safe
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )
    handler.setFormatter(formatter)

    logger.addHandler(handler)
    logger.propagate = False

    return logger


logger = get_logger()
logger.info("Application started")

# ================= CONFIGURATION =================

# 🔐 Read API keys from Render environment variables
API_KEYS = [
    os.getenv("SERPAPI_KEY_1"),
    os.getenv("SERPAPI_KEY_2")
]

# Remove empty keys (important)
API_KEYS = [k for k in API_KEYS if k]

if not API_KEYS:
    logger.error("No SerpAPI keys found in environment variables")

st.set_page_config(page_title="Intelligence Lead Dashboard", layout="wide")

# ================= CUSTOM CSS =================

st.markdown("""
<style>
.stApp { background-color: #f8f9fa; }
section[data-testid="stSidebar"] { background-color: #1e1e1e !important; }
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] span {
    color: white !important;
}
div[data-testid="stTextInput"] input {
    background-color: #ffffff !important;
    border: 1px solid #ced4da !important;
}
.stButton>button {
    background-color: #10a37f;
    color: white;
    border-radius: 8px;
    font-weight: 600;
    height: 3em;
}
</style>
""", unsafe_allow_html=True)

# ================= SIDEBAR =================

with st.sidebar:
    st.title("⚙️ Search Logic")

    date_val = st.selectbox(
        "📅 Timeline (Freshness)",
        ["All", "today", "3days", "week", "month"]
    )

    type_val = st.selectbox(
        "💼 Job Nature (Employment)",
        ["All", "FULLTIME", "CONTRACTOR", "INTERN"]
    )

    target = st.slider("🎯 Target Leads Count", 10, 100, 50)

    st.divider()
    st.caption("✅ Intelligence Engine Active")

# ================= MAIN UI =================

st.title("🚀 Market Intelligence Dashboard")
st.markdown("Automated Talent Acquisition & Market Analysis Tool.")

c1, c2 = st.columns(2)
with c1:
    job_q = st.text_input("🔍 Target Job Role", placeholder="e.g. Salesforce Developer")
with c2:
    loc_q = st.text_input("📍 Market Location", placeholder="e.g. Dubai, UAE")

# ================= SEARCH ENGINE =================

def get_leads(q, loc, date_f, type_f, limit):
    logger.info(f"Search started | Role={q} | Location={loc} | Limit={limit}")

    all_jobs = []
    seen = set()
    api_index = 0
    token = None

    chips = []
    if date_f != "All":
        chips.append(f"date_posted:{date_f}")
    if type_f != "All":
        chips.append(f"employment_type:{type_f}")
    chips_q = ",".join(chips) if chips else None

    with st.spinner("Analyzing Market..."):
        while len(all_jobs) < limit and api_index < len(API_KEYS):

            logger.info(f"Using API key index {api_index}")

            params = {
                "engine": "google_jobs",
                "q": q,
                "location": loc,
                "chips": chips_q,
                "api_key": API_KEYS[api_index]
            }

            if token:
                params["next_page_token"] = token

            try:
                res = GoogleSearch(params).get_dict()
                jobs = res.get("jobs_results", [])

                logger.info(f"Jobs fetched: {len(jobs)}")

                if not jobs:
                    api_index += 1
                    token = None
                    continue

                for j in jobs:
                    key = f"{j.get('title')}-{j.get('company_name')}-{j.get('location')}"
                    if key in seen:
                        continue
                    seen.add(key)

                    all_jobs.append({
                        "Job Title": j.get("title"),
                        "Company": j.get("company_name"),
                        "Location": j.get("location"),
                        "Type": j.get("job_type", "Not Specified"),
                        "Market Source": j.get("via"),
                        "Posted": j.get("detected_extensions", {}).get("posted_at", "Recent"),
                        "Apply Link": j.get("apply_options", [{}])[0].get("link")
                    })

                    if len(all_jobs) >= limit:
                        break

                token = res.get("serpapi_pagination", {}).get("next_page_token")

                if not token:
                    api_index += 1
                    token = None

            except Exception as e:
                logger.error(f"Error occurred: {e}", exc_info=True)
                api_index += 1
                token = None

    logger.info(f"Search completed | Total leads collected: {len(all_jobs)}")
    return all_jobs

# ================= REPORT =================

if st.button("Generate Final Report"):
    if not job_q or not loc_q:
        st.error("Please fill in both Role and Location.")
        logger.warning("Missing input fields")
    else:
        results = get_leads(job_q, loc_q, date_val, type_val, target)

        if not results:
            st.warning("No data found. Try broader keywords.")
            logger.warning("No results found")
        else:
            df = pd.DataFrame(results)

            m1, m2, m3 = st.columns(3)
            m1.metric("Leads Identified", len(df))
            m2.metric("Data Status", "Verified")
            m3.metric("Market Sentiment", "Active")

            st.markdown("### 📊 Market Breakdown")

            v1, v2 = st.columns(2)
            with v1:
                fig1 = px.pie(df, names="Type", title="Employment Mix", hole=0.4)
                st.plotly_chart(fig1, width="stretch")

            with v2:
                src = df["Market Source"].value_counts().reset_index()
                src.columns = ["Platform", "Leads"]
                fig2 = px.bar(src, x="Platform", y="Leads", title="Top Hiring Platforms", text="Leads")
                st.plotly_chart(fig2, width="stretch")

            st.markdown("### 📋 Detailed Lead Inventory")
            st.dataframe(df, width="stretch")

            st.download_button(
                "📥 Download Final CSV Report",
                df.to_csv(index=False),
                f"Report_{datetime.now().strftime('%Y%m%d')}.csv",
                "text/csv"
            )

            logger.info("Report generated successfully")
