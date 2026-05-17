import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
from collections import deque
from streamlit_autorefresh import st_autorefresh # Keeping for backward compatibility if needed

# Import local modules
from config import MAX_HISTORY, REFRESH_INTERVAL
from utils.blynk import blynk_set
from utils.sensors import read_sensors, detect_trend, detect_anomaly
from utils.models import health_score, decision_engine, fertilizer_decision, SPRAY_COLORS, SPRAY_LABELS

# App Setup
st.set_page_config(page_title="Smart Greenhouse AI", layout="wide", page_icon="🌱", initial_sidebar_state="collapsed")

st.markdown("""
<style>
  .block-container { padding: 0.8rem 1.5rem 0.5rem !important; }
  [data-testid="metric-container"] { background:#1e1e2e; border-radius:10px; padding:10px 14px; }
  .stTabs [data-baseweb="tab-list"] { gap: 4px; }
  .stTabs [data-baseweb="tab"] { padding: 4px 14px; font-size:13px; }
  div[data-testid="stVerticalBlock"] { gap: 0.4rem; }
</style>
""", unsafe_allow_html=True)

# State Init
for k, d in [("history", deque(maxlen=MAX_HISTORY)), ("alerts", []),
              ("fan_state", False), ("last_ai_mode", None),
              ("last_ai_decision", {}), ("spraying", False), ("device_sync", True)]:
    if k not in st.session_state:
        st.session_state[k] = d

def push_alert(msg, level="warning"):
    ts = datetime.now().strftime("%H:%M:%S")
    existing = [a["msg"] for a in st.session_state.alerts[:5]]
    if msg not in existing:
        st.session_state.alerts.insert(0, {"time": ts, "msg": msg, "level": level})
        if len(st.session_state.alerts) > 50:
            st.session_state.alerts.pop()

# Sidebar
with st.sidebar:
    st.title("⚙️ Settings")
    auto_refresh = st.toggle("Auto Refresh", value=True)
    refresh_interval = st.slider("Interval (seconds)", 3, 30, REFRESH_INTERVAL)
    st.divider()
    if st.button("🗑️ Clear Alerts"):
        st.session_state.alerts.clear()# Main Dashboard Fragment
