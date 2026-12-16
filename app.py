import io, hashlib, os, json
from html import escape
import streamlit as st
import plotly.express as px
import pandas as pd
import numpy as np
import joblib, requests
from core import ROOT, FEATURES, LABELS, read_data, windows, status
st.set_page_config(page_title='algaSense',page_icon='🌿',layout='wide')
@st.cache_resource
def load_models():
    from tensorflow import keras
    scaler=joblib.load(ROOT/'sensor_scaler.pkl')
    lstm=keras.models.load_model(ROOT/'lstm_forecast_model.keras',compile=False)
    path=ROOT/'gru_diagnosis_model.keras'
    gru=keras.models.load_model(path,compile=False)
    return scaler,lstm,gru

def analyze(raw):
    d=read_data(io.BytesIO(raw)); scaler,lstm,gru=load_models()
    X=windows(scaler.transform(d[FEATURES].to_numpy()))
    p=lstm.predict(X,verbose=0).reshape(-1)
    p=(p-scaler.min_[0])/scaler.scale_[0]
    if not np.isfinite(p).all(): raise ValueError('Invalid LSTM output.')
    d['status']=d.mq135_ppm.map(status)
    d['forecast_60m']=np.r_[np.full(11,np.nan),p]
    d['forecast_target_time']=d.timestamp+pd.Timedelta(minutes=60)
    if gru is not None:
        probs,eta=gru.predict(X,verbose=0)
        if probs.shape != (len(X),4) or eta.shape != (len(X),1) or not np.isfinite(probs).all() or not np.isfinite(eta).all(): raise ValueError('Invalid GRU output.')
        # Original classification head is intentionally not displayed: it predicts pollution causes, not trends.
        d['recovery_minutes']=np.r_[np.full(11,np.nan),eta.reshape(-1)*240]
    return d

def secret(key,default=''):
    try: return st.secrets.get(key,os.getenv(key,default))
    except Exception: return os.getenv(key,default)

def notify(d):
    r=d.iloc[-1]; s=r.status
    if s=='Good': return 'No notification — Good'
    if not st.session_state.telegram_enabled: return 'Telegram disabled'
    token=str(secret('TELEGRAM_BOT_TOKEN','')).strip(); chat=str(secret('TELEGRAM_CHAT_ID','')).strip()
    if not token or not chat: return 'Telegram not configured'
    msg=f'algaSense | {s}\nUploaded dataset (not live sensor)\nCO₂ proxy: {r.mq135_ppm:.1f} ppm\nDataset time: {r.timestamp}\n60-min forecast: {r.forecast_60m:.1f} ppm'
    if 'recovery_minutes' in d: msg+=f'\nRecovery estimate: {r.recovery_minutes:.1f} min'
    try:
        response=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':msg},timeout=10)
        return 'Telegram sent' if response.ok and response.json().get('ok') else 'Telegram failed'
    except (requests.RequestException,ValueError): return 'Telegram failed'

# Visual identity: inline vector icons, no external image assets.
ICONS={'alert':'<path d="M12 3 2 21h20L12 3zM12 9v5m0 3v1"/>','check':'<circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/>','leaf':'<path d="M4 20C3 9 10 3 21 3c0 11-5 18-15 16M3 22 16 9"/>','grid':'<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>','pulse':'<path d="M2 12h5l3-8 4 16 3-8h5"/>','trend':'<path d="m3 18 7-7 4 4 7-10M15 5h6v6"/>','brain':'<path d="M12 4v16M12 5C5 0 2 8 5 11c-5 5 1 11 7 8 6 3 12-3 7-8 3-3 0-11-7-6"/>','bell':'<path d="M5 17h14l-2-4V9a5 5 0 0 0-10 0v4zM10 21h4"/>','data':'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>','gear':'<circle cx="12" cy="12" r="4"/><path d="M12 2v4m0 12v4M2 12h4m12 0h4M5 5l3 3m8 8 3 3M5 19l3-3m8-8 3-3"/>','temp':'<path d="M9 14V5a3 3 0 0 1 6 0v9a5 5 0 1 1-6 0zM12 8v9"/>','drop':'<path d="M12 2C9 7 5 11 5 15a7 7 0 0 0 14 0c0-4-4-8-7-13z"/>','sun':'<circle cx="12" cy="12" r="5"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2"/>'}
def icon(name):
    return f'<svg width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>'
