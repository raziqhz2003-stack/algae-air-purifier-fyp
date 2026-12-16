# algaSense
Run `pip install -r requirements.txt` then `streamlit run app.py` (Python 3.11). Deploy app.py on Streamlit Community Cloud. No training CSV included. Upload CSV with timestamp, mq135_ppm, temperature_c, humidity_pct, algae_led_status at five-minute intervals.

CO₂ estimate is an uncalibrated MQ135 proxy. LSTM trained horizon is 60 minutes; 15/30/45 minute estimates are linear interpolation, not validated forecasts. Original GRU recovery head is retained; cause head is hidden. Observed trend is a rule (±50 ppm over 12 readings), not GRU classification. Thresholds and Telegram settings are session-only; cloud secrets provide defaults. Notifications only on new uploads; reset clears all session data/settings and deduplication, not previously sent messages. No independent evaluation or live deployment test performed.

## Telegram setup (once per deployment)
Set TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID and ENABLE_TELEGRAM in Streamlit Community Cloud app Settings > Secrets. For local use copy .streamlit/secrets.example.toml to .streamlit/secrets.toml and fill values. Never commit the real secrets file. The dashboard only shows an ON/OFF toggle; it applies immediately for subsequent uploads and is session-only. Reset restores the ENABLE_TELEGRAM default without deleting server credentials.
