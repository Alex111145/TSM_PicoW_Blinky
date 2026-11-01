import os
from dataclasses import dataclass
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = WEB_DIR.parent
# later files win; environment variables win over all files
ENV_FILES = (REPO_DIR / "broker" / "broker_credentials.env", REPO_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_user: str = ""
    mqtt_pass: str = ""
    mqtt_topic: str = "pico/sensor/#"
    state_file: Path = WEB_DIR / "history.json"
    llm_base_url: str = "https://litellm.kube-ext.isc.heia-fr.ch/v1"
    llm_model: str = "qwen3.8:27b"
    llm_api_key: str = ""
    llm_timeout: float = 60.0


def read_env_file(path):
    values = {}
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip()
    return values


def load_settings(env=None, env_files=ENV_FILES):
    values = {}
    for f in env_files:
        values.update(read_env_file(f))
    values.update(os.environ if env is None else env)
    values = {k: v for k, v in values.items() if v}  # empty "MQTT_HOST=" means: use the default
    d = Settings()
    return Settings(
        mqtt_host=values.get("MQTT_HOST", d.mqtt_host),
        mqtt_port=int(values.get("MQTT_PORT", d.mqtt_port)),
        mqtt_user=values.get("MQTT_USER", d.mqtt_user),
        mqtt_pass=values.get("MQTT_PASS", d.mqtt_pass),
        mqtt_topic=values.get("MQTT_TOPIC", d.mqtt_topic),
        state_file=Path(values.get("STATE_FILE", d.state_file)),
        llm_base_url=values.get("LLM_BASE_URL", d.llm_base_url),
        llm_model=values.get("LLM_MODEL", d.llm_model),
        llm_api_key=values.get("LLM_API_KEY", d.llm_api_key),
        llm_timeout=float(values.get("LLM_TIMEOUT", d.llm_timeout)),
    )
