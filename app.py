import streamlit as st
import pandas as pd
import numpy as np
import requests
import threading
from datetime import datetime

# ==========================================
# PASTE YOUR TELEGRAM BOT TOKEN & CHAT ID HERE
# ==========================================
TELEGRAM_TOKEN = "9266746305:AAGi4vJ6tcB6I8hZ-RtZeuPivmFgb5t4TfM"
TELEGRAM_CHAT_ID = "830907083"
# ==========================================

# 1. PAGE SETUP
st.set_page_config(
    page_title="Algae Air Purifier | Realtime Monitor",
    page_icon="🌿",
    layout="wide"
)

# 2. INITIALIZE SESSION STATE
if "ready" not in st.session_state:
    st.session_state.ready = True
    st.session_state.use_firebase = False
    st.session_state.firebase_url = "https://firebasedatabase.app"
    st.session_state.mode = "Auto"
    st.session_state.exhaust_fan = False
    st.session_state.algae_led = 40
    st.session_state.gas_limit = 1000
    st.session_state.telegram_on = True
    st.session_state.bot_token = TELEGRAM_TOKEN.strip()
    st.session_state.chat_id = TELEGRAM_CHAT_ID.strip()
    st.session_state.gas_now = 650.0
    st.session_state.temp_now = 25.0
    st.session_state.hum_now = 58.0
    st.session_state.logs = []
    st.session_state.last_state = None

# 3. HELPER FUNCTIONS
def _post_telegram(url, payload):
    try:
        res = requests.post(url, json=payload, timeout=10)
        if res.status_code != 200:
            print(f"Telegram gagal ({res.status_code}): {res.text}")
    except Exception as e:
        print(f"Telegram error: {e}")

def send_telegram(message):
    token = st.session_state.bot_token
    chat_id = st.session_state.chat_id
    if st.session_state.telegram_on and token != "" and chat_id != "" and "PASTE_YOUR" not in token:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {"chat_id": chat_id, "text": message, "disable_notification": False}
        threading.Thread(target=_post_telegram, args=(url, payload), daemon=True).start()

def build_60m_window(gas_val, temp_val, hum_val, led_val):
    start_gas = 450.0 if gas_val > 500 else gas_val
    gas_series = np.linspace(start_gas, gas_val, 60)
    return [
        {
            "mq135_gas_ppm": float(g),
            "temp_c": float(temp_val),
            "humidity": float(hum_val),
            "algae_led_pct": int(led_val)
        }
        for g in gas_series
    ]

# 4. SIDEBAR MENU
with st.sidebar:
    st.title("🌿 Algae Air Purifier")
    st.write("FYP Project: Small Bedroom IAQ")
    st.divider()

    st.session_state.use_firebase = st.toggle("🌐 Sync Live from Firebase (ESP32)", value=st.session_state.use_firebase)
    if st.session_state.use_firebase:
        if st.button("🔄 Refresh Live Data"):
            st.rerun()

# ================= PAGE 1: REALTIME MONITOR =================
st.title("📡 Page 1: Bedroom Realtime Monitor")

# 5. EDITABLE LIVE SENSOR PANEL (OR FIREBASE FETCH)
if st.session_state.use_firebase:
    try:
        res = requests.get(st.session_state.firebase_url, timeout=5).json()
        st.session_state.gas_now = float(res.get("mq135_gas_ppm", st.session_state.gas_now))
        st.session_state.temp_now = float(res.get("temp_c", st.session_state.temp_now))
        st.session_state.hum_now = float(res.get("humidity", st.session_state.hum_now))
        st.caption("🟢 Connected to Firebase Realtime Database (ESP32)")
    except:
        st.error("⚠️ Failed to fetch from Firebase. Switch off Firebase Sync to edit values manually.")
else:
    # Seed widget sekali sahaja
    for widget_key, src_key in [("gas_input", "gas_now"), ("temp_input", "temp_now"), ("hum_input", "hum_now")]:
        if widget_key not in st.session_state:
            st.session_state[widget_key] = float(st.session_state[src_key])

    with st.expander("✏️ Edit Live Sensor Values (Realtime Test / Demo)", expanded=True):
        edit_c1, edit_c2, edit_c3 = st.columns(3)
        with edit_c1:
            st.number_input(
                "Edit MQ-135 Gas (ppm):", min_value=400.0, max_value=2000.0,
                step=25.0, key="gas_input"
            )
        with edit_c2:
            st.number_input(
                "Edit Temperature (°C):", min_value=15.0, max_value=40.0,
                step=0.5, key="temp_input"
            )
        with edit_c3:
            st.number_input(
                "Edit Humidity (%):", min_value=20.0, max_value=95.0,
                step=1.0, key="hum_input"
            )

    st.session_state.gas_now = st.session_state.gas_input
    st.session_state.temp_now = st.session_state.temp_input
    st.session_state.hum_now = st.session_state.hum_input

