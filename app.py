import pandas as pd
import streamlit as st

from utils import (
    apply_dashboard_style, load_dataset, malaysia_now,
    air_quality_status, get_action
)

st.set_page_config(
    page_title="Air Quality Dashboard",
    page_icon="🌿",
    layout="wide",
)

apply_dashboard_style()

st.session_state.setdefault("alert_logs", [])
st.session_state.setdefault("latest_sensor_reading", None)
st.session_state.setdefault("latest_inference", None)

st.markdown(
    """
    <div class="hero">
        <h1>Air Quality Monitoring</h1>
        <p>Current Readings, forecast and system actions.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

try:
    data = load_dataset()
except Exception as e:
    st.error("Could not read the CSV file: " + str(e))
    st.stop()

reading = st.session_state.latest_sensor_reading
result = st.session_state.latest_inference

st.subheader("Current Readings")

if reading is None:
    ref = data.iloc[-1]
    gas = float(ref["mq135_gas_ppm"])
    temp = float(ref["temp_c"])
    humidity = float(ref["humidity"])
    st.info("No new reading yet. Showing the latest reading from the CSV file.")
else:
    gas = float(reading["mq135_gas_ppm"])
    temp = float(reading["temp_c"])
    humidity = float(reading["humidity"])
    st.caption("Last update: " + str(reading["submitted_at"]))

status, kind, msg = air_quality_status(gas)

a, b, c = st.columns(3)
a.metric("Gas Reading", f"{gas:.1f} ppm")
b.metric("Temperature", f"{temp:.1f} °C")
c.metric("Humidity", f"{humidity:.1f} %")

if kind == "success":
    st.success(status + " - " + msg)
elif kind == "warning":
    st.warning(status + " - " + msg)
else:
    st.error(status + " - " + msg)

st.divider()
st.subheader("Recommended Actions")

for item in get_action(gas, ""):
    st.write("- " + item)

st.divider()
st.subheader("Results")

if result is None:
    st.info("Results will appear after you submit a sensor reading.")
else:
    forecast = result["forecast"]
    peak = int(pd.Series(forecast).idxmax())
    peak_value = float(forecast[peak])

    a, b, c = st.columns(3)
    a.metric("Next hour gas forecast", f"{float(forecast[0]):.1f} ppm")
    b.metric("Pollution Diagnosis", result["cause_name"])
    c.metric("Recovery Time", f"{result['recovery_minutes']:.1f} min")

    st.caption(f"Highest forecast: {peak_value:.1f} ppm at hour +{peak + 1}")

    chart = pd.DataFrame(
        {"Gas forecast (ppm)": forecast},
        index=[f"+{n}h" for n in range(1, 25)],
    )
    st.line_chart(chart, height=300)

    st.subheader("Recommended Actions based on forecast")
    forecast_status, forecast_kind, forecast_msg = air_quality_status(peak_value)
    if forecast_kind == "success":
        st.success(forecast_status + " - " + forecast_msg)
    elif forecast_kind == "warning":
        st.warning(forecast_status + " - " + forecast_msg)
    else:
        st.error(forecast_status + " - " + forecast_msg)

    for item in get_action(peak_value, result["cause_name"]):
        st.write("- " + item)

    st.subheader("Pollution Diagnosis")
    st.write("Predicted category: " + result["cause_name"])
    st.write("Confidence: " + f"{result['confidence']:.1f}%")

    st.subheader("Recovery Time")
    st.write(f"Estimated time: {result['recovery_minutes']:.1f} minutes")

st.divider()
st.subheader("Recent Sensor History")
if result is not None:
    st.line_chart(result["history"], height=260)
else:
    st.line_chart(data.set_index("timestamp")[["mq135_gas_ppm", "temp_c", "humidity"]].tail(48))

st.caption("Updated: " + malaysia_now().strftime("%d %b %Y, %H:%M:%S"))