COLORS={'Good':('#087a51','#e1f7e9'),'Warning':('#b45309','#fff0d8'),'Critical':('#be303d','#ffe6e8')}
def tile(label,value,kind='leaf',state=None,detail=''):
    fg,bg=COLORS.get(state,('#17634c','#e7f5ed'))
    st.markdown(f'<div class="as-tile" style="--accent:{fg};--soft:{bg}"><div class="as-icon">{icon(kind)}</div><div class="as-label">{escape(str(label))}</div><div class="as-value">{escape(str(value))}</div><div class="as-detail">{escape(str(detail))}</div></div>',unsafe_allow_html=True)
st.markdown("""<style>
.stApp{background:linear-gradient(135deg,#dcefe1,#c5e3ce);color:#153e31}.block-container{max-width:1500px;padding-top:2.5rem;padding-bottom:5rem}h1,h2,h3{color:#123f30!important;letter-spacing:-.035em} [data-testid="stSidebar"]{background:linear-gradient(160deg,#103e31,#09291f);border-right:1px solid #235a44} [data-testid="stSidebar"] p,[data-testid="stSidebar"] label,[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2{color:#e3f5e9!important} [data-testid="stSidebar"] [role="radiogroup"]{gap:7px} [data-testid="stSidebar"] [role="radiogroup"] label{background:#ffffff0b;border:1px solid #ffffff19;border-radius:12px;padding:10px 12px;width:100%;transition:background .2s} [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:#267b58;border-color:#64c994} [data-testid="stSidebar"] [role="radiogroup"] label:hover{background:#ffffff20} [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"]{background:#e8f5ed;border-radius:14px} [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] *{color:#174b37!important}.as-brand{display:flex;gap:12px;align-items:center;margin:8px 0 24px;color:white}.as-brandmark{background:#b9f2cc;color:#0a6341;border-radius:18px;width:54px;height:54px;display:grid;place-items:center}.as-brandmark svg{width:34px;height:34px}.as-brand strong{font-size:25px;letter-spacing:-1px}.as-brand small{display:block;color:#a8cdb9;font-size:14px}.as-tile{background:#cce7d3;border:1px solid #dce9df;border-radius:19px;padding:18px;min-height:158px;box-shadow:0 5px 20px #174b3709;border-top:4px solid var(--accent);margin-bottom:10px}.as-icon{display:grid;place-items:center;width:43px;height:43px;border-radius:13px;background:var(--soft);color:var(--accent);margin-bottom:12px}.as-label{font-size:16px;color:#60776a;font-weight:600}.as-value{font-size:clamp(23px,2.1vw,32px);font-weight:750;color:var(--accent);line-height:1.2;overflow-wrap:anywhere;margin-top:5px}.as-detail{font-size:15px;color:#60776a;margin-top:8px}.as-banner{border-radius:20px;padding:24px;margin:12px 0 20px;display:flex;align-items:center;gap:20px;border:1px solid currentColor}.as-banner svg{width:44px;height:44px;flex-shrink:0}.as-banner strong{font-size:26px;display:block}.as-banner small{font-size:16px}.as-footer{color:#a8cdb9;text-align:center;border-top:1px solid #ffffff22;padding:20px 0;margin-top:30px;font-size:15px}.as-kicker{font-size:14px;letter-spacing:2px;font-weight:700;color:#4e876c;text-transform:uppercase}.stPlotlyChart{background:#cce7d3;border:1px solid #dce9df;border-radius:20px;padding:10px;overflow:hidden}.stButton button,.stDownloadButton button{border-radius:12px}.as-section{margin-top:20px;font-size:19px;font-weight:700;color:#174b37}

/* Readable typography and stable dark-green sidebar button states. */
html {font-size: 17px;}
[data-testid="stSidebar"] [role="radiogroup"] label p {font-size:17px!important; font-weight:600;}
[data-testid="stSidebar"] [data-testid="stButton"] button,
[data-testid="stSidebar"] [data-testid="stButton"] button:hover,
[data-testid="stSidebar"] [data-testid="stButton"] button:active,
[data-testid="stSidebar"] [data-testid="stButton"] button:focus,
[data-testid="stSidebar"] [data-testid="stButton"] button:focus-visible {background:#194c3c!important;color:#e3f5e9!important;border:1px solid #51896e!important;box-shadow:none!important;transition:none!important;min-height:46px;}
[data-testid="stSidebar"] [data-testid="stButton"] button p {color:#e3f5e9!important;font-size:16px!important;font-weight:600;}
[data-testid="stSidebar"] [data-testid="stButton"] button:focus-visible {outline:2px solid #8dd5ac!important;outline-offset:2px;}
[data-testid="stCaptionContainer"] p {font-size:15px!important;line-height:1.5;}
[data-testid="stWidgetLabel"] p {font-size:16px!important;}
.as-label,.as-detail {color:#345c49;}

.block-container h1 {font-size:38px!important;line-height:1.2!important;}
.block-container h2,.block-container h3 {font-size:26px!important;line-height:1.3!important;}
.block-container p,.block-container label p {font-size:18px!important;line-height:1.55;}
[data-testid="stCaptionContainer"] p {font-size:16px!important;color:#345c49!important;}
[data-testid="stSidebar"] [role="radiogroup"] label p {font-size:18px!important;}
.as-label {font-size:18px;}.as-detail {font-size:16px;}.as-value {font-size:clamp(26px,2.3vw,34px);}.as-footer {font-size:16px;}.as-banner small {font-size:18px;}.as-banner strong {font-size:32px;}
.as-outlook{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:16px 0 22px}.as-warning{background:var(--soft);color:var(--accent);border-left:7px solid var(--accent);border-radius:8px 24px 24px 8px;padding:22px}.as-warning strong,.as-action strong{display:block;font-size:24px;margin:8px 0}.as-warning svg,.as-action svg{width:36px;height:36px}.as-action{background:#174b37;color:#e4f7e9;border-radius:24px 8px 24px 24px;padding:22px}.as-action div,.as-warning div{font-size:17px;line-height:1.5}.as-recovery{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:18px 0}.as-ringpanel{background:#e5f4e9;border-radius:30px;padding:24px;text-align:center;color:#174b37}.as-ring{width:156px;height:156px;margin:14px auto;border-radius:50%;display:grid;place-items:center;background:conic-gradient(var(--accent) var(--progress),#c3dbcb 0)}.as-ringinner{width:124px;height:124px;background:#e5f4e9;border-radius:50%;display:grid;place-content:center;font-size:30px;font-weight:800;color:var(--accent)}.as-reduction{background:linear-gradient(145deg,#174b37,#246c50);color:#e5f4e9;border-radius:10px 30px 30px 30px;padding:24px}.as-reduction strong{font-size:42px;display:block;color:#b9f2cc}.as-recovery h4{font-size:21px;margin:0 0 10px;color:inherit}.as-bar{height:13px;background:#ffffff30;border-radius:20px;overflow:hidden;margin:6px 0 12px}.as-bar span{display:block;height:100%;border-radius:20px}.as-recovery small{font-size:15px;display:block;line-height:1.5}@media(max-width:700px){.as-outlook,.as-recovery{grid-template-columns:1fr}}
</style>""",unsafe_allow_html=True)
st.session_state.setdefault('runs',{})
st.session_state.setdefault('warning_threshold',1000.0)
st.session_state.setdefault('critical_threshold',1500.0)
st.session_state.setdefault('telegram_enabled',str(secret('ENABLE_TELEGRAM',False)).lower() in ('true','1'))
st.session_state.setdefault('upload_generation',0)
st.session_state.setdefault('sent_keys',set())
def status(v):
    return 'Critical' if v>=st.session_state.critical_threshold else 'Warning' if v>=st.session_state.warning_threshold else 'Good'