gas_now = st.session_state.gas_now
temp_now = st.session_state.temp_now
hum_now = st.session_state.hum_now
time_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# 6. DETERMINE AIR QUALITY ZONE (GREEN / YELLOW / RED)
if gas_now >= st.session_state.gas_limit:
    current_level = "RED"
elif gas_now >= 750:
    current_level = "YELLOW"
else:
    current_level = "GREEN"

# Auto Mode Hardware Control
if st.session_state.mode == "Auto":
    if current_level == "RED":
        st.session_state.exhaust_fan = True
        st.session_state.algae_led = 100
    elif current_level == "YELLOW":
        st.session_state.exhaust_fan = False
        st.session_state.algae_led = 75
    else:
        st.session_state.exhaust_fan = False
        st.session_state.algae_led = 40

# Send control status back to Firebase if synced
if st.session_state.use_firebase:
    try:
        requests.patch(st.session_state.firebase_url, json={
            "exhaust_fan": st.session_state.exhaust_fan,
            "algae_led_pct": st.session_state.algae_led
        }, timeout=3)
    except:
        pass

# 7. UPDATE HISTORY, LOG & TELEGRAM (NOTIFY ON EVERY NEW YELLOW/RED READING)
current_state = (gas_now, temp_now, hum_now, st.session_state.algae_led)
if st.session_state.last_state != current_state:
    st.session_state.history_list = build_60m_window(gas_now, temp_now, hum_now, st.session_state.algae_led)
    st.session_state.last_state = current_state

    new_record = {
        "Timestamp": time_now,
        "Status": current_level,
        "MQ-135 Gas (ppm)": round(gas_now, 1),
        "Temperature (°C)": round(temp_now, 1),
        "Humidity (%)": round(hum_now, 1),
        "Exhaust Fan": "ON" if st.session_state.exhaust_fan else "OFF",
        "Algae LED (%)": st.session_state.algae_led
    }
    st.session_state.logs.append(new_record)

    fan_text = "ON" if st.session_state.exhaust_fan else "OFF"
    if current_level == "YELLOW":
        send_telegram(
            f"⚠️ YELLOW ALERT: MODERATE AIR QUALITY\n"
            f"MQ-135 Gas: {gas_now:.1f} ppm (750 - {st.session_state.gas_limit - 1} ppm)\n"
            f"Room Temp: {temp_now}°C | Humidity: {hum_now}%\n"
            f"Exhaust Fan: {fan_text} | Algae LED: {st.session_state.algae_led}%"
        )
    elif current_level == "RED":
        send_telegram(
            f"🚨🚨 RED ALERT: POLLUTED / STUFFY AIR! 🚨🚨\n"
            f"MQ-135 Gas: {gas_now:.1f} ppm (Exceeded {st.session_state.gas_limit} ppm)\n"
            f"Room Temp: {temp_now}°C | Humidity: {hum_now}%\n"
            f"Action: Exhaust Fan {fan_text} & Algae LED at {st.session_state.algae_led}%!"
        )

# 8. STATUS BANNER & LIVE METRIC CARDS
st.write(f"**Last Updated:** {time_now} | **Control Mode:** {st.session_state.mode}")

if current_level == "GREEN":
    st.success(f"✅ FRESH AIR ({gas_now:.1f} ppm) — Bedroom air quality is healthy and comfortable.")
elif current_level == "YELLOW":
    st.warning(f"⚠️ MODERATE AIR ({gas_now:.1f} ppm) — Algae air purifier is actively absorbing gas.")
else:
    st.error(f"🚨 STUFFY / POLLUTED AIR ({gas_now:.1f} ppm) — High gas level! Active ventilation required.")

col1, col2, col3 = st.columns(3)
col1.metric("💨 MQ-135 Gas (CO₂ + VOC)", f"{gas_now:.1f} ppm")
col2.metric("🌡️ Room Temp (DHT11)", f"{temp_now:.1f} °C")
col3.metric("💧 Humidity (DHT11)", f"{hum_now:.1f} %")

st.subheader("🔌 Current Device Status")
dev_col1, dev_col2 = st.columns(2)
dev_col1.info(f"🌀 **Exhaust Fan:** {'RUNNING (ON)' if st.session_state.exhaust_fan else 'STANDBY (OFF)'}")
dev_col2.info(f"💡 **Algae Photosynthesis LED:** {st.session_state.algae_led}%")

st.subheader("📈 Realtime MQ-135 Gas Trend")
if len(st.session_state.logs) > 1:
    live_chart_df = pd.DataFrame(st.session_state.logs).set_index("Timestamp")[["MQ-135 Gas (ppm)"]]
    st.line_chart(live_chart_df)
else:
    st.info("Change the sensor values above to see the realtime trend chart update automatically.")