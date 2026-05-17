import numpy as np
import streamlit as st
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from config import THR

# Constants for Fertilizer AI
FEATURE_NAMES = ["Temperature", "Humidity", "eCO2", "TVOC", "AQI", "PIR"]
SPRAY_LABELS  = {0: "No Spray ⏹️", 1: "Light Spray 💧", 2: "Heavy Spray 💦"}
SPRAY_COLORS  = {0: "#00c853",       1: "#ff9800",          2: "#f44336"}

def health_score(d):
    """Calculate overall greenhouse health score"""
    s = 100
    t, h, e = d.get("temperature") or 0, d.get("humidity") or 0, d.get("eco2") or 0
    if t > THR["temp_max"]: s -= min(30, (t - THR["temp_max"]) * 5)
    if t < THR["temp_min"]: s -= min(20, (THR["temp_min"] - t) * 3)
    if h < THR["hum_min"]:  s -= min(25, (THR["hum_min"] - h) * 1.5)
    if h > THR["hum_max"]:  s -= min(15, (h - THR["hum_max"]))
    if e > THR["eco2_max"]: s -= min(20, (e - THR["eco2_max"]) / 100)
    return max(0, round(s))

def decision_engine(d):
    """Simple rule-based decision engine for fan and spray"""
    t, h, e = d.get("temperature"), d.get("humidity"), d.get("eco2")
    if None in (t, h, e):
        return {"fan": 0, "spray": 0, "status": "No Data", "reasons": []}
    
    reasons = []
    if t > THR["temp_max"]: reasons.append(f"Temp {t:.1f}°C > {THR['temp_max']}°C")
    if t < THR["temp_min"]: reasons.append(f"Temp {t:.1f}°C < {THR['temp_min']}°C")
    if h < THR["hum_min"]:  reasons.append(f"Humidity {h:.1f}% < {THR['hum_min']}%")
    if h > THR["hum_max"]:  reasons.append(f"Humidity {h:.1f}% > {THR['hum_max']}%")
    if e > THR["eco2_max"]: reasons.append(f"eCO2 {e:.0f} > {THR['eco2_max']} ppm")
    
    if reasons:
        return {"fan": 1, "spray": 1, "status": "⚠️ Need Action", "reasons": reasons}
    return {"fan": 0, "spray": 0, "status": "✅ Optimal", "reasons": []}

def _build_fertilizer_model():
    """Train Random Forest model on synthetic data"""
    rng = np.random.default_rng(42)
    N   = 1000

    temp  = rng.uniform(15, 40, N)
    hum   = rng.uniform(30, 90, N)
    eco2  = rng.uniform(300, 3000, N)
    tvoc  = rng.uniform(0, 800, N)
    aqi   = rng.choice([1, 2, 3, 4, 5], N)
    pir   = rng.choice([0, 1], N)

    label = np.zeros(N, dtype=int)
    mask_light = ((temp > 25) | (hum < 70) | (eco2 > 1200) | ((pir == 1) & (hum < 75)))
    mask_heavy = (((temp > 32) & (hum < 50)) | (hum < 40) | (eco2 > 2200) | (tvoc > 500))
    label[mask_light] = 1
    label[mask_heavy] = 2

    cycles = np.where(label == 0, 0,
             np.where(label == 1, rng.integers(3, 7, N), rng.integers(8, 15, N))).astype(float)

    X = np.column_stack([temp, hum, eco2, tvoc, aqi, pir])
    clf = RandomForestClassifier(n_estimators=100, random_state=42).fit(X, label)
    reg = RandomForestRegressor(n_estimators=100, random_state=42).fit(X, cycles)

    return clf, reg

@st.cache_resource
def get_fertilizer_models():
    return _build_fertilizer_model()

def fertilizer_decision(d):
    """Run inference using the trained Random Forest model"""
    clf, reg = get_fertilizer_models()

    t   = d.get("temperature") or 25.0
    h   = d.get("humidity")    or 60.0
    e   = d.get("eco2")        or 400.0
    tv  = d.get("tvoc")        or 0.0
    aq  = d.get("aqi")         or 1.0
    pir = d.get("pir")         or 0.0

    X = np.array([[t, h, e, tv, aq, pir]])
    pred   = int(clf.predict(X)[0])
    proba  = clf.predict_proba(X)[0]
    cycles = max(0, round(float(reg.predict(X)[0])))
    fi     = clf.feature_importances_

    return {
        "label":      SPRAY_LABELS[pred],
        "intensity":  pred,
        "confidence": float(proba[pred]),
        "cycles":     cycles,
        "proba":      {SPRAY_LABELS[i]: round(float(p)*100,1) for i, p in enumerate(proba)},
        "importance": dict(zip(FEATURE_NAMES, fi)),
    }
