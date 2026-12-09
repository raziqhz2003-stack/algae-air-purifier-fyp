import pandas as pd
import streamlit as st

from utils import (
    apply_dashboard_style, malaysia_now,
    send_telegram_message, telegram_credentials
)

st.set_page_config(page_title="Settings and Logs", page_icon="⚙️", layout="wide")
apply_dashboard_style()

st.markdown(
    """
    <div class="hero">
        <h1>Settings and Logs</h1>
        <p>Manage Telegram alerts and view activity logs.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.session_state.setdefault("alert_logs", [])
st.session_state.setdefault("enable_yellow_alert", True)
st.session_state.setdefault("enable_red_alert", True)

st.subheader("Warning Settings")
yellow = st.toggle("YELLOW warning (750–950 ppm)", value=st.session_state.enable_yellow_alert)
red = st.toggle("RED warning (above 950 ppm)", value=st.session_state.enable_red_alert)

if st.button("Save Settings", type="primary"):
    st.session_state.enable_yellow_alert = yellow
    st.session_state.enable_red_alert = red
    st.session_state.alert_logs.append(
        malaysia_now().strftime("%Y-%m-%d %H:%M:%S") + " | Settings updated"
    )
    st.success("Settings saved.")

st.divider()
st.subheader("Telegram")

token, chat_id = telegram_credentials()
if token and chat_id:
    st.success("Telegram is ready.")
else:
    st.warning("Telegram is not configured. Masukkan token dan chat ID dalam secrets.toml.")

if st.button("Send Test Message"):
    sent, msg = send_telegram_message("Test message from the air quality dashboard.")
    st.session_state.alert_logs.append(
        malaysia_now().strftime("%Y-%m-%d %H:%M:%S") + " | " + msg
    )
    if sent:
        st.success(msg)
    else:
        st.error(msg)

st.divider()
st.subheader("Logs")

logs = st.session_state.alert_logs
if len(logs) == 0:
    st.info("No logs yet.")
else:
    table = pd.DataFrame({"Log": list(reversed(logs))})
    st.dataframe(table, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Logs",
        table.to_csv(index=False).encode("utf-8"),
        file_name="system_logs.csv",
        mime="text/csv",
    )
    if st.button("Clear Logs"):
        st.session_state.alert_logs = []
        st.rerun()
