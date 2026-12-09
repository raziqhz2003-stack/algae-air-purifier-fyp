AIR QUALITY MONITORING DASHBOARD - SIMPLE VERSION

SETUP
1. Extract the ZIP file.
2. Open a terminal in the project folder.
3. Install the required packages:
   pip install -r requirements.txt

4. Optional: Configure Telegram alerts.
   Create .streamlit/secrets.toml and add:

   TELEGRAM_BOT_TOKEN = "YOUR_NEW_TOKEN"
   TELEGRAM_CHAT_ID = "YOUR_CHAT_ID"

5. Run the dashboard:
   streamlit run app.py

PAGES
- app.py: Main dashboard
- 1_Sensor_Input.py: Enter sensor readings
- 2_Prediction_and_Diagnosis.py: 24-hour Gas Forecast, Pollution Diagnosis and Recovery Time
- 3_Settings_and_Logs.py: Telegram settings and logs
- utils.py: Shared functions for data, saved models, warning levels and actions

FUNCTIONS
- 24-hour gas forecast
- Pollution diagnosis
- Recovery-time estimate
- GREEN, YELLOW and RED warning levels
- Rule-based recommended actions
- Telegram alerts
- Sensor history and downloadable logs

IMPORTANT NOTES
- The existing trained models and scaler files are still used internally.
  The dashboard interface does not display the LSTM or GRU model names.
- The model input still uses MQ135 gas, temperature and humidity.
- The action messages are rule-based suggestions. They are not direct machine
  learning model outputs.
- The original warning thresholds are kept: below 750, 750-950, and above 950.
- Sensor readings and logs are stored in Streamlit session state.
- This is a manual-input test dashboard and is not connected to physical sensors.
- Do not upload a real Telegram token to GitHub. Keep it in secrets.toml.
