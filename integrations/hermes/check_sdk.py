"""Run with upstream Hermes on PYTHONPATH. No model, user config or live files needed."""
from pathlib import Path
import asyncio
import json
import os
from tempfile import TemporaryDirectory
from install import install


def check(root):
    os.environ["HERMES_HOME"] = str(root)
    from hermes_cli.plugins import PluginManager
    from hermes_cli.plugins_manifest import parse_manifest_file
    from tools.registry import registry
    for name, args in (("BEFORE", "x"), ("AFTER", "x, y")):
        folder = root / name
        folder.mkdir()
        (folder / "sample.py").write_text(f"def example({args}): pass\n")
        os.environ["XUKONG_SOURCE_" + name] = str(folder)
    plugin = install(root / "plugins")
    manifest = parse_manifest_file(plugin / "plugin.yaml", plugin, "user", "")
    manager = PluginManager(owner_home=root)
    manager._load_plugin(manifest)
    def invoke(params):
        return json.loads(registry.dispatch("xieyue_compare", params, scope=manager.scope_key))
    result = invoke({})
    assert result.get("changed_count") == 1, result
    assert result["runtime_verified"] is False
    assert result["changed"][0]["added_call_shapes"]
    assert "error" in invoke({"before": "other"})
    print("Hermes plugin loaded, version comparison and scope checks passed")
    asyncio.run(check_route(invoke))


async def check_route(invoke):
    from aiohttp import web
    from aiohttp.test_utils import TestServer
    from gateway.config import PlatformConfig
    from gateway.platforms.api_server import APIServerAdapter
    from desktop.assistant.hermes_gateway import HermesGateway
    adapter = APIServerAdapter(PlatformConfig(enabled=True, extra={"key": "fixture"}))
    sessions = []

    async def scripted_model(**kwargs):
        sessions.append(kwargs["session_id"])
        result = invoke({})
        return {"completed": True, "final_response": str(result["changed_count"])}, {}

    adapter._run_agent = scripted_model
    app = web.Application()
    app.router.add_post("/v1/chat/completions", adapter._handle_chat_completions)
    async with TestServer(app) as server:
        client = HermesGateway("fixture", server.port)
        answer, sid = await asyncio.to_thread(client.ask, "比较版本", None)
        assert answer == "1"
        second, resumed = await asyncio.to_thread(client.ask, "再次核对", sid)
        assert second == "1" and sid == resumed and sessions == [sid, sid]
    print("Hermes HTTP route and session continuity passed with scripted inference")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        check(Path(tmp))
