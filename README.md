# 🥬 冰箱剩食食譜小幫手

線上版本：https://fridge-recipe-helper.onrender.com（需要密碼；免費方案閒置會休眠，第一次打開要等一下）

用冰箱裡剩下的食材，讓 Gemini 組合出 2～3 道做得出來的食譜；煮到一半缺材料，可以直接在食譜下方問怎麼替代。

- 前端：React + TypeScript（Vite）
- 後端：Python FastAPI + google-genai SDK
- 資料庫：SQLite（存常備調味料清單）

## 資料夾結構

```
fridge-recipe-helper/
├── README.md
├── .gitignore
├── backend/
│   ├── requirements.txt
│   ├── .env.example          ← 複製成 .env 填 API Key
│   ├── app/
│   │   ├── main.py           ← FastAPI 進入點、CORS、掛載路由
│   │   ├── config.py         ← 讀環境變數（API Key、模型名稱、DB 路徑）
│   │   ├── database.py       ← SQLite 建表與調味料 CRUD
│   │   ├── schemas.py        ← Pydantic 格式（API 用 + 給 Gemini 的 JSON Schema）
│   │   ├── prompts.py        ← 所有 Prompt 集中在這裡
│   │   ├── gemini_client.py  ← 包裝 google-genai 呼叫與錯誤處理
│   │   └── routers/
│   │       ├── seasonings.py ← GET/POST/PATCH/DELETE /api/seasonings
│   │       ├── recognize.py  ← POST /api/recognize（第二階段：看圖辨識）
│   │       ├── recipes.py    ← POST /api/recipes（生成食譜 + 檢查有沒有亂加食材）
│   │       └── chat.py       ← POST /api/chat（邊煮邊問）
│   ├── tests/test_api.py     ← 不需 API Key 的自動測試（假的 Gemini）
│   └── data/app.db           ← 第一次啟動自動建立
└── frontend/
    ├── package.json
    ├── vite.config.ts        ← /api 自動轉到 127.0.0.1:8000
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx           ← 整體流程：食材 → 調味料 → 需求 → 食譜
        ├── api.ts            ← 呼叫後端的函式
        ├── types.ts          ← 與後端對應的型別
        ├── storage.ts        ← localStorage（重新整理不會丟掉食材和食譜）
        ├── index.css         ← 手機優先的樣式
        └── components/
            ├── IngredientInput.tsx  ← 手動新增／刪除食材、改數量
            ├── PhotoUpload.tsx      ← 拍照上傳 + 確認辨識結果
            ├── SeasoningPicker.tsx  ← 勾選／新增／刪除常備調味料
            ├── RecipeCard.tsx       ← 食譜卡（步驟可點擊打勾）
            └── CookingChat.tsx      ← 每道食譜下方的對話框
```

## 本機啟動

需要：Python 3.10 以上、Node.js 18 以上、一把 Gemini API Key（到 Google AI Studio 申請）。

### 1. 後端（第一個終端機）

macOS / Linux：
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # 打開 .env，填入 GEMINI_API_KEY
uvicorn app.main:app --reload --port 8000
```

Windows（PowerShell）：
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env        # 用記事本打開 .env，填入 GEMINI_API_KEY
uvicorn app.main:app --reload --port 8000
```

啟動後打開 http://127.0.0.1:8000/docs 可以看到所有 API 並直接測試；
http://127.0.0.1:8000/api/health 會顯示目前用的模型和 API Key 有沒有設定。

### 2. 前端（第二個終端機）

```bash
cd frontend
npm install
npm run dev
```

打開 http://localhost:5173 。
想用手機邊煮邊看：手機和電腦連同一個 Wi-Fi，打開終端機顯示的 `Network: http://192.168.x.x:5173`。

### 3. 跑測試（選用）

```bash
cd backend
pytest -q
```

