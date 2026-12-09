from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import os

import joblib
import numpy as np
import pandas as pd
import streamlit as st
from tensorflow.keras.models import load_model

# Files used by the dashboard
BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "preprocessed_algae_24h.csv"

FEATURES = ["mq135_gas_ppm", "temp_c", "humidity"]


def apply_dashboard_style():
    st.markdown(
        """
        <style>
        .block-container {padding-top: 1.5rem; padding-bottom: 2rem; max-width: 1450px;}
        [data-testid="stMetric"] {
            background: var(--secondary-background-color);
            border: 1px solid rgba(120, 140, 140, .2);
            padding: 15px; border-radius: 12px;
        }
        .hero {
            padding: 1.3rem 1.5rem; border-radius: 16px;
            background: linear-gradient(115deg, #103d3a, #278675);
            color: white; margin-bottom: 1rem;
        }
        .hero h1 {color: white; margin: 0 0 .3rem 0;}
        .hero p {color: #d9eee9; margin: 0;}
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(show_spinner=False)
def load_dataset():
    data = pd.read_csv(DATA_FILE)
    data["timestamp"] = pd.to_datetime(data["timestamp"])

    for name in FEATURES:
        data[name] = pd.to_numeric(data[name], errors="coerce")

    data = data.dropna(subset=["timestamp"] + FEATURES)
    data = data.reset_index(drop=True)

    if len(data) < 24:
        raise ValueError("Need at least 24 rows in the CSV.")

    return data


@st.cache_resource(show_spinner=False)
def load_ml_assets():
    files = [
        "lstm_algae_forecast_24h.keras",
        "lstm_scaler_X.pkl",
        "lstm_scaler_y.pkl",
        "gru_algae_diagnosis_eta_model.keras",
        "gru_scaler_X.pkl",
        "gru_scaler_eta.pkl",
        "gru_label_encoder.pkl",
    ]

    for name in files:
        if not (BASE_DIR / name).exists():
            raise FileNotFoundError("Missing file: " + name)

    assets = {}
    assets["lstm_model"] = load_model(BASE_DIR / files[0], compile=False)
    assets["lstm_scaler_X"] = joblib.load(BASE_DIR / files[1])
    assets["lstm_scaler_y"] = joblib.load(BASE_DIR / files[2])
    assets["gru_model"] = load_model(BASE_DIR / files[3], compile=False)
    assets["gru_scaler_X"] = joblib.load(BASE_DIR / files[4])
    assets["gru_scaler_eta"] = joblib.load(BASE_DIR / files[5])
    assets["gru_label_encoder"] = joblib.load(BASE_DIR / files[6])

    return assets


def build_inference_window(data, row_index, new_reading, submitted_at=None):
    start = row_index - 23
    history = data.iloc[start:row_index + 1][FEATURES].copy()
    history = history.reset_index(drop=True)

    values = []
    for name in FEATURES:
        values.append(float(new_reading[name]))

    history.loc[23, FEATURES] = values

    times = data.iloc[start:row_index + 1]["timestamp"].tolist()
    if submitted_at is not None:
        times[-1] = pd.Timestamp(submitted_at)

    history.index = pd.DatetimeIndex(times, name="timestamp")
    return history


def run_model_inference(history):
    assets = load_ml_assets()
    sensor_values = history[FEATURES].astype(float)

    # Make the 24-hour gas forecast
    x = assets["lstm_scaler_X"].transform(sensor_values)
    x = x.reshape(1, 24, len(FEATURES))
    y = assets["lstm_model"].predict(x, verbose=0)
    y = np.asarray(y, dtype=float).reshape(1, -1)
    forecast = assets["lstm_scaler_y"].inverse_transform(y)[0]

    # Get the diagnosis and recovery time
    x2 = assets["gru_scaler_X"].transform(sensor_values)
    x2 = x2.reshape(1, 24, len(FEATURES))
    result = assets["gru_model"].predict(x2, verbose=0)

    if isinstance(result, dict):
        names = list(result.keys())
        cause_output = result[names[0]]
        eta_output = result[names[1]]
    else:
        cause_output = result[0]
        eta_output = result[1]

    probs = np.asarray(cause_output).reshape(-1)
    encoder = assets["gru_label_encoder"]
    best = int(np.argmax(probs))
    cause = encoder.inverse_transform([best])[0]

    eta = np.asarray(eta_output).reshape(1, -1)
    minutes = assets["gru_scaler_eta"].inverse_transform(eta)[0, 0]

    return {
        "history": history.copy(),
        "forecast": forecast,
        "cause_name": str(cause),
        "cause_probabilities": probs,
        "cause_classes": encoder.classes_.tolist(),
        "confidence": float(probs[best] * 100),
        "recovery_minutes": float(minutes),
    }


def air_quality_status(gas):
    if gas < 750:
        return "GREEN", "success", "The reading is within the normal range."
    if gas <= 950:
        return "YELLOW", "warning", "The reading is elevated. Check the room and airflow."
    return "RED", "error", "The reading is high. Check the area and follow safety procedures."


def get_action(gas, cause):
    actions = []

    if gas < 750:
        actions.append("Continue routine monitoring.")
        actions.append("Make sure the sensor is working properly.")
    elif gas <= 950:
        actions.append("Check ventilation and airflow.")
        actions.append("Check for possible gas sources or unusual smells.")
        actions.append("Take another reading to see whether the value keeps increasing.")
    else:
        actions.append("Pay attention to this warning.")
        actions.append("Check the area and improve ventilation if it is safe to do so.")
        actions.append("Follow the workplace or laboratory safety procedure.")
        actions.append("Check the sensor if the reading seems unusual.")

    if cause != "":
        actions.append("Check the displayed cause and compare it with the actual conditions.")

    return actions


def telegram_credentials():
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "")

    try:
        token = st.secrets.get("TELEGRAM_BOT_TOKEN", token)
        chat_id = st.secrets.get("TELEGRAM_CHAT_ID", chat_id)
    except Exception:
        pass

    return str(token).strip(), str(chat_id).strip()


def send_telegram_message(message):
    import requests

    token, chat_id = telegram_credentials()
    if not token or not chat_id:
        return False, "Telegram is not configured."

    url = "https://api.telegram.org/bot" + token + "/sendMessage"
    try:
        reply = requests.post(
            url,
            data={"chat_id": chat_id, "text": message},
            timeout=10,
        )
        if reply.ok:
            return True, "Telegram message sent."
        return False, "Telegram could not send the message. Check the bot token and chat ID."
    except requests.RequestException:
        return False, "Telegram connection failed."


def malaysia_now():
    return datetime.now(ZoneInfo("Asia/Kuala_Lumpur"))
