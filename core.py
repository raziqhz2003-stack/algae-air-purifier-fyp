import numpy as np
import pandas as pd
from pathlib import Path
FEATURES=['mq135_ppm','temperature_c','humidity_pct','algae_led_status']
LABELS=['Clean Air','CO2 Buildup','Chemical/VOC','Cooking Smoke']
ROOT=Path(__file__).parent

def read_data(source):
    d=pd.read_csv(source)
    if not set(['timestamp']+FEATURES)<=set(d): raise ValueError('Required columns: timestamp, '+', '.join(FEATURES))
    d['timestamp']=pd.to_datetime(d.timestamp,errors='raise')
    if d.timestamp.isna().any(): raise ValueError('Missing timestamps.')
    d=d.sort_values('timestamp').reset_index(drop=True)
    for f in FEATURES: d[f]=pd.to_numeric(d[f],errors='raise')
    if len(d)<12 or not np.isfinite(d[FEATURES]).all().all(): raise ValueError('At least 12 complete finite readings required.')
    if not d.timestamp.diff().iloc[1:].eq(pd.Timedelta(minutes=5)).all(): raise ValueError('Dataset must have unique timestamps at five-minute intervals.')
    if not d.algae_led_status.isin([0,1]).all() or not d.humidity_pct.between(0,100).all() or (d.mq135_ppm<0).any(): raise ValueError('Invalid sensor values.')
    return d

def windows(a): return np.lib.stride_tricks.sliding_window_view(a,12,axis=0).transpose(0,2,1).copy()

def status(v): return 'Critical' if v>=1500 else 'Warning' if v>=1000 else 'Good'
