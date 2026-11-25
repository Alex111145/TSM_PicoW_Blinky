"""Unit tests: load_settings. The environment is a plain dict and the env files are temporary files, so the
real environment and the real .env are never read."""
from pathlib import Path

from app.config import Settings, load_settings


def test_defaults_without_environment_and_files():
    assert load_settings(env={}, env_files=()) == Settings()


def test_environment_wins_over_files_and_later_files_win(tmp_path):
    first = tmp_path / "broker_credentials.env"
    second = tmp_path / ".env"
    first.write_text("MQTT_USER=from-first\nMQTT_PASS=pass-first\n", encoding="utf-8")
    second.write_text("# comment\nMQTT_USER=from-second\nMQTT_HOST=filehost\n", encoding="utf-8")

    s = load_settings(env={"MQTT_HOST": "envhost"}, env_files=(first, second))

    assert s.mqtt_host == "envhost"     # environment over files
    assert s.mqtt_user == "from-second"  # later file over earlier file
    assert s.mqtt_pass == "pass-first"   # value only in the first file is kept


def test_empty_value_means_default_and_missing_file_is_ignored(tmp_path):
    s = load_settings(env={"MQTT_HOST": "", "LLM_MODEL": ""}, env_files=(tmp_path / "missing.env",))

    assert s.mqtt_host == "localhost"
    assert s.llm_model == Settings().llm_model


def test_values_are_converted_to_their_types():
    s = load_settings(env={"MQTT_PORT": "1884", "LLM_TIMEOUT": "5", "STATE_FILE": "/data/history.json"},
                      env_files=())

    assert s.mqtt_port == 1884
    assert s.llm_timeout == 5.0
    assert s.state_file == Path("/data/history.json")
