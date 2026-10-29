import threading
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse

from .config import WEB_DIR, load_settings
from .llm import Recommender
from .mcp_client import McpTools
from .mqtt_client import start_mqtt
from .store import Store, run_aggregator, run_saver


def create_app(store=None, settings=None, connect=True, recommender=None):
    """connect=False: no MQTT, no MCP server, no background threads, no state file (used by tests).
    recommender: e.g. Recommender(settings, tools=fake_tools, ask=fake_llm) to test without MCP and LLM."""
    settings = settings or load_settings()
    store = store or Store(settings.state_file if connect else None)
    recommender = recommender or Recommender(settings)

    @asynccontextmanager
    async def lifespan(app):
        stop = threading.Event()
        client = None
        stack = AsyncExitStack()
        if connect:
            store.load()
            client = start_mqtt(store, settings)
            threading.Thread(target=run_aggregator, args=(store, stop), daemon=True).start()
            threading.Thread(target=run_saver, args=(store, stop), daemon=True).start()
            if recommender.tools is None:
                tools = McpTools(settings)
                try:
                    await tools.start(stack)
                    recommender.tools = tools
                except Exception as e:  # recommendations fall back to the rules
                    print("MCP server not available:", e)
        yield
        await stack.aclose()
        stop.set()
        if client:
            client.loop_stop()
            client.disconnect()
        store.save()

    app = FastAPI(title="TSM Pico W dashboard", lifespan=lifespan)
    app.state.store = store

    @app.middleware("http")
    async def no_cache(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/", include_in_schema=False)
    @app.get("/index.html", include_in_schema=False)
    def index():
        return FileResponse(WEB_DIR / "index.html")

    @app.get("/misure")
    def misure():
        """Last 100 readings, oldest first: [{"temperature", "humidity", "ts"}, ...]."""
        return store.misure_list()

    @app.get("/api/history")
    def api_history():
        """10-minute averages for 48 h, plus MQTT status and time of the next point (used by the page)."""
        return store.history_view()

    @app.get("/raccomandazione")
    async def raccomandazione(refresh: bool = False):
        """Recommendation from the LLM tool loop over MCP: {"text", "source": "llm"|"rules"|"none", "model",
        "tools_used", "generated_at", "summary"}. Cached for 5 minutes, ?refresh=true asks again."""
        return await recommender.get(store.misure_list(), refresh=refresh)

    return app


app = create_app()