def reset_all():
    generation=st.session_state.upload_generation+1
    for k in list(st.session_state.keys()): del st.session_state[k]
    st.session_state.upload_generation=generation

st.sidebar.markdown(f'<div class="as-brand"><div class="as-brandmark">{icon("leaf")}</div><div><strong>algaSense</strong><small>SMART AIR QUALITY</small></div></div>',unsafe_allow_html=True)
nav={'Monitoring':'◉','Prediction':'↗','Recovery Analysis':'◇','Alerts':'♧','Dataset & History':'▤','Settings':'⚙'}
page=st.sidebar.radio('WORKSPACE',list(nav),format_func=lambda x:f'{nav[x]}   {x}')
upload=st.sidebar.file_uploader('Upload new dataset',type=['csv'],key=f'upload_{st.session_state.upload_generation}')
st.sidebar.button('↻ Reset All Data',on_click=reset_all,use_container_width=True)
st.sidebar.markdown('<div class="as-footer">Designed by <strong>Ziq</strong></div>',unsafe_allow_html=True)
if upload is not None:
    raw=upload.getvalue(); key=hashlib.sha256(raw).hexdigest()
    if key not in st.session_state.runs:
        try:
            with st.spinner('Processing dataset and running models…'):
                d=analyze(raw); alert=notify(d)
                if alert=='Telegram sent': st.session_state.sent_keys.add((key,d.iloc[-1].status))
                st.session_state.runs[key]={'data':d,'name':upload.name,'alert':alert}
        except Exception as e:
            st.error(f'Processing failed: {type(e).__name__}: {e}'); st.stop()
    st.session_state.active=key
