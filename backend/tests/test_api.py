"""
不用真的打 Gemini 的測試：把 generate_json / generate_text 換成假的。
執行：在 backend 資料夾 `pytest -q`
"""
import io
import os
import tempfile

# 測試用獨立的資料庫，必須在 import app 之前設定
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["GEMINI_API_KEY"] = "test-key"
os.environ["APP_PASSWORD"] = ""  # 測試預設不用密碼
os.environ["STATIC_DIR"] = os.path.join(tempfile.mkdtemp(), "no-web")

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.routers import chat as chat_router
from app.routers import recipes as recipes_router
from app.routers import recognize as recognize_router
from app.schemas import Recipe, RecipeItem, RecipeList, RecognitionResult, RecognizedItem


def make_recipe(name: str, ingredients: list[str], seasonings: list[str]) -> Recipe:
    return Recipe(
        name=name, description="測試", cook_time_minutes=10, difficulty="簡單", servings=1,
        ingredients=[RecipeItem(name=n, amount="適量") for n in ingredients],
        seasonings=[RecipeItem(name=n, amount="少許") for n in seasonings],
        steps=["步驟一"], tips=["撇步"],
    )


@pytest.fixture()
def client():
    from app.security import limiter
    limiter.reset()
    with TestClient(app) as c:
        yield c


def test_seasonings_crud(client):
    names = [s["name"] for s in client.get("/api/seasonings").json()]
    assert names[:5] == ["鹽", "醬油", "糖", "沙拉油", "白胡椒粉"]

    r = client.post("/api/seasonings", json={"name": "米酒"})
    assert r.status_code == 201
    sid = r.json()["id"]
    assert client.post("/api/seasonings", json={"name": "米酒"}).status_code == 409

    r = client.patch(f"/api/seasonings/{sid}", json={"checked": False})
    assert r.json()["checked"] is False
    assert client.delete(f"/api/seasonings/{sid}").status_code == 204
    assert client.delete(f"/api/seasonings/{sid}").status_code == 404


