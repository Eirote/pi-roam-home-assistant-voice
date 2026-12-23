"""Run the actual HA conversation platform against a loopback bridge."""

import json
from pathlib import Path

import pytest
import pytest_socket
from aiohttp import web
from aiohttp.test_utils import TestServer
from homeassistant.components import conversation
from homeassistant.core import Context
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from custom_components.pi_roam.api import normalize_url
from custom_components.pi_roam.speech import clean_speech, keep_listening

TOKEN = "a" * 43


@pytest.fixture
async def ready(hass, enable_custom_integrations):
    pytest_socket.enable_socket()
    pytest_socket.socket_allow_hosts(["127.0.0.1"], allow_unix_socket=True)
    for component in ("persistent_notification", "homeassistant", "conversation"):
        assert await async_setup_component(hass, component, {})
    await hass.async_block_till_done()
    return hass


@pytest.fixture
async def bridge():
    state = {"posts": [], "version": 1, "status": 200}

    async def handle(req):
        if req.headers.get("Authorization") != "Bearer " + TOKEN:
            return web.Response(status=401)
        if req.method == "GET":
            return web.json_response({"version": state["version"]})
        data = await req.json()
        state["posts"].append(data)
        if state["status"] != 200:
            return web.Response(
                status=state["status"],
                text="sensitive server data",
                headers={"Location": "/api/voice/v1/conversation"},
            )
        return web.json_response(
            {
                "requestId": state.get("id", data["requestId"]),
                "speech": "**Hallo**! 😊 Noch eine Frage?",
            }
        )

    app = web.Application()
    app.router.add_get("/api/voice/v1/health", handle)
    app.router.add_post("/api/voice/v1/conversation", handle)
    async with TestServer(app) as server:
        yield str(server.make_url("/")), state


async def configure(hass, url, token):
    flow = hass.config_entries.flow
    initial = await flow.async_init("pi_roam", context={"source": "user"})
    assert initial["type"] == "form"
    result = await flow.async_configure(
        initial["flow_id"], {"url": url, "token": token}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


async def ask(hass, entry, text):
    agent = er.async_get(hass).async_get_entity_id(
        "conversation", "pi_roam", entry.entry_id
    )
    assert agent
    return await conversation.async_converse(
        hass,
        text,
        context=Context(),
        language="de",
        conversation_id=None,
        agent_id=agent,
    )


async def test_flow_rejects_wrong_token_and_protocol(ready, bridge):
    url, state = bridge
    assert (await configure(ready, url, "b" * 43))["errors"]["base"] == "invalid_auth"
    state["version"] = 2
    assert (await configure(ready, url, TOKEN))["errors"]["base"] == "unsupported"


async def test_conversation(ready, bridge):
    url, state = bridge
    result = await configure(ready, url, TOKEN)
    assert result["type"] == "create_entry"
    entry = result["result"]
    events = []
    entry_id = entry.entry_id
    ready.bus.async_listen("pi_roam_conversation_activity", events.append)

    def sensor(domain, key):
        return ready.states.get(
            er.async_get(ready).async_get_entity_id(
                domain, "pi_roam", entry_id + "_" + key
            )
        ).state

    assert sensor("binary_sensor", "api_connectivity") == "on"
    answer = await ask(ready, entry, "Test prompt")
    assert answer.response.speech["plain"]["speech"] == "Hallo! Noch eine Frage?"
    assert answer.continue_conversation
    assert sensor("sensor", "last_conversation_result") == "completed"
    for index, status in enumerate([307, 409, 504, 200], 2):
        state.update(status=status, id="wrong-id")
        failed = await ask(ready, entry, "Test prompt")
        assert not failed.continue_conversation
        assert failed.response.error_code is not None
        assert "sensitive" not in str(failed.response.speech)
        assert len(state["posts"]) == index
    await ready.async_block_till_done()
    assert sensor("sensor", "last_conversation_result") == "failed"
    assert sensor("binary_sensor", "processing_conversation") == "off"
    assert len(events) == 10
    assert "Test prompt" not in str(events) and TOKEN not in str(events)
    assert len({x["requestId"] for x in state["posts"]}) == 5
    assert await ready.config_entries.async_unload(entry_id)


@pytest.mark.parametrize(
    "bad",
    [
        "http://pi.local",
        "https://user:pw@example.org",
        "https://pi.local/path",
        "https://pi.local?token=foo",
        "ftp://localhost",
        "",
    ],
)
def test_invalid_origin(bad):
    with pytest.raises(ValueError):
        normalize_url(bad)


def test_speech():
    assert (
        clean_speech("<think>secret</think> [Wert](https://example.org): **24 °C** 🌞")
        == "Wert: 24 °C"
    )
    assert not keep_listening("auto", "Warum? Darum.")
    assert keep_listening("auto", "Noch Kaffee?")
    assert not keep_listening("off", "Noch Kaffee?")
    assert keep_listening("always", "Fertig.")


def test_packaging():
    root = Path(__file__).resolve().parents[1]
    path = root / "custom_components/pi_roam"
    assert [p for p in path.parent.glob("*/manifest.json")] == [path / "manifest.json"]
    manifest = json.loads((path / "manifest.json").read_text())
    assert manifest["domain"] == path.name
    assert (
        manifest["version"]
        == json.loads((root / "package.json").read_text())["version"]
    )
    assert (path / "brand/icon.png").is_file()

    def keys(d):
        return {k: keys(v) if isinstance(v, dict) else None for k, v in d.items()}

    for lang in ("de", "en"):
        assert keys(
            json.loads((path / f"translations/{lang}.json").read_text())
        ) == keys(json.loads((path / "strings.json").read_text()))


async def test_options_and_reconfigure(ready, bridge):
    url, _state = bridge
    entry = (await configure(ready, url, TOKEN))["result"]
    assert (await configure(ready, url, TOKEN))["reason"] == "already_configured"
    flow = ready.config_entries.options
    form = await flow.async_init(entry.entry_id)
    result = await flow.async_configure(form["flow_id"], {"follow_up": "off"})
    assert result["type"] == "create_entry"
    await ready.async_block_till_done(wait_background_tasks=True)
    assert not (await ask(ready, entry, "Hallo")).continue_conversation
    flow = ready.config_entries.flow
    form = await flow.async_init(
        "pi_roam", context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    result = await flow.async_configure(
        form["flow_id"], {"url": url, "token": "b" * 43}
    )
    assert result["errors"]["base"] == "invalid_auth"
    assert entry.data["token"] == TOKEN
    assert await ready.config_entries.async_unload(entry.entry_id)