## API 一覽

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/seasonings` | 取得常備調味料（含勾選狀態） |
| POST | `/api/seasonings` | 新增 `{ "name": "米酒" }` |
| PATCH | `/api/seasonings/{id}` | 更新勾選 `{ "checked": false }` |
| DELETE | `/api/seasonings/{id}` | 刪除 |
| POST | `/api/recognize` | multipart 上傳圖片 `file`，回傳 `{ items: [{name, quantity, confidence}] }` |
| POST | `/api/recipes` | `{ ingredients, seasonings, requirements }` → `{ recipes, warnings }` |
| POST | `/api/chat` | `{ recipe, ingredients, seasonings, messages }` → `{ reply }` |

## 防止 AI 亂加食材的兩層保護

1. **Prompt 限制**（`prompts.py`）：規定生鮮食材只能用清單裡的、調味料只能用勾選的（水例外），而且名稱要照抄清單。
2. **後端檢查**（`routers/recipes.py` 的 `find_violations`）：比對 AI 回傳的每一樣食材／調味料。發現清單外的東西就帶著「你用了 XXX」的回饋重生一次；第二次還有問題，就把那道菜拿掉並在畫面上顯示原因。

限制：比對是用「名稱互相包含」，所以「蛋」和「皮蛋」會被當成同一樣；步驟文字裡偷加的材料也檢查不到。

## 分階段開發

- **第一階段（手動版）**：把 `frontend/src/App.tsx` 裡的 `ENABLE_PHOTO` 改成 `false`，就只剩手動輸入。先拿來測 Prompt 好不好、AI 會不會亂加東西。
- **第二階段（拍照辨識）**：改回 `true`。照片會先在後端轉正、轉 JPEG、縮到最長邊 1536px 再送給 Gemini；信心「低」的項目預設不勾，使用者確認後才加進食材清單。

## 常見問題

- **畫面顯示「後端沒有設定 GEMINI_API_KEY」**：檢查 `backend/.env` 有沒有填，改完要重新啟動 uvicorn。
- **429 錯誤**：免費額度用完或太頻繁，等一下再試。
- **想換模型**：改 `.env` 的 `GEMINI_MODEL_RECOGNIZE` / `GEMINI_MODEL_RECIPE` / `GEMINI_MODEL_CHAT`，見下方「模型混搭」。
- **出現 503 / 使用的人太多**：Gemini 那邊暫時忙碌。後端會自動重試，再換成備用模型（`GEMINI_FALLBACK_MODELS`）；全部失敗才會顯示錯誤，過一分鐘再試即可。
- **出現「模型不接受這個請求」**：多半是 `thinking_level` 填了模型不支援的值（例如對 gemini-3.8-flash 填 minimal），改 `.env` 或留空即可。

## 模型混搭

| 功能 | 預設模型 | thinking_level | 原因 |
|---|---|---|---|
| 拍照辨識 `/api/recognize` | `gemini-3.8-flash` | `low` | 要看圖，但只是列清單，不需要想太久 |
| 生成食譜 `/api/recipes` | `gemini-3.8-flash` | `medium` | 要同時遵守「不能加清單外食材」等多條規則，讓它多想一點 |
| 邊煮邊問 `/api/chat` | `gemini-3.5-flash-lite` | 不傳（模型預設 minimal） | 回答短、要快、又便宜，適合煮飯時一直問 |

都可以在 `.env` 改，不用動程式碼。Gemini 3 系列的注意事項（程式碼已處理）：

- 不傳 `temperature` / `top_p` / `top_k`：Gemini 3 已棄用，之後的模型傳了會回 400。
- 用 `thinking_level` 取代舊的 `thinking_budget`；`gemini-3.8-flash` 只接受 `low` / `medium` / `high`。
- 對話最後一個回合必須是使用者，`/api/chat` 已經會檢查。
- **iPhone 照片上傳失敗**：HEIC 格式需要先轉 JPG（或在 iPhone 設定 → 相機 → 格式 選「最相容」）。

## 部署到 Render（線上版）

專案根目錄有 `Dockerfile` 和 `render.yaml`，前端會先 build，再由 FastAPI 一起提供網頁，整個 App 只需要一個服務。

1. 到 [Render](https://render.com) 用 GitHub 帳號登入。
2. 選 **New → Blueprint**，選這個 repo，Render 會讀取 `render.yaml`。
3. 建立時填入兩個秘密環境變數：
   - `GEMINI_API_KEY`：你的 Gemini API Key
   - `APP_PASSWORD`：進入網站要輸入的密碼（給老師、同學用）
4. 等建置完成，網址會是 `https://<服務名稱>.onrender.com`。

線上版的保護與限制：

- 有設定 `APP_PASSWORD` 時，打開網頁要先輸入密碼，所有 API 也都會檢查密碼。
- 呼叫 Gemini 的功能有次數上限：每個 IP 每分鐘 10 次、每天 100 次，全站每天 500 次（可在 Render 的環境變數調整）。
- 每個瀏覽器有自己的常備調味料清單（用匿名編號分開存在 SQLite）。
- Render 免費方案 15 分鐘沒人使用會休眠，下次打開要等 30 秒左右；服務重新啟動後 SQLite 會清空，調味料會回到預設的 5 種。
