import streamlit as st
import pandas as pd
import numpy as np
import os
import joblib
import tensorflow as tf

st.set_page_config(page_title="Prediction & Diagnosis", page_icon="🧠", layout="wide")

if "ready" not in st.session_state:
    st.warning("Please open the main page (app) first.")
    st.stop()

st.title("🧠 Page 2: Prediction & Diagnosis (LSTM + GRU)")
st.write("Small bedroom air quality forecasting using your trained Deep Learning models.")

# 1. CHECK IF ALL 7 TRAINED FILES EXIST
required_files = [
    "lstm_algae_forecast_model.keras",
    "lstm_scaler_X.pkl",
    "lstm_scaler_y.pkl",
    "gru_algae_diagnosis_eta_model.keras",
    "gru_scaler_X.pkl",
    "gru_scaler_eta.pkl",
    "gru_label_encoder.pkl"
]

for file_name in required_files:
    if not os.path.exists(file_name):
        st.error(f"⚠️ File **`{file_name}`** not found! Please place it in the same folder as `app.py`.")
        st.stop()

# 2. LOAD ALL TRAINED MODELS & SCALERS (.keras & .pkl)
@st.cache_resource
def load_trained_models():
    lstm_model = tf.keras.models.load_model("lstm_algae_forecast_model.keras")
    lstm_scaler_X = joblib.load("lstm_scaler_X.pkl")
    lstm_scaler_y = joblib.load("lstm_scaler_y.pkl")
    
    gru_model = tf.keras.models.load_model("gru_algae_diagnosis_eta_model.keras")
    gru_scaler_X = joblib.load("gru_scaler_X.pkl")
    gru_scaler_eta = joblib.load("gru_scaler_eta.pkl")
    gru_encoder = joblib.load("gru_label_encoder.pkl")
    
    return lstm_model, lstm_scaler_X, lstm_scaler_y, gru_model, gru_scaler_X, gru_scaler_eta, gru_encoder

lstm_model, lstm_scaler_X, lstm_scaler_y, gru_model, gru_scaler_X, gru_scaler_eta, gru_encoder = load_trained_models()

# 3. SHOW SYNCED VALUES FROM PAGE 1
current_gas = st.session_state.gas_now
current_temp = st.session_state.temp_now
current_hum = st.session_state.hum_now
current_led = st.session_state.algae_led

st.info(
    f"🔗 **Synced Input from Page 1:** "
    f"MQ-135 Gas: **{current_gas:.1f} ppm** | "
    f"Temp: **{current_temp:.1f} °C** | "
    f"Humidity: **{current_hum:.1f} %** | "
    f"Algae LED: **{current_led}%**"
)

# 4. PREPARE 60 TIME-STEPS INPUT FROM REALTIME SESSION (Shape: 1, 60, 4)
features = ["mq135_gas_ppm", "temp_c", "humidity", "algae_led_pct"]
input_df = pd.DataFrame(st.session_state.history_list)
raw_data = input_df[features].values  # Shape: (60, 4)

# ================= PREDICTION 1: GRU MODEL (DIAGNOSIS & ETA) =================
gru_input = gru_scaler_X.transform(raw_data).reshape(1, 60, 4)
pred_cause_probs, pred_eta_scaled = gru_model.predict(gru_input, verbose=0)

class_idx = int(np.argmax(pred_cause_probs[0]))
detected_cause = gru_encoder.inverse_transform([class_idx])[0]
confidence_pct = float(np.max(pred_cause_probs[0]) * 100)
recovery_eta = max(0.0, float(gru_scaler_eta.inverse_transform(pred_eta_scaled)[0][0]))

# ================= PREDICTION 2: LSTM MODEL (+60M FORECAST) =================
lstm_input = lstm_scaler_X.transform(raw_data).reshape(1, 60, 4)
pred_gas_scaled = lstm_model.predict(lstm_input, verbose=0)
predicted_gas_60m = float(lstm_scaler_y.inverse_transform(pred_gas_scaled)[0][0])

# ================= DISPLAY MODEL OUTPUTS =================
st.subheader("1️⃣ Pollution Diagnosis & Recovery Time (GRU Model Output)")

col1, col2 = st.columns(2)
with col1:
    st.info(
        f"**Detected Pollution Cause:**\n"
        f"### {detected_cause}\n"
        f"GRU Model Confidence: **{confidence_pct:.1f}%**"
    )

with col2:
    st.metric(
        label="⏳ Estimated Air Recovery Time (GRU)",
        value=f"{recovery_eta:.1f} Mins",
        delta="Direct output from gru_algae_diagnosis_eta_model.keras"
    )

st.subheader("⚡ Recommended Quick Action")
if detected_cause != "Normal" and (current_gas >= st.session_state.gas_limit or recovery_eta > 25):
    st.error("🚨 **Immediate Action:** Active pollution detected. Keep **Exhaust Fan ON** and **Algae LED at 100%**.")
elif detected_cause != "Normal":
    st.warning("🌿 **Recommended Action:** Keep the bedroom door closed so the algae purifier can absorb the gas efficiently.")
else:
    st.success("✅ **Normal Status:** Bedroom air is clean and safe.")

st.divider()

st.subheader("2️⃣ Gas Level Forecast +60 Minutes Ahead (LSTM Model Output)")

st.metric(
    label="🔮 Predicted MQ-135 Gas (+60 Minutes)",
    value=f"{predicted_gas_60m:.1f} ppm",
    delta=f"{predicted_gas_60m - current_gas:+.1f} ppm compared to now",
    delta_color="inverse"
)

chart_df = pd.DataFrame({
    "Time Point": ["Current Reading (0m)", "LSTM Forecast (+60m)"],
    "MQ-135 Gas (ppm)": [current_gas, predicted_gas_60m]
}).set_index("Time Point")

st.bar_chart(chart_df)
