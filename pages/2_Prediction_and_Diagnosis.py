import numpy as np
import pandas as pd
import streamlit as st

from utils import apply_dashboard_style, air_quality_status, get_action

st.set_page_config(page_title="Prediction", page_icon="📈", layout="wide")
apply_dashboard_style()

st.markdown(
    """
    <div class="hero">
        <h1>Prediction and Diagnosis</h1>
        <p>Forecast, diagnosis and recovery time.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

reading = st.session_state.get("latest_sensor_reading")
result = st.session_state.get("latest_inference")

if reading is None or result is None:
    st.info("Submit a sensor reading first.")
    st.stop()

time_now = pd.Timestamp(reading["submitted_at"])
forecast = np.asarray(result["forecast"], dtype=float).reshape(-1)

st.subheader("24-hour Gas Forecast")
hours = [time_now + pd.Timedelta(hours=n) for n in range(1, 25)]
chart = pd.DataFrame({"Predicted gas (ppm)": forecast}, index=hours)
st.line_chart(chart, height=350)

hour = st.slider("Select forecast hour", 1, 24, 1)
st.metric("Forecast at +" + str(hour) + " hour", f"{forecast[hour - 1]:.1f} ppm")

peak = int(np.argmax(forecast))
peak_value = float(forecast[peak])
st.write(f"Highest forecast: {peak_value:.1f} ppm at hour +{peak + 1}.")

st.divider()
st.subheader("Pollution Diagnosis")
st.metric("Predicted category", result["cause_name"])
st.metric("Confidence", f"{result['confidence']:.1f}%")

prob = np.asarray(result["cause_probabilities"], dtype=float)
names = list(result["cause_classes"])
if len(prob) == len(names):
    chart_data = pd.DataFrame({"Confidence (%)": prob * 100}, index=names)
    st.bar_chart(chart_data, horizontal=True)

st.divider()
st.subheader("Recovery Time")
st.metric("Estimated recovery time", f"{result['recovery_minutes']:.1f} minutes")

st.divider()
st.subheader("Recommended Actions")
status, kind, msg = air_quality_status(peak_value)
if kind == "success":
    st.success(status + " - " + msg)
elif kind == "warning":
    st.warning(status + " - " + msg)
else:
    st.error(status + " - " + msg)

for item in get_action(peak_value, result["cause_name"]):
    st.write("- " + item)

with st.expander("View all 24 forecast values"):
    table = pd.DataFrame({
        "Hour": [f"+{n}h" for n in range(1, 25)],
        "Time": hours,
        "Gas forecast (ppm)": forecast,
    })
    st.dataframe(table, use_container_width=True, hide_index=True)
