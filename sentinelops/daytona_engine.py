import os
import json
import uuid
import logging
from dotenv import load_dotenv

# Import Daytona SDK 2.1
try:
    from daytona_sdk import Daytona, DaytonaConfig
except ImportError:
    from daytona import Daytona, DaytonaConfig

load_dotenv()


def execute_deterministic_distance_in_daytona(cctv_lat: float, cctv_lon: float, bases: list) -> dict:
    """
    Spins up an ephemeral Daytona sandbox to execute a sub-100ms Python mathematical
    function (Haversine formula), eliminating LLM geometric hallucinations.
    """
    api_key = os.getenv("DAYTONA_API_KEY")
    if not api_key:
        logging.warning("DAYTONA API key missing. Falling back locally.")
        return get_fallback_results(cctv_lat, cctv_lon, bases)

    # Core mathematical payload executed isolatedly in the cloud
    sandbox_script = f"""
import math, json

def haversine(lat1, lon1, lat2, lon2):
    # Isolated physics: calculating precise distance in KM
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

cctv_loc = ({cctv_lat}, {cctv_lon})
base_stations = {json.dumps(bases)}

results = []
for station in base_stations:
    km_distance = haversine(cctv_loc[0], cctv_loc[1], station["lat"], station["lon"])
    eta_m = round((km_distance / 50.0) * 60, 1) # Estimated emergency response velocity (50km/h)

    results.append({{
        "base_id": station["id"],
        "base_type": station["type"],
        "distance_km": round(km_distance, 2),
        "eta_minutes": eta_m
    }})

results.sort(key=lambda x: x["distance_km"])
# Standardized JSON return payload for the UI dispatcher
print(json.dumps({{
    "status": "success",
    "verified": True,
    "units": results
}}))
"""

    try:
        # Initialize isolated Daytona workspace
        daytona = Daytona(DaytonaConfig(api_key=api_key))
        sandbox = daytona.create(id=f"sentinelops-routing-{uuid.uuid4().hex[:8]}")

        container_badge_id = sandbox.id

        # Execute payload isolatedly
        response = sandbox.process.code_run(sandbox_script)

        # Immediate container cleanup
        daytona.remove(sandbox)

        # Parse verified results
        parsed_payload = json.loads(response.result.strip())
        parsed_payload["container_id"] = container_badge_id
        return parsed_payload

    except Exception as e:
        logging.error(f"DAYTONA Container Execution Error: {e}")
        return get_fallback_results(cctv_lat, cctv_lon, bases, error=True)


def get_fallback_results(cctv_lat, cctv_lon, bases, error=False):
    """Synthetic localized math for demo continuity."""
    import math
    results = []
    for s in bases:
        dlat = math.radians(s["lat"] - cctv_lat)
        dlon = math.radians(s["lon"] - cctv_lon)
        a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(cctv_lat)) * math.cos(math.radians(s["lat"])) * math.sin(
            dlon / 2) ** 2
        dist = 6371.0 * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))
        results.append({"base_id": s["id"], "base_type": s["type"], "distance_km": round(dist, 2),
                        "eta_minutes": round((dist / 50.0) * 60, 1)})
    results.sort(key=lambda x: x["distance_km"])
    return {"status": "fallback_local", "verified": not error, "container_id": "LOC-FALLBACK-01", "units": results}