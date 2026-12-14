import asyncio
import json

import httpx

from backend.chat import model_reply, settings


def run_stream(monkeypatch, responses, deep=True, ordinary=None):
    monkeypatch.setattr(settings, "ollama_thinking_model", "deep")
    monkeypatch.setattr(settings, "ollama_chat_model", "normal")
    monkeypatch.setattr(settings, "ollama_vulkan", True)
    monkeypatch.setattr(settings, "ollama_chat_cpu", None)
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        response = responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            return [json.loads(line) async for line in model_reply(client, [], "测试", deep, ordinary)]

    return asyncio.run(run()), requests


def test_timeout_falls_back_before_answer(monkeypatch):
    result, calls = run_stream(monkeypatch, [
        httpx.ReadTimeout("test"),
        httpx.Response(200, json={"message":{"content":"完成"}, "done":True}),
    ])
    assert [r["model"] for r in calls] == ["deep", "normal"]
    assert all(r["options"]["num_gpu"] == 0 for r in calls)
    assert result[2]["phase"] == "fallback" and result[-1]["type"] == "done"


def test_incomplete_answer_is_never_spliced(monkeypatch):
    result, calls = run_stream(monkeypatch, [httpx.Response(200,json={"message":{"content":"一部分"}})])
    assert len(calls) == 1
    assert result[-2]["text"] == "一部分"
    assert result[-1]["type"] == "error"


def test_thinking_failure_and_missing_normal_model(monkeypatch):
    result, calls = run_stream(monkeypatch, [httpx.Response(500),httpx.Response(404)])
    assert len(calls) == 2
    assert result[-1]["type"] == "error" and "normal" in result[-1]["message"]


def test_no_thinking_content_exposed(monkeypatch):
    result, _ = run_stream(monkeypatch, [
        httpx.Response(200,json={"message":{"thinking":"private"},"done":True}),
        httpx.Response(200,json={"message":{"content":"完成"},"done":True}),
    ])
    assert "private" not in str(result)
    assert result[-1]["type"] == "done"


def test_light_mode_actual_generation_speed(monkeypatch):
    result, calls = run_stream(monkeypatch, [
        httpx.Response(200,json={"message":{"content":"完成"},"done":True,
                                "eval_count":12,"eval_duration":1500000000}),
    ], deep=False, ordinary="light")
    assert calls[0]["model"] == "light"
    assert result[-1] == {"type":"done", "tokensPerSecond":8.0}


def test_no_output_light_falls_back_to_ordinary(monkeypatch):
    result, calls = run_stream(monkeypatch, [
        httpx.Response(404), httpx.Response(200,json={"message":{"content":"完成"},"done":True})
    ], deep=False, ordinary="light")
    assert [c["model"] for c in calls] == ["light","normal"]
    assert result[-1]["type"] == "done"


def test_runtime_reads_only_local_status(monkeypatch):
    from backend.chat import runtime_info
    monkeypatch.setattr(settings,"ollama_chat_model","normal")
    original = httpx.AsyncClient
    paths = []
    def handle(request):
        paths.append(request.url.path)
        return httpx.Response(200,json={"models":[
            {"name":"normal","size":100,"size_vram":50,"context_length":4096},
            {"name":"other"}]})
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:original(transport=httpx.MockTransport(handle)))
    result=asyncio.run(runtime_info())
    assert paths==["/api/tags","/api/ps"]
    assert result["installed"]==["normal"] and result["online"]
    assert result["loaded"][0]["device"]=="CPU + GPU"


def test_runtime_offline(monkeypatch):
    from backend.chat import runtime_info
    original = httpx.AsyncClient
    def handle(request):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:original(transport=httpx.MockTransport(handle)))
    result=asyncio.run(runtime_info())
    assert not result["online"] and result["warning"]
