import streamlit as st
import pandas as pd
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

TELEGRAM_BOT_TOKEN = "9266746305:AAGi4vJ6tcB6I8hZ-RtZeuPivmFgb5t4TfM"
TELEGRAM_CHAT_ID = "830907083"

YELLOW_ACTION = (
    "Action: Open a window or turn on ventilation. "
    "Check the algae unit airflow and recheck in 30 minutes."
)
RED_ACTION = (
    "Action NOW: Open all windows and leave the room if possible. "
    "Set the purifier to max. Do not stay in the room until readings drop below 750 ppm."
)

st.set_page_config(page_title="Algae Air Purifier Dashboard", layout="wide")


@st.cache_resource
def get_alert_memory():
    # Shared across refreshes and page switches so the same alert is not resent
    return {"status": "GREEN - SAFE", "maint_due": False}


def send_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": text, "disable_notification": False}
    try:
        res = requests.post(url, data=payload, timeout=5)
        if res.status_code == 200:
            st.toast("Telegram alert sent!", icon="📲")
        else:
            st.error("Telegram API error: Semak TELEGRAM_BOT_TOKEN dan TELEGRAM_CHAT_ID dalam code.")
    except Exception as err:
        st.error(f"Telegram connection error: {err}")


# Initialize session state variables
if "alert_logs" not in st.session_state:
    st.session_state.alert_logs = []
if "maintenance_start_day" not in st.session_state:
    st.session_state.maintenance_start_day = 1
if "maint_cycle_days" not in st.session_state:
    st.session_state.maint_cycle_days = 14
if "enable_red_alert" not in st.session_state:
    st.session_state.enable_red_alert = True
if "enable_maint_alert" not in st.session_state:
    st.session_state.enable_maint_alert = True

# Load preprocessed 24h dataset
data = pd.read_csv("preprocessed_algae_24h.csv")
data["timestamp"] = pd.to_datetime(data["timestamp"])

st.title("Automated Monitoring & Prediction of Air Quality in an Algae-Based System")
st.write("Indoor Bedroom Air Quality Monitoring & Microalgae Health Dashboard")

# Get real-time current clock (Malaysia Time)
now_my = datetime.now(ZoneInfo("Asia/Kuala_Lumpur")).replace(tzinfo=None)
current_time_str = now_my.strftime("%Y-%m-%d %H:%M:%S")
st.session_state.live_time = now_my

# Sidebar background history selector
# Position is saved in history_idx so it survives page switches
st.sidebar.header("Background History Reference")
row_index = st.sidebar.slider(
    "Select Past 24h History Window (Index)",
    24,
    len(data) - 1,
    st.session_state.get("history_idx", len(data) - 1),
    key="history_slider",
)
st.session_state.history_idx = row_index
st.session_state.current_index = row_index

current_row = data.loc[row_index]
default_gas = float(current_row["mq135_gas_ppm"])
default_temp = float(current_row["temp_c"])
default_hum = float(current_row["humidity"])

# Reset to dataset values only when the history row changes
if st.session_state.get("input_row") != row_index:
    st.session_state.input_row = row_index
    st.session_state.edited_gas = default_gas
    st.session_state.edited_temp = default_temp
    st.session_state.edited_hum = default_hum

st.subheader(f"Current Reading Time: {current_time_str}")

# --- EDITABLE VALUES SECTION (CO2, TEMPERATURE, HUMIDITY) ---
# Widgets read from edited_* so values stay when switching pages
edit_col1, edit_col2, edit_col3 = st.columns(3)

with edit_col1:
    gas_now = st.number_input(
        "CO2 / VOC Gas (ppm)", min_value=350.0, max_value=1500.0,
        value=st.session_state.edited_gas, step=5.0, key="gas_input"
    )
with edit_col2:
    temp_now = st.number_input(
        "Room Temperature (°C)", min_value=15.0, max_value=45.0,
        value=st.session_state.edited_temp, step=0.1, key="temp_input"
    )
with edit_col3:
    hum_now = st.number_input(
        "Room Humidity (%)", min_value=20.0, max_value=100.0,
        value=st.session_state.edited_hum, step=0.5, key="hum_input"
    )

# Save edited values so they persist and Page 2 can use them
st.session_state.edited_gas = gas_now
st.session_state.edited_temp = temp_now
st.session_state.edited_hum = hum_now

# Determine Air Quality Status (Green, Yellow, Red)
if gas_now < 750:
    status_label = "GREEN - SAFE"
    status_color = "normal"
elif gas_now <= 950:
    status_label = "YELLOW - MODERATE"
    status_color = "off"
else:
    status_label = "RED - DANGER"
    status_color = "inverse"

if status_label == "GREEN - SAFE":
    st.success(f"Air Quality Status: {status_label} (Fresh indoor air)")
elif status_label == "YELLOW - MODERATE":
    st.warning(f"Air Quality Status: {status_label} (Moderate CO2/VOC level)")
else:
    st.error(f"Air Quality Status: {status_label} (High CO2/VOC detected!)")

