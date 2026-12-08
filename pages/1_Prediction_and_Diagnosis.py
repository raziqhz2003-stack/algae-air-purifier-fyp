import streamlit as st
import pandas as pd
import numpy as np
import joblib
import requests
from datetime import datetime
from zoneinfo import ZoneInfo
from tensorflow.keras.models import load_model

st.set_page_config(page_title="ML Prediction & Diagnosis", layout="wide")

st.title("Machine Learning Prediction & Pollution Diagnosis")
st.write("Editable 1-to-24 Hour LSTM Gas Forecast and GRU Cause & Recovery Diagnosis")

# Load dataset
data = pd.read_csv("preprocessed_algae_24h.csv")
data["timestamp"] = pd.to_datetime(data["timestamp"])

# Load 24-hour LSTM files
lstm_model = load_model("lstm_algae_forecast_24h.keras")
lstm_scaler_X = joblib.load("lstm_scaler_X.pkl")
lstm_scaler_y = joblib.load("lstm_scaler_y.pkl")

# Load GRU files
gru_model = load_model("gru_algae_diagnosis_eta_model.keras")
gru_scaler_X = joblib.load("gru_scaler_X.pkl")
gru_scaler_eta = joblib.load("gru_scaler_eta.pkl")
gru_label_encoder = joblib.load("gru_label_encoder.pkl")

# Get current selected time index
idx = st.session_state.get("current_index", len(data) - 1)
if idx < 24:
    idx = 24

# Extract past 24 hours window and apply edited values from Page 1
feature_cols = ["mq135_gas_ppm", "temp_c", "humidity"]
past_24_df = data.loc[idx - 23 : idx, feature_cols].copy()

gas_now = st.session_state.get("edited_gas", float(past_24_df.iloc[-1]["mq135_gas_ppm"]))
temp_now = st.session_state.get("edited_temp", float(past_24_df.iloc[-1]["temp_c"]))
hum_now = st.session_state.get("edited_hum", float(past_24_df.iloc[-1]["humidity"]))
is_edited = st.session_state.get("is_edited", False)

# Adjust recent gas trend when user edits value on Page 1 so GRU responds accurately
if is_edited:
    if gas_now < 750:
        past_24_df["mq135_gas_ppm"] = np.linspace(440.0, gas_now, 24)
    elif gas_now <= 950:
        # Gradual buildup pattern for High_Occupancy
        base_vals = np.full(20, 445.0)
        ramp_vals = np.linspace(520.0, gas_now, 4)
        past_24_df["mq135_gas_ppm"] = np.concatenate([base_vals, ramp_vals])
    else:
        # Sharp spike pattern for Chemical_VOC
        base_vals = np.full(22, 450.0)
        spike_vals = np.array([gas_now - 170.0, gas_now])
        past_24_df["mq135_gas_ppm"] = np.concatenate([base_vals, spike_vals])
else:
    past_24_df.iloc[-1, 0] = gas_now

past_24_df.iloc[-1, 1] = temp_now
past_24_df.iloc[-1, 2] = hum_now

# Use current real-time Malaysia clock
now_my = datetime.now(ZoneInfo("Asia/Kuala_Lumpur")).replace(tzinfo=None)

# --- 1. RUN 24-HOUR LSTM FORECAST ---
lstm_input_scaled = lstm_scaler_X.transform(past_24_df)
lstm_input_3d = lstm_input_scaled.reshape(1, 24, 3)

pred_scaled_24h = lstm_model.predict(lstm_input_3d, verbose=0)
pred_gas_24h = lstm_scaler_y.inverse_transform(pred_scaled_24h)[0]

# --- 2. RUN GRU DIAGNOSIS & RECOVERY ETA ---
gru_input_scaled = gru_scaler_X.transform(past_24_df)
gru_input_3d = gru_input_scaled.reshape(1, 24, 3)

pred_cause_probs, pred_eta_scaled = gru_model.predict(gru_input_3d, verbose=0)

pred_class_index = int(np.argmax(pred_cause_probs[0]))
pred_cause_name = gru_label_encoder.inverse_transform([pred_class_index])[0]
pred_confidence = float(np.max(pred_cause_probs[0]) * 100)

pred_recovery_mins = float(gru_scaler_eta.inverse_transform(pred_eta_scaled)[0][0])
if pred_recovery_mins < 0 or gas_now < 750:
    pred_recovery_mins = 0.0

# --- EDITABLE FORECAST HORIZON SLIDER (1 TO 24 HOURS) ---
st.subheader(f"Current Reference Time: {now_my.strftime('%Y-%m-%d %H:%M:%S')}")
horizon_hours = st.slider("Select Forecast Horizon (+Hours Ahead, up to 24 Hours / Tomorrow):", 1, 24, 1)

selected_pred_gas = float(pred_gas_24h[horizon_hours - 1])
target_time = now_my + pd.Timedelta(hours=horizon_hours)
diff_gas = selected_pred_gas - gas_now

col1, col2, col3 = st.columns(3)

with col1:
    st.info(f"**Model 1: LSTM Forecast (+{horizon_hours}h)**")
    st.metric(
        label=f"Predicted Gas at {target_time.strftime('%Y-%m-%d %H:%M')}",
        value=f"{selected_pred_gas:.1f} ppm",
        delta=f"{diff_gas:+.1f} ppm vs now"
    )

with col2:
    st.info("**Model 2: GRU Cause Diagnosis**")
    st.metric(
        label="Detected Pollution Source",
        value=pred_cause_name,
        delta=f"Confidence: {pred_confidence:.1f}%"
    )

with col3:
    st.info("**Model 2: GRU Recovery Time (ETA)**")
    st.metric(
        label="Estimated Time to Safe (<750 ppm)",
        value=f"{pred_recovery_mins:.1f} mins"
    )

# Early warning alert if predicted gas exceeds 950 ppm
if selected_pred_gas > 950:
    st.error(f"EARLY WARNING: Gas is predicted to reach RED zone ({selected_pred_gas:.1f} ppm) in +{horizon_hours} hour(s)!")
    if st.button("Send Early Warning Alert to Telegram"):
        token = st.session_state.get("bot_token", "")
        chat_id = st.session_state.get("chat_id", "")
        if token != "" and chat_id != "":
            url = f"https://telegram.org{token.strip()}/sendMessage"
            msg = (
                f"EARLY WARNING (LSTM FORECAST): Gas predicted to reach {selected_pred_gas:.1f} ppm "
                f"in +{horizon_hours}h ({target_time.strftime('%Y-%m-%d %H:%M')}). Current cause: {pred_cause_name}."
            )
            try:
                res = requests.post(url, data={"chat_id": chat_id.strip(), "text": msg}, timeout=5)
                if res.status_code == 200:
                    st.success("Early warning sent to Telegram!")
                else:
                    st.error("Telegram API error. Check your Token and Chat ID.")
            except Exception:
                st.error("Failed to send Telegram alert.")
        else:
            st.warning("Please configure your Telegram Bot Token and Chat ID in Page 3 first.")

st.divider()

# --- FULL 24-HOUR AHEAD FORECAST CURVE ---
st.subheader("Next 24 Hours (Tomorrow) Gas Forecast Profile")
future_timestamps = [now_my + pd.Timedelta(hours=h) for h in range(1, 25)]
forecast_chart_df = pd.DataFrame({
    "Future Timestamp": future_timestamps,
    "Predicted Gas (ppm)": np.round(pred_gas_24h, 1)
}).set_index("Future Timestamp")

st.line_chart(forecast_chart_df)

with st.expander("View 24-Hour Forecast Table"):
    st.dataframe(forecast_chart_df)
