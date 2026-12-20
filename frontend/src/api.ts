import type {
  ChatRequest,
  RecipeRequest,
  RecipeResponse,
  RecognitionResponse,
  Seasoning,
} from "./types";

// 開發時走 vite proxy；部署時可用 VITE_API_BASE 指到後端網址
const BASE = import.meta.env.VITE_API_BASE ?? "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, init);
  } catch {
    throw new Error("連不到後端，請確認 FastAPI 有在 port 8000 啟動。");
  }

  if (!res.ok) {
    let message = `伺服器錯誤（${res.status}）`;
    try {
      const data = await res.json();
      if (typeof data.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data.detail)) {
        message = "輸入格式有誤：" + data.detail.map((d: { msg: string }) => d.msg).join("、");
      }
    } catch {
      /* 回應不是 JSON 就用預設訊息 */
    }
    throw new Error(message);
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

function jsonBody(method: string, body: unknown): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export const api = {
  listSeasonings: () => request<Seasoning[]>("/seasonings"),
  addSeasoning: (name: string) => request<Seasoning>("/seasonings", jsonBody("POST", { name })),
  setSeasoningChecked: (id: number, checked: boolean) =>
    request<Seasoning>(`/seasonings/${id}`, jsonBody("PATCH", { checked })),
  deleteSeasoning: (id: number) => request<void>(`/seasonings/${id}`, { method: "DELETE" }),

  recognize: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<RecognitionResponse>("/recognize", { method: "POST", body: form });
  },

  generateRecipes: (body: RecipeRequest) =>
    request<RecipeResponse>("/recipes", jsonBody("POST", body)),

  chat: (body: ChatRequest) => request<{ reply: string }>("/chat", jsonBody("POST", body)),
};
