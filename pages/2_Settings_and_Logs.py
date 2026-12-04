import streamlit as st
import pandas as pd
import requests
from datetime import datetime

st.set_page_config(page_title="Settings & Logs", page_icon="⚙️", layout="wide")

if "ready" not in st.session_state:
    st.warning("Please open the main page (app) first.")
    st.stop()

st.title("⚙️ Page 3: Settings, Controls & Data Logs")

# 1. OPERATION MODE & DEVICE CONTROLS
st.subheader("1️⃣ Operation Mode & Device Controls")

st.session_state.mode = st.radio(
    "Select Control Mode:",
    ["Auto", "Manual"],
    index=0 if st.session_state.mode == "Auto" else 1,
    horizontal=True
)

st.session_state.gas_limit = st.slider(
    "MQ-135 Gas Threshold to Trigger Exhaust Fan (ppm):",
    min_value=750, max_value=1500, value=st.session_state.gas_limit, step=50
)

if st.session_state.mode == "Manual":
    st.session_state.exhaust_fan = st.toggle("🌀 Exhaust Fan Switch (ON / OFF)", value=st.session_state.exhaust_fan)
    st.session_state.algae_led = st.select_slider("💡 Algae LED Intensity (%)", options=[0, 40, 75, 100], value=st.session_state.algae_led)
else:
    st.info("ℹ️ In Auto mode, the system automatically controls the Exhaust Fan and Algae LED based on sensor readings.")

with st.expander("🔗 Firebase Connection Settings (For ESP32)"):
    st.session_state.firebase_url = st.text_input("Firebase Realtime Database URL (.json):", value=st.session_state.firebase_url)

st.divider()

# 2. TELEGRAM NOTIFICATION SETTINGS
st.subheader("2️⃣ Telegram Alert Notifications")

st.session_state.telegram_on = st.toggle("📲 Enable Automatic Telegram Alerts (Yellow & Red)", value=st.session_state.telegram_on)
st.caption("🔒 Telegram Bot Token and Chat ID are pre-configured in `app.py`.")

if st.button("📨 Send Test Telegram Message"):
    token = st.session_state.get("bot_token", "").strip()
    chat_id = st.session_state.get("chat_id", "").strip()
    
    if token == "" or chat_id == "" or "PASTE_YOUR" in token:
        st.error("⚠️ Please set your TELEGRAM_TOKEN and TELEGRAM_CHAT_ID inside app.py first.")
    else:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        msg = "✅ Connection Successful! Your Bedroom Algae Air Purifier Dashboard is linked to Telegram."
        try:
            res = requests.post(url, json={"chat_id": chat_id, "text": msg, "disable_notification": False}, timeout=10)
            if res.status_code == 200:
                st.success("✅ Test message sent! Check your Telegram app.")
            else:
                st.error(f"Failed ({res.status_code}): {res.text}")
        except Exception as e:
            st.error(f"Connection Error: {e}")

st.divider()

# 3. DATA LOG TABLE & REPORT DOWNLOAD
st.subheader("3️⃣ Sensor Data Logs & Report Download")

if len(st.session_state.logs) > 0:
    log_df = pd.DataFrame(st.session_state.logs)
    st.dataframe(log_df, use_container_width=True)
    
    csv_file = log_df.to_csv(index=False).encode("utf-8")
    
    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        st.download_button(
            label="📥 Download Full Report (.CSV)",
            data=csv_file,
            file_name=f"bedroom_iaq_report_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            mime="text/csv",
            use_container_width=True
        )
    with btn_col2:
        if st.button("🗑️ Clear All Logs", use_container_width=True):
            st.session_state.logs = []
            st.rerun()
else:
    st.info("No logs recorded yet. Open Page 1 (Live Monitor) to start recording data.")

