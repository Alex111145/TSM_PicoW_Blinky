import asyncio
import json
import time
import urllib.request

CACHE_S = 300  # ask the LLM at most every 5 minutes, otherwise return the cached text
COOLDOWN_S = 60  # ?refresh=true asks again only after this, so clicks cannot flood the shared school LLM
TREND_MIN = 0.5  # °C or %RH change over the window that counts as rising/falling
MAX_STEPS = 5  # LLM calls per recommendation; the tool loop stops here

SYSTEM_PROMPT = (
    "You are an indoor climate assistant for a room with a temperature and humidity sensor. "
    "You do not know the readings: get them with the tools (assess_climate first, get_latest_readings "
    "if you need single readings). Then give 2 or 3 short, practical recommendations for comfort, "
    "health and what to wear. Refer to the actual numbers. The assessment and the advice returned by "
    "the tools are correct: follow them and never contradict them (e.g. do not suggest reducing humidity "
    "when the air is dry). Answer in English, plain text without bullet points or headings, at most 60 words."
)
USER_PROMPT = "Write the recommendation for the people in the room."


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


def ask_llm(settings, messages, tools):
    """One OpenAI-compatible chat completion with tools (Ollama, school LLM, ...).
    Returns the assistant message: either "tool_calls" or the final "content". Raises on any error."""
    body = {"model": settings.llm_model, "temperature": 0.3, "messages": messages, "tools": tools}
    headers = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"
    req = urllib.request.Request(settings.llm_base_url.rstrip("/") + "/chat/completions",
                                 json.dumps(body).encode(), headers)
    with urllib.request.urlopen(req, timeout=settings.llm_timeout) as r:
        return json.load(r)["choices"][0]["message"]


async def run_tool_loop(settings, tools, ask=ask_llm):
    """Orchestrator: sends the prompt + tool definitions (no readings), runs every tool call the LLM asks for
    through the MCP client and sends the result back, until the LLM gives the final text or MAX_STEPS.
    Returns (text, names of the tools used)."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": USER_PROMPT}]
    used = []
    for step in range(1, MAX_STEPS + 1):
        msg = await asyncio.to_thread(ask, settings, messages, tools.definitions())
        calls = msg.get("tool_calls") or []
        if not calls:
            text = (msg.get("content") or "").strip()
            if not text:
                raise ValueError("empty answer")
            print(f"tool loop step {step}: final answer")
            return text, used
        messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls})
        for call in calls:
            name, args = call["function"]["name"], call["function"].get("arguments") or {}
            if isinstance(args, str):  # OpenAI format: arguments as a JSON string
                args = json.loads(args or "{}")
            result = await tools.call(name, args)
            print(f"tool loop step {step}: {name}({args}) -> {result[:80]}")
            used.append(name)
            messages.append({"role": "tool", "tool_call_id": call.get("id", name), "name": name, "content": result})
    raise RuntimeError(f"no final answer after {MAX_STEPS} LLM calls")


class Recommender:
    """Recommendation for the latest readings: LLM tool loop over MCP if available, rules otherwise;
    cached for CACHE_S, or for COOLDOWN_S with refresh=True."""

    def __init__(self, settings, tools=None, ask=ask_llm, clock=time.time):
        self.settings = settings
        self.tools = tools  # McpTools (or a fake in tests); None = rules only
        self.ask = ask
        self.clock = clock
        self.lock = asyncio.Lock()  # one tool loop at a time
        self.cached = None

    async def get(self, misure, refresh=False):
        async with self.lock:
            if self.cached and self.clock() - self.cached["generated_at"] < (COOLDOWN_S if refresh else CACHE_S):
                return self.cached
            s = summarize(misure)
            if s is None:
                return {"text": "No readings yet: waiting for data from the Pico.", "source": "none",
                        "model": None, "tools_used": [], "generated_at": self.clock(), "summary": None}
            try:
                if not self.tools:
                    raise RuntimeError("MCP server not connected")
                text, used = await run_tool_loop(self.settings, self.tools, self.ask)
                source, model = "llm", self.settings.llm_model
            except Exception as e:  # LLM or MCP down, timeout, bad answer: the page still gets a recommendation
                print("LLM not available, using rules:", e)
                text, used, source, model = rule_based(s), [], "rules", None
            self.cached = {"text": text, "source": source, "model": model, "tools_used": used,
                           "generated_at": self.clock(), "summary": s}
            return self.cached