def test_recipes_retry_then_filter(client, monkeypatch):
    calls = []

    async def fake_generate_json(contents, schema, *, model, thinking_level="", system_instruction=None):
        assert model == "gemini-3.8-flash" and thinking_level == "medium"
        calls.append(contents)
        if len(calls) == 1:  # 第一次：有一道偷加豬肉
            return RecipeList(recipes=[
                make_recipe("高麗菜炒蛋", ["高麗菜", "雞蛋"], ["鹽"]),
                make_recipe("豬肉豆腐", ["豆腐", "豬肉"], ["醬油"]),
            ])
        return RecipeList(recipes=[  # 重生後：還是有一道偷加米酒
            make_recipe("高麗菜炒蛋", ["高麗菜", "蛋"], ["鹽", "水"]),
            make_recipe("醬燒豆腐", ["豆腐"], ["醬油", "米酒"]),
        ])

    monkeypatch.setattr(recipes_router, "generate_json", fake_generate_json)
    r = client.post("/api/recipes", json={
        "ingredients": [{"name": "高麗菜", "quantity": "半顆"}, {"name": "雞蛋", "quantity": "2 顆"},
                        {"name": "豆腐", "quantity": "1 盒"}],
        "seasonings": ["鹽", "醬油"],
        "requirements": "15 分鐘內",
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert len(calls) == 2
    assert "豬肉" in calls[1]  # 重生時有帶錯誤回饋
    assert [x["name"] for x in data["recipes"]] == ["高麗菜炒蛋"]
    # 第二次回傳的「水」要從調味料清單拿掉
    assert [s["name"] for s in data["recipes"][0]["seasonings"]] == ["鹽"]
    assert "米酒" in data["warnings"][0]


def test_recognize_preprocesses_image(client, monkeypatch):
    seen = {}

    async def fake_generate_json(contents, schema, *, model, thinking_level="", system_instruction=None):
        assert model == "gemini-3.8-flash" and thinking_level == "low"
        seen["mime"] = contents[0].inline_data.mime_type
        return RecognitionResult(items=[RecognizedItem(name="高麗菜", quantity="半顆", confidence="高")])

    monkeypatch.setattr(recognize_router, "generate_json", fake_generate_json)
    buf = io.BytesIO()
    Image.new("RGBA", (3000, 2000), (0, 200, 0, 255)).save(buf, format="PNG")
    r = client.post("/api/recognize", files={"file": ("fridge.png", buf.getvalue(), "image/png")})
    assert r.status_code == 200, r.text
    assert seen["mime"] == "image/jpeg"
    assert r.json()["items"][0]["name"] == "高麗菜"

    bad = client.post("/api/recognize", files={"file": ("x.png", b"not an image", "image/png")})
    assert bad.status_code == 400


def test_chat(client, monkeypatch):
    seen = {}

    async def fake_generate_text(contents, *, model, thinking_level="", system_instruction=None):
        seen["model"] = model
        seen["roles"] = [c.role for c in contents]
        seen["system"] = system_instruction
        return "可以用一點糖加水代替米酒。"

    monkeypatch.setattr(chat_router, "generate_text", fake_generate_text)
    recipe = make_recipe("醬燒豆腐", ["豆腐"], ["醬油"]).model_dump()
    r = client.post("/api/chat", json={
        "recipe": recipe,
        "ingredients": [{"name": "豆腐", "quantity": "1 盒"}],
        "seasonings": ["醬油", "糖"],
        "messages": [
            {"role": "user", "content": "要煎多久？"},
            {"role": "assistant", "content": "每面約 3 分鐘。"},
            {"role": "user", "content": "沒有米酒怎麼辦？"},
        ],
    })
    assert r.status_code == 200, r.text
    assert seen["roles"] == ["user", "model", "user"]
    assert "醬燒豆腐" in seen["system"]
    assert seen["model"] == "gemini-3.5-flash-lite"


def test_gemini_config_has_no_sampling_params(monkeypatch):
    """Gemini 3 不能再傳 temperature；thinking_level 留空時不傳 thinking_config。"""
    import asyncio
    from app import gemini_client

    captured = []

    class FakeModels:
        async def generate_content(self, *, model, contents, config):
            captured.append((model, config))
            class R:
                text = "好的"
                parsed = None
            return R()

    class FakeClient:
        class aio:
            models = FakeModels()

    monkeypatch.setattr(gemini_client, "get_client", lambda: FakeClient)
    asyncio.run(gemini_client.generate_text(["hi"], model="gemini-3.5-flash-lite"))
    asyncio.run(gemini_client.generate_text(["hi"], model="gemini-3.8-flash", thinking_level="low"))

    (_, cfg1), (_, cfg2) = captured
    assert cfg1.temperature is None and cfg1.thinking_config is None
    assert cfg2.temperature is None and cfg2.thinking_config.thinking_level.value == "LOW"


def test_each_client_has_own_seasonings(client):
    a = {"X-Client-Id": "client-aaaa-1111"}
    b = {"X-Client-Id": "client-bbbb-2222"}
    assert len(client.get("/api/seasonings", headers=a).json()) == 5
    assert client.post("/api/seasonings", json={"name": "米酒"}, headers=a).status_code == 201
    names_a = [x["name"] for x in client.get("/api/seasonings", headers=a).json()]
    names_b = [x["name"] for x in client.get("/api/seasonings", headers=b).json()]
    assert "米酒" in names_a and "米酒" not in names_b
    # B 不能刪 A 的調味料
    sid = next(x["id"] for x in client.get("/api/seasonings", headers=a).json() if x["name"] == "米酒")
    assert client.delete(f"/api/seasonings/{sid}", headers=b).status_code == 404
    # 刪光之後不會自動補回預設
    for x in client.get("/api/seasonings", headers=b).json():
        client.delete(f"/api/seasonings/{x['id']}", headers=b)
    assert client.get("/api/seasonings", headers=b).json() == []


def test_password_required(client, monkeypatch):
    import dataclasses
    from app import security
    monkeypatch.setattr(security, "settings", dataclasses.replace(security.settings, app_password="secret123"))
    assert client.get("/api/seasonings").status_code == 401
    assert client.post("/api/auth/check", headers={"X-App-Password": "wrong"}).status_code == 401
    ok = {"X-App-Password": "secret123"}
    assert client.post("/api/auth/check", headers=ok).status_code == 200
    assert client.get("/api/seasonings", headers=ok).status_code == 200
    assert client.get("/api/health").status_code == 200  # 健康檢查不用密碼


def test_rate_limit(client, monkeypatch):
    import dataclasses
    from app import security

    async def fake_generate_text(contents, *, model, thinking_level="", system_instruction=None):
        return "好的"

    monkeypatch.setattr(chat_router, "generate_text", fake_generate_text)
    monkeypatch.setattr(security, "settings", dataclasses.replace(security.settings, rate_per_minute=2))
    body = {
        "recipe": make_recipe("炒蛋", ["雞蛋"], ["鹽"]).model_dump(),
        "messages": [{"role": "user", "content": "熟了沒？"}],
    }
    codes = [client.post("/api/chat", json=body).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def _fake_client(script, calls):
    """script: 依序回傳的結果；Exception 物件代表丟出錯誤。"""
    class FakeModels:
        async def generate_content(self, *, model, contents, config):
            calls.append((model, config.thinking_config))
            r = script.pop(0)
            if isinstance(r, Exception):
                raise r
            class R:
                text = r
                parsed = None
            return R()

    class FakeClient:
        class aio:
            models = FakeModels()
    return FakeClient


def test_retry_then_fallback_on_503(monkeypatch):
    import asyncio
    from google.genai import errors
    from app import gemini_client

    busy = lambda: errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})
    calls = []
    # 主要模型連續 3 次 503 → 第一個備用模型成功
    fc = _fake_client([busy(), busy(), busy(), "好的"], calls)
    monkeypatch.setattr(gemini_client, "get_client", lambda: fc)
    async def no_sleep(_): return None
    monkeypatch.setattr(gemini_client.asyncio, "sleep", no_sleep)

    text = asyncio.run(gemini_client.generate_text(["hi"], model="gemini-3.8-flash", thinking_level="medium"))
    assert text == "好的"
    assert [m for m, _ in calls] == ["gemini-3.8-flash"] * 3 + ["gemini-3.7-flash"]
    assert calls[0][1] is not None and calls[-1][1] is None  # 備用模型不帶 thinking_level


def test_all_models_busy_gives_friendly_error(monkeypatch):
    import asyncio
    from fastapi import HTTPException
    from google.genai import errors
    from app import gemini_client

    busy = lambda: errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})
    calls = []
    fc = _fake_client([busy() for _ in range(10)], calls)
    monkeypatch.setattr(gemini_client, "get_client", lambda: fc)
    async def no_sleep(_): return None
    monkeypatch.setattr(gemini_client.asyncio, "sleep", no_sleep)
    with pytest.raises(HTTPException) as ei:
        asyncio.run(gemini_client.generate_text(["hi"], model="gemini-3.5-flash-lite"))
    assert ei.value.status_code == 503 and "太多" in ei.value.detail
    assert [m for m, _ in calls] == ["gemini-3.5-flash-lite"] * 3 + ["gemini-3.1-flash-lite"]


def test_bad_key_does_not_fallback(monkeypatch):
    import asyncio
    from fastapi import HTTPException
    from google.genai import errors
    from app import gemini_client

    calls = []
    bad = errors.ClientError(403, {"error": {"code": 403, "message": "denied", "status": "PERMISSION_DENIED"}})
    fc = _fake_client([bad], calls)
    monkeypatch.setattr(gemini_client, "get_client", lambda: fc)
    with pytest.raises(HTTPException):
        asyncio.run(gemini_client.generate_text(["hi"], model="gemini-3.8-flash"))
    assert len(calls) == 1
