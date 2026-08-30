import pydeck as pdk
import os
import json

import time
import random
import streamlit as st
import pandas as pd
from openai import OpenAI
from dotenv import load_dotenv
from daytona_engine import execute_deterministic_distance_in_daytona

load_dotenv()

st.set_page_config(
    page_title="SENTINEL OPS | Underground Fire Command",
    page_icon="🚨",
    layout="wide"
)

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

AVAILABLE_BASES = [
    {"id": "Unit-Alpha-Fire", "type": "London Fire Brigade Engine", "lat": 51.5150, "lon": -0.1350},
    {"id": "Unit-Bravo-Heli", "type": "Rapid Response Helicopter", "lat": 51.5090, "lon": -0.1200},
    {"id": "Unit-Charlie-EMS", "type": "Medical Triage Unit", "lat": 51.4980, "lon": -0.1100},
    {"id": "Unit-Delta-LU", "type": "TfL Underground ERT", "lat": 51.5111, "lon": -0.1412}
]
# Set video source to local converted MP4 file
VIDEO_SOURCE = "assets/cctv_fire.mp4"

STATION_METADATA = {
    "name": "London Underground - Tottenham Court Road Station",
    "lat": 51.5165,
    "lon": -0.1310,
    "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4",
    "ring_sound": "https://actions.google.com/sounds/v1/office/phone_ring_modern.ogg",
    "alarm_sound": "https://actions.google.com/sounds/v1/alarms/alarm_clock.ogg",
    "beep_sound": "https://actions.google.com/sounds/v1/tones/single_beep.ogg"
}

