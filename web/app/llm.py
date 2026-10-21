import json
import threading
import time
import urllib.request

CACHE_S = 300  # ask the LLM at most every 5 minutes, otherwise return the cached text
TREND_MIN = 0.5  # °C or %RH change over the window that counts as rising/falling

SYSTEM_PROMPT = (
    "You are an indoor climate assistant. The readings come from a temperature and humidity "
    "sensor in a room. Give 2 or 3 short, practical recommendations for comfort and health. "
    "Refer to the actual numbers. The assessment and the advice given in the data are correct: "
    "follow them and never contradict them (e.g. do not suggest reducing humidity when the air is dry). "
    "Answer in English, plain text without bullet points or headings, at most 60 words."
)


def summarize(misure):
    """Statistics of the readings (oldest first) used for the prompt and the rules."""
    if not misure:
        return None
    t = [m["temperature"] for m in misure]
    h = [m["humidity"] for m in misure]
    return {
        "readings": len(misure),
        "minutes": round((misure[-1]["ts"] - misure[0]["ts"]) / 60),
        "temperature": {"now": t[-1], "avg": round(sum(t) / len(t), 1), "min": min(t), "max": max(t),
                        "trend": trend(t)},
        "humidity": {"now": h[-1], "avg": round(sum(h) / len(h), 1), "min": min(h), "max": max(h),
                     "trend": trend(h)},
    }


def trend(values):
    diff = values[-1] - values[0]
    return "rising" if diff >= TREND_MIN else "falling" if diff <= -TREND_MIN else "stable"


def classify(s):
    t, h = s["temperature"]["now"], s["humidity"]["now"]
    temp = "cold" if t < 18 else "cool" if t < 20 else "comfortable" if t <= 24 else "warm" if t <= 26 else "hot"
    hum = ("very dry" if h < 30 else "slightly dry" if h < 40 else "ideal" if h <= 60
           else "humid" if h <= 70 else "very humid, mould risk")
    return temp, hum


TIPS = {
    "cold": "It is cold: turn the heating up a little and avoid long ventilation.",
    "cool": "It is a bit cool: a slightly higher heating setting would be more comfortable.",
    "warm": "It is warm: ventilate briefly or lower the heating.",
    "hot": "It is hot: ventilate, close blinds against the sun and lower the heating.",
    "very dry": "The air is very dry: use a humidifier or put up plants, ventilate only briefly.",
    "slightly dry": "The air is slightly dry: avoid overheating, plants or a humidifier help.",
    "humid": "The air is humid: open the windows wide for 5-10 minutes (shock ventilation).",
    "very humid, mould risk": "The air is very humid: ventilate several times a day to prevent mould.",
}


def advice(s):
    tips = [TIPS[k] for k in classify(s) if k in TIPS]
    return " ".join(tips or ["The room climate is fine, no action needed."])


def rule_based(s):
    temp, hum = classify(s)
    return (f"Temperature {s['temperature']['now']:.1f} °C ({temp}), "
            f"humidity {s['humidity']['now']:.0f} % ({hum}). " + advice(s))


def build_prompt(s):
    temp, hum = classify(s)
    return (
        f"Last {s['readings']} readings over {s['minutes']} minutes.\n"
        f"Temperature: now {s['temperature']['now']:.1f} °C, average {s['temperature']['avg']} °C, "
        f"min {s['temperature']['min']:.1f}, max {s['temperature']['max']:.1f}, {s['temperature']['trend']} "
        f"(assessment: {temp}).\n"
        f"Humidity: now {s['humidity']['now']:.0f} %, average {s['humidity']['avg']} %, "
        f"min {s['humidity']['min']:.0f}, max {s['humidity']['max']:.0f}, {s['humidity']['trend']} "
        f"(assessment: {hum}; ideal 40-60 %).\n"
        f"Advice: {advice(s)}\n"
        "Write the recommendation for the people in the room."
    )


def ask_llm(settings, prompt):
    """OpenAI-compatible chat completion (Ollama, Groq, OpenRouter, ...). Raises on any error."""
    body = {"model": settings.llm_model, "temperature": 0.3,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]}
    headers = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"
    req = urllib.request.Request(settings.llm_base_url.rstrip("/") + "/chat/completions",
                                 json.dumps(body).encode(), headers)
    with urllib.request.urlopen(req, timeout=settings.llm_timeout) as r:
        text = json.load(r)["choices"][0]["message"]["content"].strip()
    if not text:
        raise ValueError("empty answer")
    return text


class Recommender:
    """Recommendation for the latest readings: LLM if reachable, rules otherwise; cached for CACHE_S."""

    def __init__(self, settings, ask=ask_llm, clock=time.time):
        self.settings = settings
        self.ask = ask
        self.clock = clock
        self.lock = threading.Lock()  # one LLM call at a time
        self.cached = None

    def get(self, misure, refresh=False):
        with self.lock:
            if self.cached and not refresh and self.clock() - self.cached["generated_at"] < CACHE_S:
                return self.cached
            s = summarize(misure)
            if s is None:
                return {"text": "No readings yet: waiting for data from the Pico.", "source": "none",
                        "model": None, "generated_at": self.clock(), "summary": None}
            try:
                text, source, model = self.ask(self.settings, build_prompt(s)), "llm", self.settings.llm_model
            except Exception as e:  # LLM down, timeout, bad answer: the page still gets a recommendation
                print("LLM not available, using rules:", e)
                text, source, model = rule_based(s), "rules", None
            self.cached = {"text": text, "source": source, "model": model,
                           "generated_at": self.clock(), "summary": s}
            return self.cached