st.markdown('<div class="as-kicker">algaSense / intelligent monitoring</div>',unsafe_allow_html=True)
st.title(page)
if page=='Settings':
    st.subheader('Air quality thresholds')
    with st.form('threshold_form'):
        w=st.number_input('Warning threshold (ppm)',min_value=0.0,value=st.session_state.warning_threshold,step=50.0)
        c=st.number_input('Critical threshold (ppm)',min_value=0.0,value=st.session_state.critical_threshold,step=50.0)
        if st.form_submit_button('Save thresholds'):
            if c<=w: st.error('Critical must be greater than Warning.')
            else:
                st.session_state.warning_threshold=w; st.session_state.critical_threshold=c
                for k,v in st.session_state.runs.items():
                    v['data']['status']=v['data'].mq135_ppm.map(status)
                    v['alert']='Thresholds updated — no retrospective notification'
                st.success('Thresholds saved.')
    st.caption('Prototype thresholds for MQ135-derived proxy; not validated health limits.')
    st.subheader('Telegram automatic notifications')
    st.toggle('Automatic Telegram notifications',key='telegram_enabled')
    st.caption('Notifications are sent on new uploads with Warning or Critical status.')
    if st.session_state.telegram_enabled and not (secret('TELEGRAM_BOT_TOKEN') and secret('TELEGRAM_CHAT_ID')):
        st.warning('Telegram credentials are not configured on the server.')
    st.stop()
if 'active' not in st.session_state:
    st.info('Upload a CSV in the sidebar. All pages update automatically.')
    st.stop()
run=st.session_state.runs[st.session_state.active]; d=run['data']; r=d.iloc[-1]
st.caption(f"Source: {run['name']} | Latest dataset time: {r.timestamp}")
def polish(fig):
    fig.update_layout(template='plotly_white',paper_bgcolor='#cce7d3',plot_bgcolor='#cce7d3',font=dict(color='#315c49',size=17),margin=dict(l=20,r=20,t=30,b=25),hovermode='x unified',legend=dict(orientation='h'))
    fig.update_xaxes(showgrid=False); fig.update_yaxes(gridcolor='#e5eee8')
    return fig
def chart(col,label):
    fig=px.line(d,x='timestamp',y=col,labels={col:label,'timestamp':'Dataset time'},color_discrete_sequence=['#21865e'])
    if col=='mq135_ppm':
        fig.add_hline(y=st.session_state.warning_threshold,line_dash='dot',line_color='#e69a39',annotation_text='Warning')
        fig.add_hline(y=st.session_state.critical_threshold,line_dash='dot',line_color='#d94b53',annotation_text='Critical')
    st.plotly_chart(polish(fig),use_container_width=True)
def overall():
    fg,bg=COLORS[r.status]
    st.markdown(f'<div class="as-banner" style="background:{bg};color:{fg}">{icon("leaf")}<div><small>CURRENT AIR QUALITY · CO₂ PROXY</small><strong>{r.status}</strong><small>Based on the latest uploaded reading</small></div></div>',unsafe_allow_html=True)
