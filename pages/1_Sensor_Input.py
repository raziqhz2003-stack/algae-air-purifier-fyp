import pandas as pd
import streamlit as st

from utils import (
    apply_dashboard_style, load_dataset, build_inference_window,
    run_model_inference, malaysia_now, air_quality_status,
    get_action, send_telegram_message
)

st.set_page_config(page_title="Sensor Input", page_icon="🧪", layout="wide")
apply_dashboard_style()

st.markdown(
    """
    <div class="hero">
        <h1>Sensor Input</h1>
        <p>Enter the sensor readings and click submit.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

data = load_dataset()
last_row = len(data) - 1

if "input_reference_index" not in st.session_state:
    st.session_state.input_reference_index = last_row

row = st.slider(
    "Select reference data",
    min_value=23,
    max_value=last_row,
    value=st.session_state.input_reference_index,
)
st.session_state.input_reference_index = row

ref = data.iloc[row]

with st.form("input_form"):
    gas = st.number_input(
        "Gas Reading (ppm)", min_value=0.0, max_value=5000.0,
        value=float(ref["mq135_gas_ppm"]), step=1.0
    )
    temp = st.number_input(
        "Temperature (°C)", min_value=-10.0, max_value=80.0,
        value=float(ref["temp_c"]), step=0.1
    )
    humidity = st.number_input(
        "Humidity (%)", min_value=0.0, max_value=100.0,
        value=float(ref["humidity"]), step=0.5
    )
    send = st.form_submit_button("Submit Reading", type="primary")

if send:
    now = malaysia_now().replace(tzinfo=None)
    new_reading = {
        "mq135_gas_ppm": gas,
        "temp_c": temp,
        "humidity": humidity,
        "submitted_at": now.isoformat(sep=" ", timespec="seconds"),
        "source": "Manual input",
    }

    history = build_inference_window(data, row, new_reading, now)

    with st.spinner("Running predictions..."):
        result = run_model_inference(history)

    st.session_state.latest_sensor_reading = new_reading
    st.session_state.latest_inference = result

    status, kind, msg = air_quality_status(gas)
    peak = float(max(result["forecast"]))
    peak_status, peak_kind, peak_msg = air_quality_status(peak)

    warning = kind != "success" or peak_kind != "success"

    if warning:
        level = "RED" if kind == "error" or peak_kind == "error" else "YELLOW"
        note = (
            f"{level} WARNING\n"
            f"Time: {now}\n"
            f"Gas: {gas:.1f} ppm\n"
            f"Temperature: {temp:.1f} C\n"
            f"Humidity: {humidity:.1f}%\n"
            f"Diagnosis: {result['cause_name']}\n"
            f"Recovery Time: {result['recovery_minutes']:.1f} minutes\n"
            f"Forecast peak: {peak:.1f} ppm"
        )
        sent, message = send_telegram_message(note)
        st.session_state.alert_logs.append(str(now) + " | " + message)

    st.success("Reading saved and results are ready.")

    a, b, c = st.columns(3)
    a.metric("Next hour gas forecast", f"{float(result['forecast'][0]):.1f} ppm")
    b.metric("Pollution Diagnosis", result["cause_name"])
    c.metric("Recovery Time", f"{result['recovery_minutes']:.1f} min")

    st.subheader("Recommended Actions")
    for item in get_action(gas, result["cause_name"]):
        st.write("- " + item)

    if warning:
        if sent:
            st.warning("This reading needs attention. A Telegram alert was sent.")
        else:
            st.warning("This reading needs attention. " + message)
    else:
        st.info("The reading looks normal.")

st.divider()
st.subheader("Latest Reading")
if st.session_state.get("latest_sensor_reading") is None:
    st.write("No new reading yet.")
else:
    st.json(st.session_state.latest_sensor_reading)
