import os
import json
import logging
from dotenv import load_dotenv

try:
    from daytona import Daytona, DaytonaConfig
except ImportError:
    try:
        from daytona_sdk import Daytona, DaytonaConfig
    except ImportError:
        Daytona = None
        DaytonaConfig = None

load_dotenv()


def calculate_dispatch_distances_in_daytona(cctv_lat: float, cctv_lon: float, units: list) -> dict:
    """
    Executes an isolated Python calculation script inside a Daytona cloud sandbox
    to compute exact Haversine distances to emergency units without LLM spatial hallucinations.
    """
    api_key = os.getenv("DAYTONA_API_KEY")
    if not api_key or Daytona is None:
        logging.warning("DAYTONA_API_KEY missing or SDK not installed. Falling back to local execution.")
        return local_haversine_fallback(cctv_lat, cctv_lon, units)

    # Isolated script to execute inside Daytona Sandbox container
    sandbox_script = f"""
import math, json

def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0 # Radius of Earth in kilometers
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

cctv_lat = {cctv_lat}
cctv_lon = {cctv_lon}
units = {json.dumps(units)}

results = []
for u in units:
    dist_km = haversine(cctv_lat, cctv_lon, u["lat"], u["lon"])
    eta_mins = round((dist_km / 50.0) * 60, 1) # Estimated emergency drive speed: 50 km/h
    results.append({{
        "unit_id": u["id"],
        "type": u["type"],
        "distance_km": round(dist_km, 2),
        "eta_minutes": eta_mins,
        "lat": u["lat"],
        "lon": u["lon"]
    }})

results.sort(key=lambda x: x["distance_km"])
print(json.dumps({{"status": "success", "container_engine": "Daytona Cloud Sandbox", "units": results}}))
"""

    try:
        config = DaytonaConfig(api_key=api_key)
        daytona = Daytona(config)
        sandbox = daytona.create()
        container_id = getattr(sandbox, "id", "daytona-sandbox-active")

        response = sandbox.process.code_run(sandbox_script)

        try:
            daytona.remove(sandbox)
        except Exception:
            pass

        output_text = response.result.strip()
        parsed_output = json.loads(output_text)
        parsed_output["container_id"] = container_id
        return parsed_output

    except Exception as e:
        logging.error(f"Daytona Sandbox execution failed: {e}")
        return local_haversine_fallback(cctv_lat, cctv_lon, units)


def local_haversine_fallback(cctv_lat, cctv_lon, units):
    import math
    results = []
    for u in units:
        dlat = math.radians(u["lat"] - cctv_lat)
        dlon = math.radians(u["lon"] - cctv_lon)
        a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(cctv_lat)) * math.cos(math.radians(u["lat"])) * math.sin(
            dlon / 2) ** 2
        dist = 6371.0 * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))
        results.append({
            "unit_id": u["id"],
            "type": u["type"],
            "distance_km": round(dist, 2),
            "eta_minutes": round((dist / 50.0) * 60, 1),
            "lat": u["lat"],
            "lon": u["lon"]
        })
    results.sort(key=lambda x: x["distance_km"])
    return {
        "status": "fallback_local",
        "container_engine": "Local Fallback Runner",
        "container_id": "local-fallback-01",
        "units": results
    }