@st.fragment(run_every=refresh_interval if auto_refresh else None)
def dashboard_fragment():
    # Data Processing
    data = read_sensors()
    decision = decision_engine(data)
    score = health_score(data)
    ts = datetime.now().strftime("%H:%M:%S")

    st.session_state.history.append({**data, "ts": ts})
    hist = list(st.session_state.history)

    # Sync with Device (V7, V8, V9)
    if data.get("mode") is not None:
        # Sync AI Mode if it changed on device
        dev_mode = bool(data["mode"])
        if st.session_state.last_ai_mode is None: # Initial load
            st.session_state.ai_mode = dev_mode
            st.session_state.last_ai_mode = dev_mode
        elif dev_mode != st.session_state.last_ai_mode:
            st.session_state.ai_mode = dev_mode
            st.session_state.last_ai_mode = dev_mode

    if not st.session_state.ai_mode: # Only sync fan/spray in manual
        if data.get("fan_manual") is not None:
            st.session_state.fan_state = bool(data["fan_manual"])
        if data.get("spray") is not None:
            st.session_state.spraying = bool(data["spray"])

    # Auto Alerts
    for r in decision["reasons"]:
        push_alert(r, "warning" if score > 50 else "error")
    for key, lbl in [("temperature","Temperature"),("humidity","Humidity"),("eco2","eCO2")]:
        if detect_anomaly(hist, key):
            push_alert(f"Anomaly detected: {lbl}", "error")

    # Header
    hcol1, hcol2 = st.columns([3, 1])
    with hcol1:
        st.markdown("## 🌱 Smart Greenhouse Dashboard")
    with hcol2:
        sc = "#00c853" if score >= 80 else "#ff9800" if score >= 50 else "#f44336"
        lbl = "Excellent" if score >= 80 else "Fair" if score >= 50 else "Critical"
        st.markdown(f"""<div style='text-align:right;padding-top:6px'>
          <span style='font-size:13px;color:#aaa'>Health Score</span><br>
          <span style='font-size:28px;font-weight:700;color:{sc}'>{score}/100</span>
          <span style='font-size:12px;color:{sc}'> {lbl}</span>
        </div>""", unsafe_allow_html=True)

    # Metrics
    m1,m2,m3,m4,m5,m6,m7 = st.columns(7)
    def delta(h, k):
        v = [x[k] for x in h if x.get(k) is not None]
        return round(v[-1]-v[-2],2) if len(v)>=2 else None

    m1.metric("🌡️ Temp °C",      f"{data['temperature']:.1f}" if data['temperature'] else "—", delta(hist,"temperature"))
    m2.metric("💧 Humidity %",   f"{data['humidity']:.1f}"    if data['humidity']    else "—", delta(hist,"humidity"))
    m3.metric("🌫️ eCO2 ppm",    f"{data['eco2']:.0f}"        if data['eco2']        else "—", delta(hist,"eco2"))
    m4.metric("💨 AQI",          f"{data['aqi']:.0f}"         if data['aqi']         else "—")
    m5.metric("🧪 TVOC",         f"{data['tvoc']:.0f}"        if data['tvoc']        else "—")
    m6.metric("👁️ PIR",          "Detected 🟢" if data['pir'] else "Clear ⚪")
    m7.metric("📡 IR Sensor",    "Blocked 🔴"  if data['ir']  else "Clear ⚪")

    # Layout
    left, right = st.columns([3, 2], gap="medium")

    # Charts & Analysis
    with left:
        tab_chart, tab_ai, tab_fert = st.tabs(["📈 Trend Chart", "🧠 AI Analysis", "🌿 Fertilizer AI"])

        with tab_chart:
            if len(hist) >= 2:
                df = pd.DataFrame(hist)
                fig = go.Figure()
                fig.add_trace(go.Scatter(y=df["temperature"], name="Temp (°C)", line=dict(color="#ff6b6b",width=2)))
                fig.add_trace(go.Scatter(y=df["humidity"], name="Humidity (%)", line=dict(color="#4ecdc4",width=2), yaxis="y2"))
                fig.add_trace(go.Scatter(y=df["eco2"], name="eCO2 (ppm)", line=dict(color="#ffe66d",width=2,dash="dot"), yaxis="y3"))
                fig.update_layout(
                    template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(30,30,46,0.8)", height=220,
                    margin=dict(l=40,r=60,t=20,b=20),
                    yaxis=dict(title="°C", color="#ff6b6b", title_font_size=11),
                    yaxis2=dict(title="%", overlaying="y", side="right", color="#4ecdc4", title_font_size=11),
                    yaxis3=dict(title="ppm",overlaying="y", side="right", position=0.92, color="#ffe66d", title_font_size=11),
                    legend=dict(orientation="h", y=1.15, font_size=11),
                    xaxis=dict(showticklabels=False),
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Collecting data...")

        with tab_ai:
            a1, a2 = st.columns(2)
            with a1:
                st.markdown("**Sensor Trends**")
                for key, lbl in [("temperature","Temperature"),("humidity","Humidity"),("eco2","eCO2")]:
                    trend, d = detect_trend(hist, key)
                    val = data.get(key)
                    vs = f"{val:.1f}" if val else "—"
                    color = "#f44336" if "Rising" in trend and key!="humidity" else "#4ecdc4" if "Falling" in trend and key=="temperature" else "#aaa"
                    st.markdown(f"<small><b>{lbl}</b>: {vs} &nbsp;<span style='color:{color}'>{trend}</span></small>", unsafe_allow_html=True)
            with a2:
                st.markdown("**Anomaly Detection**")
                found = False
                for key, lbl in [("temperature","Temperature"),("humidity","Humidity"),("eco2","eCO2")]:
                    if detect_anomaly(hist, key):
                        st.markdown(f"<small>⚠️ <span style='color:#f44336'>{lbl} anomaly!</span></small>", unsafe_allow_html=True)
                        found = True
                if not found:
                    st.markdown("<small>✅ <span style='color:#00c853'>All sensors normal</span></small>", unsafe_allow_html=True)

            if len(hist) >= 3:
                st.markdown("**Statistics**")
                df_s = pd.DataFrame(hist)[["temperature","humidity","eco2"]].dropna()
                st.dataframe(df_s.describe().loc[["mean","min","max"]].round(1).rename(columns={"temperature":"Temp","humidity":"Humidity","eco2":"eCO2"}), use_container_width=True, height=110)

        with tab_fert:
            fert = fertilizer_decision(data)
            color = SPRAY_COLORS[fert["intensity"]]
            conf_pct = round(fert["confidence"] * 100, 1)

            st.markdown(f"""
            <div style='background:#1e1e2e;border-radius:12px;padding:14px 18px; border-left:5px solid {color};margin-bottom:10px'>
              <div style='font-size:12px;color:#aaa;margin-bottom:4px'>🌿 Smart Fertilizer Decision &nbsp;·&nbsp; Random Forest</div>
              <div style='font-size:22px;font-weight:700;color:{color}'>{fert["label"]}</div>
              <div style='font-size:13px;color:#ccc;margin-top:4px'>Confidence: <b style='color:{color}'>{conf_pct}%</b> &nbsp;|&nbsp; Cycles: <b>{fert["cycles"]}</b></div>
            </div>""", unsafe_allow_html=True)

            fa1, fa2 = st.columns(2)
            with fa1:
                st.markdown("**Prediction Probability**")
                for lbl, pct in fert["proba"].items():
                    idx = list(SPRAY_LABELS.values()).index(lbl)
                    bar_color = SPRAY_COLORS[idx]
                    st.markdown(f"""
                    <div style='margin-bottom:6px'>
                      <div style='font-size:12px;color:#ccc;margin-bottom:2px'>{lbl} &nbsp; <b style='color:{bar_color}'>{pct}%</b></div>
                      <div style='background:#333;border-radius:4px;height:8px'><div style='background:{bar_color};width:{pct}%;height:100%;border-radius:4px'></div></div>
                    </div>""", unsafe_allow_html=True)
            with fa2:
                st.markdown("**Feature Importance**")
                fi_sorted = sorted(fert["importance"].items(), key=lambda x: x[1], reverse=True)
                fig_fi = go.Figure(go.Bar(
                    x=[v for _, v in fi_sorted], y=[k for k, _ in fi_sorted], orientation="h",
                    marker_color=["#a78bfa","#60a5fa","#34d399","#fbbf24","#f87171","#e879f9"],
                    text=[f"{v*100:.1f}%" for _, v in fi_sorted], textposition="outside",
                ))
                fig_fi.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=190, margin=dict(l=10,r=40,t=10,b=10), xaxis=dict(showticklabels=False), yaxis=dict(autorange="reversed", tickfont_size=11), showlegend=False)
                st.plotly_chart(fig_fi, use_container_width=True)

    # Controls & Alerts
    with right:
        st.markdown("**🎛️ Control Panel**")
        
        # Mode Toggle
        def on_mode_change():
            new_val = 1 if st.session_state.ai_mode else 0
            blynk_set("V9", new_val)
            st.session_state.last_ai_mode = st.session_state.ai_mode

        st.toggle("🤖 AI Mode", key="ai_mode", on_change=on_mode_change)

        if st.session_state.ai_mode:
            st.info("🤖 AI Mode — ESP32 auto-controls fan & spray.")
            
            # Only ensure ESP32 is in Auto mode. Do NOT send V8/V7 here,
            # because ESP32's own needAction logic handles actuators in auto mode.
            # Sending V8 would corrupt fanStateManual on the firmware side.
            blynk_set("V9", 1)

            # Status indicators — read actual state from device
            c1, c2 = st.columns(2)
            c1.metric("Fan Status", "ON 🟢" if data.get("fan") else "OFF ⚪")
            c2.metric("Spray Status", "ON 💧" if data.get("spray") else "OFF ⚪")
            
            if "Need Action" in decision["status"]:
                st.warning("🚨 AI Triggered Action:")
                for r in decision["reasons"]:
                    st.markdown(f"<small>• {r}</small>", unsafe_allow_html=True)
            else:
                st.success(decision["status"])
        else:
            st.success("👤 Manual Mode Active")
            
            # Switch to manual AND reset actuators to OFF
            blynk_set("V9", 0)
            blynk_set("V8", 0)  # Force fan OFF when entering manual
            blynk_set("V7", 0)  # Force spray OFF when entering manual

            def on_fan_toggle():
                blynk_set("V8", 1 if st.session_state.fan_state else 0)
            
            st.toggle("💨 Fan Power", key="fan_state", on_change=on_fan_toggle)
            
            s1, s2 = st.columns(2)
            if s1.button("💧 Start Spray", use_container_width=True):
                blynk_set("V7", 1)
                st.session_state.spraying = True
            if s2.button("⏹️ Stop Spray", use_container_width=True):
                blynk_set("V7", 0)
                st.session_state.spraying = False
            
            if data.get("spray") or st.session_state.spraying: 
                st.info("💧 Sprayer is ACTIVE")
            else: 
                st.caption("⏹️ Sprayer is STANDBY")


        st.divider()
        st.markdown("**🚨 Alert Log**")
        if not st.session_state.alerts:
            st.success("✅ No active alerts")
        else:
            for a in st.session_state.alerts[:5]:
                fn = st.error if a["level"] == "error" else st.warning
                fn(f"[{a['time']}] {a['msg']}")
            if len(st.session_state.alerts) > 5:
                st.caption(f"+ {len(st.session_state.alerts)-5} more alerts")

    st.caption(f"Smart Greenhouse AI | {ts} | Refresh: {refresh_interval}s")

# Execute Fragment
dashboard_fragment()