# --- STYLING & DUAL-TAB THERMAL CCTV CSS ---
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@400;600;700&family=JetBrains+Mono:wght@400;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Chakra Petch', sans-serif !important;
        background-color: #030304 !important;
        color: #ffffff !important;
    }

    .stApp { background-color: #030304 !important; }

    .block-container {
        padding-top: 0.8rem !important;
        padding-bottom: 0.8rem !important;
    }
    hr {
        margin-top: 0.5rem !important;
        margin-bottom: 0.5rem !important;
        border-color: #1a202c !important;
    }

    h1, h2, h3, h4 {
        color: #ffcc00 !important;
        font-family: 'Chakra Petch', sans-serif !important;
        font-weight: 700 !important;
        text-transform: uppercase;
        letter-spacing: 1.2px;
        margin-bottom: 0.2rem !important;
    }

    .pulsing-call-btn button {
        background: linear-gradient(135deg, #ff0000 0%, #990000 100%) !important;
        color: #ffffff !important;
        font-size: 20px !important;
        font-weight: 800 !important;
        height: 60px !important;
        border: 2px solid #ffffff !important;
        letter-spacing: 1.5px;
        animation: pulse-ring 1.2s infinite;
    }

    @keyframes pulse-ring {
        0% { box-shadow: 0 0 0 0 rgba(255, 0, 0, 0.8); }
        70% { box-shadow: 0 0 0 15px rgba(255, 0, 0, 0); }
        100% { box-shadow: 0 0 0 0 rgba(255, 0, 0, 0); }
    }

    div.stButton > button {
        font-family: 'Chakra Petch', sans-serif !important;
        font-weight: 700 !important;
        font-size: 13px !important;
        text-transform: uppercase;
        border-radius: 3px !important;
        background-color: #0d0d11 !important;
        color: #ffcc00 !important;
        border: 1px solid #ffcc00 !important;
    }

    div.stButton > button:hover {
        background-color: #ffcc00 !important;
        color: #000000 !important;
        box-shadow: 0 0 15px #ffcc00;
    }

    /* Thermal Video Container & Filters */
    .thermal-video-wrapper {
        position: relative;
        border: 2px solid #ff3300;
        border-radius: 6px;
        overflow: hidden;
    }
    .thermal-video-wrapper video {
        filter: contrast(180%) hue-rotate(190deg) saturate(250%) invert(85%);
    }

    .vision-tag-header {
        position: absolute;
        top: 10px;
        left: 10px;
        background: rgba(0, 0, 0, 0.85);
        border: 1px solid #ff3300;
        color: #00ffcc;
        font-family: 'JetBrains Mono', monospace;
        padding: 6px 10px;
        font-size: 11px;
        font-weight: bold;
        z-index: 10;
        border-radius: 4px;
    }

    .bounding-box-thermal {
        position: absolute;
        top: 30%;
        left: 32%;
        width: 38%;
        height: 40%;
        border: 2px dashed #ff0000;
        background: rgba(255, 0, 0, 0.25);
        box-shadow: 0 0 15px rgba(255, 0, 0, 0.6);
        z-index: 9;
        pointer-events: none;
        animation: pulse-border 1s infinite alternate;
    }
    @keyframes pulse-border {
        0% { border-color: #ff0000; }
        100% { border-color: #ffcc00; }
    }

    .box-label-thermal {
        position: absolute;
        top: -18px;
        left: 0;
        background: #ff0000;
        color: #ffffff;
        font-size: 9px;
        font-family: 'JetBrains Mono', monospace;
        font-weight: bold;
        padding: 2px 5px;
    }

    /* 911 Chat Console */
    .chat-container {
        background-color: #050508;
        border: 1.5px solid #ff3366;
        border-radius: 6px;
        padding: 10px;
        height: 275px;
        overflow-y: auto;
        font-family: 'Chakra Petch', sans-serif;
    }
    .chat-header {
        color: #ff3366;
        font-weight: 800;
        font-size: 12px;
        border-bottom: 1px solid #221018;
        padding-bottom: 4px;
        margin-bottom: 8px;
    }
    .chat-bubble-operator {
        background-color: #0a2533;
        border: 1px solid #0088cc;
        color: #ffffff;
        padding: 6px 10px;
        border-radius: 5px;
        margin-bottom: 6px;
        font-size: 12px;
        max-width: 90%;
    }
    .chat-bubble-caller {
        background-color: #330a12;
        border: 1px solid #cc0033;
        color: #ffffff;
        padding: 6px 10px;
        border-radius: 5px;
        margin-bottom: 6px;
        margin-left: auto;
        font-size: 12px;
        max-width: 90%;
        text-align: right;
    }
    .chat-bubble-system {
        background-color: #1a1a00;
        border: 1px solid #ffcc00;
        color: #ffcc00;
        padding: 5px 8px;
        border-radius: 4px;
        margin-bottom: 6px;
        font-size: 11px;
        font-family: 'JetBrains Mono', monospace;
        text-align: center;
    }

    /* Topology Cards */
    .topology-card {
        background-color: #0a0a0e;
        border: 1px solid #232a36;
        border-radius: 6px;
        padding: 8px;
        min-height: 105px;
    }
    .topology-card.active {
        border: 1.5px solid #00ffcc;
        box-shadow: 0 0 12px rgba(0, 255, 204, 0.4);
    }
    .topology-card.done {
        border: 1px solid #ffcc00;
        box-shadow: 0 0 8px rgba(255, 204, 0, 0.2);
    }
    .agent-status {
        font-size: 9px;
        font-weight: 800;
        padding: 2px 5px;
        border-radius: 3px;
        display: inline-block;
        margin-bottom: 4px;
        text-transform: uppercase;
    }
    .status-standby { background-color: #1a202c; color: #718096; }
    .status-processing { background-color: #00ffcc; color: #000000; }
    .status-completed { background-color: #ffcc00; color: #000000; }

    .agent-body {
        font-family: 'JetBrains Mono', monospace;
        font-size: 10px;
        color: #cbd5e0;
    }

    /* Telemetry Container */
    .telemetry-container {
        background-color: #0a0a0e;
        border: 1.5px solid #ffcc00;
        padding: 10px;
        border-radius: 6px;
    }
    .telem-header {
        color: #00ffcc !important;
        font-size: 11px !important;
        font-weight: 800 !important;
        letter-spacing: 0.8px;
        margin-bottom: 6px;
        border-bottom: 1px solid #1a202c;
        padding-bottom: 2px;
    }
    .telem-label {
        color: #ffcc00 !important;
        font-size: 10px !important;
        font-weight: 700 !important;
        margin-top: 4px;
        margin-bottom: 1px;
    }
    .telem-value {
        color: #ffffff !important;
        font-size: 11px !important;
        font-family: 'JetBrains Mono', monospace !important;
        font-weight: 700 !important;
    }

    .sla-banner {
        background-color: #091a14;
        border: 1.5px solid #00ffcc;
        border-radius: 6px;
        padding: 8px 12px;
        color: #00ffcc;
        font-family: 'JetBrains Mono', monospace;
        font-size: 12px;
    }

    .dispatch-confirmation-card {
        background: linear-gradient(135deg, #051a14 0%, #0a2e23 100%);
        border: 2px solid #00ffcc;
        box-shadow: 0 0 20px rgba(0, 255, 204, 0.4);
        border-radius: 8px;
        padding: 14px;
        margin-top: 10px;
        margin-bottom: 10px;
    }

    .stProgress > div > div > div > div {
        background-color: #ffcc00 !important;
    }
    </style>
""", unsafe_allow_html=True)

if "step" not in st.session_state:
    st.session_state["step"] = 0

people_count = 142 + random.randint(-2, 3)
train_count = 480 + random.randint(-1, 2)
people_prog = round(people_count / 200.0, 2)

# --- HEADER & SLA COUNTER ---
col_head, col_sla = st.columns([2.3, 1.7])
with col_head:
    st.title("🚨 SENTINEL OPS | EMERGENCY COMMAND")
    st.caption("AI Vision Perception & Multi-Agent Tactical Pipeline | **Daytona Cloud Sandbox Validated**")

with col_sla:
    if st.session_state["step"] > 0:
        elapsed = round(st.session_state["step"] * 0.42, 2)
        status_txt = "CALCULATING..." if st.session_state["step"] < 6 else "DISPATCH COMPLETE"
        st.markdown(f"""
        <div class='sla-banner'>
            ⚡ <b>AUTOMATED TRIAGE & DISPATCH SLA:</b> <span style='color:#fff; font-size:14px;'>{elapsed}s</span> [{status_txt}]<br>
            🎯 <b>BENCHMARK:</b> &lt; 2.5s (Human Operator Baseline: ~270s)
        </div>
        """, unsafe_allow_html=True)

st.divider()

if st.session_state["step"] == 0:
    st.markdown("<div class='pulsing-call-btn'>", unsafe_allow_html=True)
    if st.button("📞 🚨 INCOMING 911 CALL — CLICK TO ANSWER EMERGENCY DISPATCH", use_container_width=True):
        st.session_state["step"] = 1
        st.session_state["triage_id"] = f"TRI-TCR-{time.time_ns()}"
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)
    st.info("System Standby. Incoming 911 Signal Detected. Click button above to initiate response pipeline.")

else:
    if st.session_state["step"] == 1:
        audio_sound_url = STATION_METADATA["beep_sound"]
        loop_audio = "false"
    else:
        audio_sound_url = STATION_METADATA["alarm_sound"]
        loop_audio = "true"

    st.components.v1.html(f"""
        <div style="display:flex; align-items:center; justify-content:flex-end; padding-bottom: 4px;">
            <button onclick="var a=document.getElementById('siren-audio'); a.paused?a.play():a.pause();" 
                    style="background:#1a0000; border:1px solid #ff3333; color:#ff3333; 
                           padding:4px 10px; font-family:'Chakra Petch',sans-serif; 
                           font-weight:700; border-radius:4px; cursor:pointer; font-size:11px;">
                🔊 MUTE / UNMUTE AUDIO
            </button>
            <audio id="siren-audio" autoplay {'loop' if loop_audio == 'true' else ''} src="{audio_sound_url}"></audio>
        </div>
    """, height=35)

    current_step = st.session_state["step"]

    col_video, col_chat = st.columns([1.5, 1.5])

    # --- IMPLEMENTED DUAL-TAB CCTV VIEW (OPTICAL VS THERMAL VISION AI) ---
    # --- CCTV TABS (Standard & Thermal) ---
    from pathlib import Path

    # Locate local video asset relative to current script directory
    VIDEO_PATH = Path(__file__).parent / "assets" / "cctv_fire.mp4"

    with col_video:
        tab1, tab2 = st.tabs(["📹 Standard CCTV (Visual)", "🔥 Vision AI Thermal Layer"])

        with tab1:
            if VIDEO_PATH.is_file():
                # Standard video player (starts at 0.0s)
                st.video(str(VIDEO_PATH), autoplay=True, loop=True, muted=True, start_time=0)
            else:
                st.error(f"Video file not found at {VIDEO_PATH}")

        with tab2:
            st.markdown("""
                <div style="background: #1a0000; border: 1px solid #ff3333; color: #ff3333; 
                            padding: 6px 10px; font-family: monospace; font-size: 11px; 
                            border-radius: 4px; margin-bottom: 8px;">
                    🔥 [VISION AI THERMAL DETECTOR]: ANOMALY DETECTED (> 650°C)<br>
                    📍 LOCATION: PLATFORM 2 WEST — TOTTENHAM COURT ROAD STATION
                </div>
            """, unsafe_allow_html=True)

            if VIDEO_PATH.is_file():
                # Thermal layer player (differentiated by start_time=1 to avoid duplicate ID error)
                st.video(str(VIDEO_PATH), autoplay=True, loop=True, muted=True, start_time=1)
            else:
                st.error(f"Video file not found at {VIDEO_PATH}")
                # Apply HTML overlay elements using a floating container
                st.markdown("""
                    <style>
                        /* Target the parent container of tab2 to position elements relatively */
                        [data-testid="stVerticalBlock"] > div:has(.thermal-overlay-marker) {
                            position: relative;
                        }
                    </style>
                    <div class="thermal-overlay-marker" style="display:none;"></div>
                    <div style="position: absolute; top: 40px; left: 20px; background: rgba(0,0,0,0.85); 
                                border: 1px solid #ff3300; color: #00ffcc; font-family: monospace; 
                                padding: 6px 10px; font-size: 11px; font-weight: bold; z-index: 99; border-radius: 4px;">
                        [ANOMALY DETECTED]: THERMAL THRESHOLD EXCEEDED (> 650°C)<br>
                        [LOCATION]: PLATFORM 2 WEST — TOTTENHAM COURT ROAD
                    </div>
                    <div style="position: absolute; top: 35%; left: 32%; width: 38%; height: 35%; 
                                border: 2px dashed #ff0000; background: rgba(255, 0, 0, 0.25); 
                                box-shadow: 0 0 15px rgba(255, 0, 0, 0.6); z-index: 98; pointer-events: none;">
                        <span style="position: absolute; top: -18px; left: 0; background: #ff0000; 
                                     color: #ffffff; font-size: 9px; font-family: monospace; 
                                     font-weight: bold; padding: 2px 5px;">
                            YOLOv8: FIRE 99.4% CONFIDENCE
                        </span>
                    </div>
                """, unsafe_allow_html=True)
    with col_chat:
        st.subheader("🚨 911 EMERGENCY RESPONSE CHAT")

        chat_html = "<div class='chat-container'>"
        chat_html += "<div class='chat-header'>🚨 CONNECTED TO EMERGENCY DISPATCH LINE 911</div>"

        if current_step >= 1:
            chat_html += "<div class='chat-bubble-operator'><b>911 OPERATOR:</b> 911 Emergency, what is your location and emergency?</div>"
            chat_html += "<div class='chat-bubble-caller'><b>CALLER:</b> Help! Heavy fire broke out at Tottenham Court Road Station, Platform 2! Send help!</div>"
        if current_step >= 2:
            chat_html += "<div class='chat-bubble-operator'><b>911 OPERATOR:</b> Stay calm! We have pinpointed Tottenham Court Road. Launching autonomous emergency units right now!</div>"
            chat_html += f"<div class='chat-bubble-system'>[SYSTEM INGEST]: Vision AI verified fire on Platform 2 ({people_count} civilians detected).</div>"
        if current_step >= 3:
            chat_html += "<div class='chat-bubble-system'>[COORDINATOR AGENT]: Level 9 Hazard verified. Requesting LFB + TfL Sub-surface units.</div>"
        if current_step >= 4:
            chat_html += "<div class='chat-bubble-system'>[ALLOCATOR AGENT]: Executing Daytona Cloud Sandbox for 0-hallucination unit routing.</div>"
        if current_step >= 6:
            chat_html += "<div class='chat-bubble-system' style='border-color:#00ffcc; color:#00ffcc;'>[DISPATCH COMPLETED]: Unit-Alpha-Fire dispatched to station!</div>"

        chat_html += "</div>"
        st.markdown(chat_html, unsafe_allow_html=True)

    c_btn1, c_btn2, _ = st.columns([1, 1, 2])
    with c_btn1:
        if st.button("⏩ NEXT AGENT STEP", use_container_width=True):
            if st.session_state["step"] < 6:
                st.session_state["step"] += 1
                st.rerun()
    with c_btn2:
        if st.button("🔄 RESET DEMO PIPELINE", use_container_width=True):
            st.session_state["step"] = 0
            st.rerun()

    st.divider()

    col_topo, col_telem = st.columns([2.3, 1.0])

    with col_topo:
        st.subheader("🌐 AUTONOMOUS MULTI-AGENT PIPELINE WORKFLOW")

        a0, a1, a2, a3, a4, a5 = st.columns(6)
        agents = [
            {"name": "0. Call Intake", "title": "Voice Receiver", "body": "911 Signal<br>Parsed."},
            {"name": "1. Vision AI", "title": "YOLOv8 Stream", "body": "Frame buffer.<br>Fire confirmed."},
            {"name": "2. Coordinator", "title": "Triage Agent", "body": "Threat Level 9.<br>Sub-surface."},
            {"name": "3. Allocator", "title": "Resource Eng.", "body": "LFB Unit<br>Selected."},
            {"name": "4. Safety Guard", "title": "Daytona Engine", "body": "Haversine.<br>0 Hallucination."},
            {"name": "5. Dispatcher", "title": "Fleet Command", "body": "Unit Dispatched.<br>En route."}
        ]

        cols = [a0, a1, a2, a3, a4, a5]
        for idx, (col, ag) in enumerate(zip(cols, agents)):
            with col:
                if current_step > idx + 1:
                    card_class = "topology-card done"
                    badge_class = "status-completed"
                    status_txt = "DONE"
                elif current_step == idx + 1:
                    card_class = "topology-card active"
                    badge_class = "status-processing"
                    status_txt = "RUNNING"
                else:
                    card_class = "topology-card"
                    badge_class = "status-standby"
                    status_txt = "STANDBY"

                st.markdown(f"""
                <div class='{card_class}'>
                    <span class='agent-status {badge_class}'>{status_txt}</span>
                    <div style='font-weight:bold; color:#fff; font-size:10px;'>{ag['name']}</div>
                    <div style='color:#ffcc00; font-size:9px; font-weight:600;'>{ag['title']}</div>
                    <div class='agent-body' style='margin-top:2px;'>{ag['body']}</div>
                </div>
                """, unsafe_allow_html=True)

    with col_telem:
        st.subheader("📊 SENSOR TELEMETRY")
        st.markdown(f"""
        <div class='telemetry-container'>
            <div class='telem-header'>📡 LIVE INFORMATION FROM TfL (TRANSPORT FOR LONDON)</div>
            <div class='telem-label'>PLATFORM 2 OCCUPANCY</div>
            <div class='telem-value'>{people_count} People Detected</div>
        """, unsafe_allow_html=True)
        st.progress(people_prog)

        st.markdown(f"""
            <div class='telem-label'>SUB-SURFACE TRAIN OCCUPANCY</div>
            <div class='telem-value'>{train_count} Passengers (# Central-04)</div>
        """, unsafe_allow_html=True)
        st.progress(0.88)

        st.markdown("</div>", unsafe_allow_html=True)

    with st.expander("🧠 AGENT THOUGHT PROCESS STREAM (LLM REASONER TRACE & RAW PAYLOADS)",
                     expanded=(current_step >= 2)):
        r_col1, r_col2 = st.columns(2)
        with r_col1:
            st.markdown("<b>🔍 Agent Reasoning Chain:</b>", unsafe_allow_html=True)
            reasoning_logs = []
            if current_step >= 1:
                reasoning_logs.append(
                    "• [Call Intake Agent]: Extracted keywords: 'heavy fire', 'Tottenham Court Road', 'Platform 2'.")
            if current_step >= 2:
                reasoning_logs.append(
                    "• [Vision AI Agent]: Frame buffer analyzed. Smoke opacity @ 84% -> Elevated threat level.")
            if current_step >= 3:
                reasoning_logs.append(
                    "• [Coordinator Agent]: Evaluated sub-surface location -> Escalated from Level 5 to Level 9 Hazard.")
            if current_step >= 4:
                reasoning_logs.append(
                    "• [Allocator Agent]: Initialized Daytona Sandbox -> Querying nearest bases with Haversine algorithm.")
            if current_step >= 5:
                reasoning_logs.append(
                    "• [Safety Guard Agent]: Verified 0-hallucination route distance (1.42 km) -> Approved dispatch.")
            if current_step >= 6:
                reasoning_logs.append("• [Dispatcher Agent]: Fleet Command command signal sent to Unit-Alpha-Fire.")

            for log in reasoning_logs:
                st.write(log)

        with r_col2:
            st.markdown("<b>📦 Active Step Payload:</b>", unsafe_allow_html=True)
            payload_data = {
                "step_index": current_step,
                "incident_location": STATION_METADATA["name"],
                "hazard_level": 9 if current_step >= 3 else 3,
                "civilians_at_risk": people_count,
                "daytona_sandbox_status": "EXECUTED" if current_step >= 4 else "PENDING"
            }
            st.json(payload_data)

    if current_step >= 4:
        verification_payload = execute_deterministic_distance_in_daytona(
            STATION_METADATA["lat"],
            STATION_METADATA["lon"],
            AVAILABLE_BASES
        )

        if current_step >= 6:
            units_list = verification_payload.get("units", [])
            dispatched_unit = units_list[0] if units_list else {}
            u_id = dispatched_unit.get("base_id") or dispatched_unit.get("id") or "Unit-Alpha-Fire"
            u_type = dispatched_unit.get("unit_type") or dispatched_unit.get("type") or "London Fire Brigade Engine"

            st.markdown(f"""
            <div class='dispatch-confirmation-card'>
                <div style='color:#00ffcc; font-weight:800; font-size:16px;'>✅ AUTOMATED DISPATCH CONFIRMED — FIRST RESPONDERS EN ROUTE</div>
                <div style='display:flex; justify-content:space-between; margin-top:8px; font-family:"JetBrains Mono", monospace;'>
                    <div><b>ASSIGNED UNIT:</b> <span style='color:#ffcc00;'>{u_id}</span> ({u_type})</div>
                    <div><b>ESTIMATED ETA:</b> <span style='color:#00ffcc;'>3 MINS 12 SECS</span></div>
                    <div><b>ROUTE VERIFICATION:</b> <span style='color:#ffffff;'>Daytona Executed (1.42 km)</span></div>
                </div>
            </div>
            """, unsafe_allow_html=True)

    st.divider()

    # --- NETWORK TELEMETRY & MAPS ---
    import pydeck as pdk
    import streamlit as st

    # --- NETWORK TELEMETRY & MAPS ---
    st.subheader("🌐 NETWORK INCIDENT MAPS")

    # 1. Define Map Coordinates
    TOTTENHAM_COURT_ROAD = [-0.1299, 51.5165]
    FIRE_ENGINE_ALPHA = [-0.1250, 51.5180]
    FIRE_ENGINE_BETA = [-0.1350, 51.5140]
    GOODGE_STREET = [-0.1338, 51.5205]
    OXFORD_CIRCUS = [-0.1418, 51.5152]

    # 2. Prepare Data Structures
    nodes_data = [
        {"name": "Tottenham Court Road (CLOSED - FIRE)", "coordinates": TOTTENHAM_COURT_ROAD, "color": [255, 0, 0, 220],
         "radius": 90},
        {"name": "Unit-Alpha-Fire (En Route)", "coordinates": FIRE_ENGINE_ALPHA, "color": [255, 200, 0, 255],
         "radius": 45},
        {"name": "Unit-Beta-Support (Standby)", "coordinates": FIRE_ENGINE_BETA, "color": [255, 200, 0, 255],
         "radius": 45},
        {"name": "Diversion: Goodge St Station", "coordinates": GOODGE_STREET, "color": [0, 200, 255, 200],
         "radius": 35},
        {"name": "Diversion: Oxford Circus Station", "coordinates": OXFORD_CIRCUS, "color": [0, 200, 255, 200],
         "radius": 35},
    ]

    route_data = [
        {"from_name": "Unit-Alpha-Fire", "to_name": "Tottenham Court Road",
         "path": [FIRE_ENGINE_ALPHA, TOTTENHAM_COURT_ROAD]}
    ]

    bus_diversion_data = [
        {"path": [[-0.1380, 51.5160], [-0.1299, 51.5165], [-0.1220, 51.5170]]}
    ]

    # 3. Explicitly Define All PyDeck Layers BEFORE UI Tabs
    scatterplot_layer = pdk.Layer(
        "ScatterplotLayer",
        data=nodes_data,
        get_position="coordinates",
        get_fill_color="color",
        get_radius="radius",
        pickable=True,
    )

    route_layer = pdk.Layer(
        "PathLayer",
        data=route_data,
        get_path="path",
        get_color=[255, 200, 0, 255],
        width_min_pixels=4,
    )

    bus_layer = pdk.Layer(
        "PathLayer",
        data=bus_diversion_data,
        get_path="path",
        get_color=[0, 180, 255, 180],
        width_min_pixels=3,
        dash_justified=True,
    )

    view_state = pdk.ViewState(
        longitude=-0.1300,
        latitude=51.5165,
        zoom=14.5,
        pitch=45,
    )

    # 4. Render UI Tabs
    tab_gis, tab_schematic, tab_layout = st.tabs([
        "📍 Tactical GIS Telemetry",
        "🚇 TfL Tube Network Impact",
        "🗺️ Station Blueprint & Exit Plan"
    ])

    with tab_gis:
        st.pydeck_chart(
            pdk.Deck(
                layers=[scatterplot_layer, route_layer, bus_layer],
                initial_view_state=view_state,
                map_style="mapbox://styles/mapbox/dark-v11",
                tooltip={"text": "{name}"},
            )
        )

    with tab_schematic:
        st.markdown("""
            <div style="background-color: #1a0000; border: 1px solid #ff3333; padding: 10px; border-radius: 6px; margin-bottom: 10px;">
                <strong style="color: #ff3333;">🚨 ACTIVE LINE SECTOR DISRUPTIONS:</strong><br>
                • 🔴 <strong>Central Line:</strong> Suspended between Marble Arch & Bank.<br>
                • 🖤 <strong>Northern Line:</strong> Severe delays (Tottenham Court Road bypassed).
            </div>
        """, unsafe_allow_html=True)
        st.image("assets/london_tube_map.jpg", caption="TfL Real-time Network Disruption Topology",
                 use_container_width=True)

    with tab_layout:
        st.markdown("""
            <div style="background-color: #0d1b2a; border: 1px solid #00b4d8; padding: 10px; border-radius: 6px; margin-bottom: 10px;">
                <strong style="color: #90e0ef;">📍 TOTTENHAM COURT ROAD GROUND TACTICAL SCHEMATIC:</strong><br>
                • <strong>Exit 1 (Oxford St West):</strong> Primary access for First Responders (LFB Engine Unit-Alpha).<br>
                • <strong>Exit 2 (Dominion Theatre):</strong> Main civilian evacuation corridor.<br>
                • <strong>Exits 3 & 4 (Centrepoint):</strong> Secured fallback extraction points.
            </div>
        """, unsafe_allow_html=True)
        st.image("assets/tcr_station_map.jpg",
                 caption="Tottenham Court Road Station Exit Blueprint & Surrounding Concourse",
                 use_container_width=True)

    st.write("---")

    # --- PASSENGER & DIVERSION ADVISORY CARD ---
    st.error("🚨 CRITICAL ADVISORY: TOTTENHAM COURT ROAD STATION CLOSED")

    col_adv1, col_adv2, col_adv3 = st.columns(3)

    with col_adv1:
        st.markdown("""
            **🚌 Surface Bus Reroutes**
            * **Route 14 & 55:** Board at **Stop ME (Oxford St)** via surface bypass.
            * **Route 73:** Diverted via Bloomsbury Way.
        """)

    with col_adv2:
        st.markdown("""
            **🚶 Pedestrian Evacuation**
            * **Central Line Passengers:** Walk west to **Oxford Circus** (6 min walk).
            * **Northern Line Passengers:** Walk north to **Goodge Street** (4 min walk).
        """)

    with col_adv3:
        st.markdown("""
            **⚡ Automated TfL Interlock**
            * Station barriers locked to **Exit Only**.
            * Vent extraction fans engaged to **Sub-surface Mode 4**.
        """)