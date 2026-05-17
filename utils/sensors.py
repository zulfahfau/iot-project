import numpy as np
from datetime import datetime
from config import VPINS
from utils.blynk import blynk_get

from concurrent.futures import ThreadPoolExecutor

def read_sensors():
    """Read all sensors defined in VPINS in parallel for speed"""
    keys = list(VPINS.keys())
    pins = [VPINS[k] for k in keys]
    
    with ThreadPoolExecutor(max_workers=len(keys)) as executor:
        results = list(executor.map(blynk_get, pins))
    
    return {k: v for k, v in zip(keys, results)}

def detect_trend(hist, key):
    """Detect if sensor value is rising, falling, or stable"""
    vals = [h[key] for h in hist if h.get(key) is not None]
    if len(vals) < 3: 
        return "—", 0
    d = vals[-1] - vals[-3]
    return ("↑ Rising" if d > 0.5 else "↓ Falling" if d < -0.5 else "→ Stable"), d

def detect_anomaly(hist, key):
    """Detect statistical anomalies in sensor data"""
    vals = [h[key] for h in hist if h.get(key) is not None]
    if len(vals) < 5: 
        return False
    m, s = np.mean(vals[:-1]), np.std(vals[:-1])
    return s > 0 and abs(vals[-1] - m) > 2 * s