# Display 3 main KPI cards
col1, col2, col3 = st.columns(3)
col1.metric("CO2 / VOC Gas", f"{gas_now:.1f} ppm", status_label, delta_color=status_color)
col2.metric("Room Temperature", f"{temp_now:.1f} °C")
col3.metric("Room Humidity", f"{hum_now:.1f} %")

st.divider()

# --- ALGAE HEALTH & MAINTENANCE TRACKER ---
st.subheader("Microalgae Health & Maintenance Tracker")

total_day = (row_index // 24) + 1
culture_age = total_day - st.session_state.maintenance_start_day + 1
if culture_age < 1:
    culture_age = 1

if culture_age <= 7:
    growth_phase = "Adaptation Phase (Lag)"
elif culture_age <= 21:
    growth_phase = "Peak Photosynthesis Phase"
else:
    growth_phase = "Mature / Harvest Ready"

if 20.0 <= temp_now <= 30.0:
    algae_health = "Healthy (Optimal Temp)"
else:
    algae_health = "Stress Warning (Check Temp)"

days_remaining = st.session_state.maint_cycle_days - culture_age

m_col1, m_col2, m_col3 = st.columns(3)
m_col1.metric("Culture Age & Growth Phase", f"Day {culture_age}", growth_phase)
m_col2.metric("Algae Environment Health", algae_health, f"Room Temp: {temp_now:.1f} °C")

if days_remaining > 0:
    m_col3.metric("Next Nutrient / Water Top-Up", f"In {days_remaining} Days", f"Cycle: Every {st.session_state.maint_cycle_days} days")
else:
    m_col3.metric("Next Nutrient / Water Top-Up", "DUE NOW", "Replace nutrient / top up water", delta_color="inverse")

if st.button("Record Maintenance Completed (Reset Cycle)"):
    st.session_state.maintenance_start_day = total_day
    log_msg = f"[{current_time_str}] MAINTENANCE COMPLETED: Algae water/nutrient cycle reset on Day {total_day}."
    st.session_state.alert_logs.append(log_msg)
    st.success("Maintenance recorded! Algae culture cycle has been reset to Day 1.")
    st.rerun()

# --- TELEGRAM ALERTS ---
# YELLOW and RED: sent once when status changes. GREEN: never sent.
# Maintenance: sent once when it becomes due.
memory = get_alert_memory()

if status_label != memory["status"]:
    memory["status"] = status_label

    if status_label == "YELLOW - MODERATE":
        log_msg = f"[{current_time_str}] {status_label}: Gas {gas_now:.1f} ppm | Temp {temp_now:.1f} °C | Humidity {hum_now:.1f}%"
        text = (
            f"AIR QUALITY WARNING ({status_label})\n"
            f"Time: {current_time_str}\n"
            f"CO2 / VOC Gas: {gas_now:.1f} ppm\n"
            f"Temperature: {temp_now:.1f} °C\n"
            f"Humidity: {hum_now:.1f} %\n\n"
            f"{YELLOW_ACTION}"
        )
        st.session_state.alert_logs.append(log_msg)
        send_telegram(text)

    elif status_label == "RED - DANGER" and st.session_state.enable_red_alert:
        log_msg = f"[{current_time_str}] {status_label}: Gas {gas_now:.1f} ppm | Temp {temp_now:.1f} °C | Humidity {hum_now:.1f}%"
        text = (
            f"AIR QUALITY ALERT ({status_label})\n"
            f"Time: {current_time_str}\n"
            f"CO2 / VOC Gas: {gas_now:.1f} ppm\n"
            f"Temperature: {temp_now:.1f} °C\n"
            f"Humidity: {hum_now:.1f} %\n\n"
            f"{RED_ACTION}"
        )
        st.session_state.alert_logs.append(log_msg)
        send_telegram(text)

maint_due = days_remaining <= 0
if maint_due != memory["maint_due"]:
    memory["maint_due"] = maint_due
    if maint_due and st.session_state.enable_maint_alert:
        maint_msg = f"ALGAE MAINTENANCE DUE! Culture reached Day {culture_age}. Please top up distilled water / nutrients."
        st.session_state.alert_logs.append(f"[{current_time_str}] {maint_msg}")
        send_telegram(maint_msg)

st.divider()

# Past 24 hours trend charts
st.subheader("Past 24 Hours Trend")
recent_24h = data.iloc[row_index - 23 : row_index + 1].copy()
recent_24h.loc[recent_24h.index[-1], "mq135_gas_ppm"] = gas_now
recent_24h.loc[recent_24h.index[-1], "temp_c"] = temp_now
recent_24h.loc[recent_24h.index[-1], "humidity"] = hum_now
recent_24h = recent_24h.set_index("timestamp")

chart_col1, chart_col2 = st.columns(2)
with chart_col1:
    st.write("**CO2 / VOC Gas Concentration (ppm)**")
    st.line_chart(recent_24h["mq135_gas_ppm"])
with chart_col2:
    st.write("**Temperature (°C) & Humidity (%)**")
    st.line_chart(recent_24h[["temp_c", "humidity"]])
