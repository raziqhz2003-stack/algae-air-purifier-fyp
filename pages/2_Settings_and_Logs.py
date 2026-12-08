import streamlit as st
import pandas as pd
import requests

TELEGRAM_BOT_TOKEN = "9266746305:AAGi4vJ6tcB6I8hZ-RtZeuPivmFgb5t4TfM"
TELEGRAM_CHAT_ID = "830907083"

st.set_page_config(page_title="Settings & Alert Logs", layout="wide")

st.title("Telegram Alert Settings, Maintenance Cycle & System Logs")
st.write("Configure Telegram notifications, algae maintenance intervals, and export system logs.")

# Initialize session state variables if opened directly
if "alert_logs" not in st.session_state:
    st.session_state.alert_logs = []
if "maint_cycle_days" not in st.session_state:
    st.session_state.maint_cycle_days = 14
if "enable_red_alert" not in st.session_state:
    st.session_state.enable_red_alert = True
if "enable_maint_alert" not in st.session_state:
    st.session_state.enable_maint_alert = True

# 1. Telegram & Maintenance Settings
st.subheader("1. Notification & Algae Maintenance Configuration")

cycle_input = st.slider("Algae Water / Nutrient Maintenance Cycle (Days):", 7, 30, st.session_state.maint_cycle_days)
red_toggle = st.checkbox("Enable Automatic Telegram Alert for RED Air Quality (>950 ppm)", value=st.session_state.enable_red_alert)
maint_toggle = st.checkbox("Enable Automatic Telegram Reminder for Algae Maintenance Due", value=st.session_state.enable_maint_alert)

col1, col2 = st.columns(2)

with col1:
    if st.button("Save All Settings"):
        st.session_state.maint_cycle_days = cycle_input
        st.session_state.enable_red_alert = red_toggle
        st.session_state.enable_maint_alert = maint_toggle
        st.success("Settings saved successfully!")

with col2:
    if st.button("Send Test Telegram Alert"):
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": "TEST ALERT: Algae Air Purifier & Health Tracker Telegram alert is active!",
            "disable_notification": False
        }
        try:
            response = requests.post(url, data=payload, timeout=5)
            if response.status_code == 200:
                st.success("Test message sent to Telegram!")
            else:
                st.error("Failed to send message. Semak TELEGRAM_BOT_TOKEN dan TELEGRAM_CHAT_ID dalam code.")
        except Exception as err:
            st.error(f"Connection error: {err}")

st.divider()

# 2. Alert & Maintenance Logs History + CSV Download
st.subheader("2. System Alert & Maintenance Logs")

if len(st.session_state.alert_logs) == 0:
    st.info("No alerts or maintenance events recorded yet.")
else:
    logs_df = pd.DataFrame({"Log Entry": list(reversed(st.session_state.alert_logs))})
    st.dataframe(logs_df, use_container_width=True)

    csv_bytes = logs_df.to_csv(index=False).encode("utf-8")

    b_col1, b_col2 = st.columns(2)
    with b_col1:
        st.download_button(
            label="Download Logs as CSV",
            data=csv_bytes,
            file_name="algae_system_alert_logs.csv",
            mime="text/csv"
        )
    with b_col2:
        if st.button("Clear All Logs"):
            st.session_state.alert_logs = []
            st.rerun()