def metrics():
    for c,label,value,kind,state,detail in zip(st.columns(4),['CO₂ Estimate','Temperature','Humidity','Algae LED'],[f'{r.mq135_ppm:.1f} ppm',f'{r.temperature_c:.1f} °C',f'{r.humidity_pct:.1f}%','ON' if r.algae_led_status else 'OFF'],['pulse','temp','drop','sun'],[r.status,None,None,None],['Latest sensor reading','Ambient temperature','Relative humidity','Lighting status']):
        with c: tile(label,value,kind,state,detail)
if page=='Monitoring':
    overall(); metrics(); st.caption(f'{len(d):,} readings · 5-minute interval')
    for col,label in zip(FEATURES,['CO₂ estimate (ppm proxy)','Temperature (°C)','Humidity (%)','Algae LED']):
        st.subheader(label); chart(col,label)
elif page=='Prediction':
    horizon=st.select_slider('Prediction horizon (minutes)',options=[15,30,45,60],value=60)
    estimate=float(r.mq135_ppm+(r.forecast_60m-r.mq135_ppm)*horizon/60)
    change=estimate-float(r.mq135_ppm)
    a,b,c=st.columns(3)
    with a: tile('Current reading',f'{r.mq135_ppm:.1f} ppm','pulse',r.status,r.status)
    with b: tile(f'Prediction +{horizon} minutes',f'{estimate:.1f} ppm','trend',status(estimate),status(estimate))
    with c: tile('Expected change',f'{change:+.1f} ppm','trend',status(estimate),'Compared with latest reading')
    predicted=status(estimate); fg,bg=COLORS[predicted]
    if predicted=='Critical':
        warning='Critical condition predicted'; action='Check room ventilation and the purifier operating condition. Review fresh sensor readings promptly.'
    elif predicted=='Warning':
        warning='Warning condition predicted'; action='Consider improving room ventilation and checking the purifier. Review the next sensor readings.'
    elif r.status!='Good':
        warning='Improvement predicted'; action='Keep monitoring. Check ventilation and purifier operation until actual readings return below the warning threshold.'
    else:
        warning='No threshold crossing at forecast target'; action='Continue normal monitoring and check the next dataset to confirm the forecast.'
    st.markdown(f'<div class="as-outlook"><div class="as-warning" style="--accent:{fg};--soft:{bg}">{icon("check" if predicted=="Good" else "alert")}<div>EARLY WARNING · +{horizon} MIN</div><strong>{warning}</strong><div>{r.status} → {predicted} · {estimate:.1f} ppm</div></div><div class="as-action">{icon("leaf")}<div>RECOMMENDED ACTION</div><strong>What to do next</strong><div>{action}</div></div></div>',unsafe_allow_html=True)
    st.caption('Forecast-based guidance only; Telegram alerts still use the latest recorded condition.')
    st.caption(f'Target: {r.timestamp+pd.Timedelta(minutes=horizon)}. LSTM is trained for 60 minutes only. Shorter horizons are linear interpolations, not separately trained forecasts.')
    import plotly.graph_objects as go
    fig=go.Figure(); fig.add_scatter(x=d.timestamp,y=d.mq135_ppm,name='Actual proxy',line=dict(color='#21865e')); fig.add_scatter(x=d.timestamp+pd.Timedelta(minutes=horizon),y=d.mq135_ppm+(d.forecast_60m-d.mq135_ppm)*horizon/60,name='LSTM forecast' if horizon==60 else 'Interpolated estimate',line=dict(dash='dash',color='#b87523')); st.plotly_chart(polish(fig),use_container_width=True)
