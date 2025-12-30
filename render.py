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
        return logger

    logger.setLevel(logging.INFO)

    handler = logging.StreamHandler(sys.stdout)  # ✅ Render-safe
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    handler.setFormatter(formatter)

    logger.addHandler(handler)
    logger.propagate = False
    return logger


logger = get_logger()
logger.info("Application started")

# ================= CONFIGURATION =================


API_KEYS = [
    os.getenv("SERPAPI_KEY_1"),
    os.getenv("SERPAPI_KEY_2")
]
API_KEYS = [k for k in API_KEYS if k]

if not API_KEYS:
    st.error("❌ SerpAPI keys not found in environment variables")
    logger.error("No SerpAPI keys found")

st.set_page_config(page_title="Intelligence Lead Dashboard", layout="wide")

# ================= COUNTRY → GL / HL MAP =================

COUNTRY_GL_HL_MAP = {
    "united states": ("us", "en"),
    "usa": ("us", "en"),
    "us": ("us", "en"),
    "america": ("us", "en"),

    "united kingdom": ("gb", "en"),
    "uk": ("gb", "en"),
    "britain": ("gb", "en"),
    "england": ("gb", "en"),

    "uae": ("ae", "en"),
    "united arab emirates": ("ae", "en"),
    "dubai": ("ae", "en"),

    "india": ("in", "en"),
    "canada": ("ca", "en"),
    "australia": ("au", "en"),
    "france": ("fr", "fr"),
    "germany": ("de", "de"),
    "singapore": ("sg", "en"),
    "netherlands": ("nl", "nl"),
    "switzerland": ("ch", "de"),
    "sweden": ("se", "sv"),
    "ireland": ("ie", "en"),
    "israel": ("il", "en"),
    "saudi arabia": ("sa", "ar"),
    "qatar": ("qa", "ar"),
    "oman": ("om", "ar"),
    "bahrain": ("bh", "ar"),
}

# ================= COUNTRY EXTRACTION =================

def extract_country(location):
    if not location:
        return "Unknown"

    loc = location.lower()

    if "remote" in loc:
        return "Remote"

    for key in COUNTRY_GL_HL_MAP:
        if key in loc:
            return key.title()

    parts = location.split(",")
    return parts[-1].strip().title() if len(parts) > 1 else "Unknown"

# ================= SIDEBAR =================

with st.sidebar:
    st.title("⚙️ Search Logic")

    date_val = st.selectbox(
        "📅 Timeline",
        ["All", "today", "3days", "week", "month"]
    )

    type_val = st.selectbox(
        "💼 Employment Type",
        ["All", "FULLTIME", "CONTRACTOR", "INTERN"]
    )

    target = st.slider("🎯 Target Leads", 10, 100, 50)

    st.divider()
    st.caption("✅ Render Deployed")

# ================= MAIN UI =================

st.title("🚀 Market Intelligence Dashboard")

job_q = st.text_input("🔍 Job Role", placeholder="Salesforce Developer")
loc_q = st.text_input("📍 Location", placeholder="USA, UK, India, Dubai")

# ================= SEARCH ENGINE =================

def get_leads(q, loc, date_f, type_f, limit):
    logger.info(f"Search started | {q} | {loc}")

    loc_lower = loc.lower()
    gl, hl = ("us", "en")

    for k, v in COUNTRY_GL_HL_MAP.items():
        if k in loc_lower:
            gl, hl = v
            break

    logger.info(f"Detected gl={gl}, hl={hl}")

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

    with st.spinner("Fetching jobs..."):
        while len(all_jobs) < limit and api_index < len(API_KEYS):

            params = {
                "engine": "google_jobs",
                "q": q,
                "location": loc,
                "gl": gl,
                "hl": hl,
                "chips": chips_q,
                "api_key": API_KEYS[api_index],
            }

            if token:
                params["next_page_token"] = token

            try:
                res = GoogleSearch(params).get_dict()
                jobs = res.get("jobs_results", [])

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
                        "Country": extract_country(j.get("location")),
                        "Type": j.get("job_type"),
                        "Source": j.get("via"),
                        "Posted": j.get("detected_extensions", {}).get("posted_at"),
                        "Apply Link": j.get("apply_options", [{}])[0].get("link")
                    })

                    if len(all_jobs) >= limit:
                        break

                token = res.get("serpapi_pagination", {}).get("next_page_token")
                if not token:
                    api_index += 1
                    token = None

            except Exception as e:
                logger.error(str(e))
                api_index += 1
                token = None

    logger.info(f"Collected {len(all_jobs)} jobs")
    return all_jobs

# ================= REPORT =================

if st.button("Generate Report"):
    if not job_q or not loc_q:
        st.error("Please enter both Job Role and Location")
    else:
        results = get_leads(job_q, loc_q, date_val, type_val, target)

        if not results:
            st.warning("No jobs found")
        else:
            df = pd.DataFrame(results)

            m1, m2, m3 = st.columns(3)
            m1.metric("Leads", len(df))
            m2.metric("Countries", df["Country"].nunique())
            m3.metric("Status", "Live")

            st.plotly_chart(
                px.pie(df, names="Type", title="Employment Mix"),
                use_container_width=True
            )

            st.dataframe(df, use_container_width=True)

            st.download_button(
                "📥 Download CSV",
                df.to_csv(index=False),
                f"jobs_{datetime.now().strftime('%Y%m%d')}.csv",
                "text/csv"
            )
