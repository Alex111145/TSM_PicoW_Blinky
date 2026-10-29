import json
import time
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from app.config import load_settings
from app.llm import advice, classify, summarize
from app.store import MISURE_MAX

mcp = FastMCP("pico-sensor", log_level="WARNING")


def read_misure(state_file=None):
    """Last MISURE_MAX readings saved by the web app (oldest first); [] if there is no file yet. Read-only."""
    path = state_file or load_settings().state_file
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data.get("misure", [])[-MISURE_MAX:]


@mcp.tool()
def get_latest_readings(
        n: Annotated[int, Field(ge=1, le=MISURE_MAX, description="number of readings, 1 to 100")] = 10) -> dict:
    """Latest temperature (°C) and humidity (%RH) readings of the room sensor, newest last.
    The Pico sends one reading about every 10 seconds; at most the last 100 are available."""
    now = time.time()
    readings = [{"temperature": m["temperature"], "humidity": m["humidity"],
                 "minutes_ago": round((now - m["ts"]) / 60, 1)} for m in read_misure()[-n:]]
    return {"count": len(readings), "readings": readings}


@mcp.tool()
def assess_climate() -> dict:
    """Statistics of the last 100 readings (now, average, min, max, trend) with an assessment of
    temperature and humidity (ideal: 20-24 °C, 40-60 %RH) and matching advice. Use it before recommending."""
    s = summarize(read_misure())
    if s is None:
        return {"error": "no readings yet"}
    temp, hum = classify(s)
    return {"summary": s, "temperature_assessment": temp, "humidity_assessment": hum, "advice": advice(s)}