elif page=='Recovery Analysis':
    delta=float(r.mq135_ppm-d.mq135_ppm.iloc[-12]); tolerance=50.0
    pattern='Improving' if delta < -tolerance else 'Increasing' if delta > tolerance else 'Stable'
    a,b,c=st.columns(3)
    with a: tile('Observed air quality trend',pattern,'pulse',r.status,'Last 12 readings; ±50 ppm prototype rule')
    with b: tile('Current condition',r.status,'leaf',r.status)
    with c: tile('Recovery estimate','Not required' if r.status=='Good' else f'{r.recovery_minutes:.0f} min','trend',r.status,'Original recovery model; 0–240 min')
    recent=d.tail(12)
    peak=float(recent.mq135_ppm.max()); current=float(r.mq135_ppm); target=float(st.session_state.warning_threshold)
    reduction=max(0.0,(peak-current)/peak*100) if peak>0 else None
    progress=min(100.0,max(0.0,(peak-current)/(peak-target)*100)) if peak>target else None
    progress_text=f'{progress:.1f}%' if progress is not None else 'N/A'
    progress_note='Distance from recent peak to warning boundary; 100% means boundary reached or passed.' if progress is not None else 'No recent peak above the warning boundary; recovery progress is not applicable.'
    reduction_text=f'{reduction:.1f}%' if reduction is not None else 'N/A'
    current_width=min(100,max(0,current/peak*100)) if peak>0 else 0
    fg=COLORS[r.status][0]
    st.markdown(f'<div class="as-recovery"><div class="as-ringpanel"><h4>Recovery Progress</h4><div class="as-ring" style="--accent:{fg};--progress:{progress or 0:.2f}%"><div class="as-ringinner">{progress_text}</div></div><small>Target boundary: {target:.1f} ppm</small><small>{progress_note}</small></div><div class="as-reduction"><h4>Reduction Percentage</h4><strong>{reduction_text}</strong><small>Reduction from recent peak · latest 12 readings</small><br><small>Recent peak: {peak:.1f} ppm</small><div class="as-bar"><span style="width:100%;background:#f4bf75"></span></div><small>Current: {current:.1f} ppm</small><div class="as-bar"><span style="width:{current_width:.2f}%;background:#9ee6b8"></span></div><small>Observed reduction, not purifier efficiency.</small></div></div>',unsafe_allow_html=True)
    st.subheader('Recent air quality behaviour')
    a,b,c=st.columns(3)
    with a: tile('Net change',f'{delta:+.1f} ppm','trend',r.status,'Across the latest 12 readings')
    with b: tile('Recent average',f'{recent.mq135_ppm.mean():.1f} ppm','pulse',status(recent.mq135_ppm.mean()),'Latest 12 readings')
    with c: tile('Recent peak',f'{recent.mq135_ppm.max():.1f} ppm','pulse',status(recent.mq135_ppm.max()),'Latest 12 readings')
    fig=px.line(recent,x='timestamp',y='mq135_ppm',markers=True,labels={'timestamp':'Dataset time','mq135_ppm':'CO₂ proxy (ppm)'},color_discrete_sequence=['#21865e'])
    fig.add_hline(y=st.session_state.warning_threshold,line_dash='dot',line_color='#e69a39',annotation_text='Warning')
    fig.add_hline(y=st.session_state.critical_threshold,line_dash='dot',line_color='#d94b53',annotation_text='Critical')
    st.plotly_chart(polish(fig),use_container_width=True)
    st.caption('Recent statistics and trend are calculated from uploaded readings, not model outputs.')
    st.caption('Recovery estimate uses original training target, not a guarantee of reaching the configured threshold.')
elif page=='Alerts':
    overall(); st.write(run['alert']); st.caption('Only the latest Warning/Critical reading can trigger Telegram. Historical alerts are listed below.')
    st.dataframe(d.loc[d.status!='Good',['timestamp','mq135_ppm','status']],hide_index=True)
elif page=='Dataset & History':
    st.info('Dataset-based monitoring, not live sensor data. CO₂ estimate is an uncalibrated MQ135 proxy, not measured CO₂. Thresholds are prototype settings.')
    st.dataframe(pd.DataFrame([{'Dataset':v['name'],'Readings':len(v['data']),'Status':v['data'].iloc[-1].status,'Alert':v['alert']} for v in st.session_state.runs.values()]),hide_index=True)
    st.dataframe(d,hide_index=True); st.download_button('Export analysis CSV',d.to_csv(index=False).encode(),'algasense_analysis.csv','text/csv')
    st.caption('History is stored in the current browser session, not a permanent cloud database.')
