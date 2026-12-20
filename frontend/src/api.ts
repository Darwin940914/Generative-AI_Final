import type {
  ChatRequest,
  RecipeRequest,
  RecipeResponse,
  RecognitionResponse,
  Seasoning,
} from "./types";

// 開發時走 vite proxy；部署後前後端同一個網址，也是 /api
const BASE = import.meta.env.VITE_API_BASE ?? "/api";

const PASSWORD_KEY = "appPassword";
const CLIENT_ID_KEY = "clientId";

/** 每個瀏覽器一個匿名編號，讓每個人有自己的調味料清單 */
function getClientId(): string {
  try {
    let id = localStorage.getItem(CLIENT_ID_KEY);
    if (!id) {
      id =
        typeof crypto !== "undefined" && "randomUUID" in crypto
          ? crypto.randomUUID()
          : `c-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
      localStorage.setItem(CLIENT_ID_KEY, id);
    }
    return id;
  } catch {
    return "anonymous-client";
  }
}

export function getSavedPassword(): string {
  try {
    return localStorage.getItem(PASSWORD_KEY) ?? "";
  } catch {
    return "";
  }
}

export function savePassword(pw: string): void {
  try {
    localStorage.setItem(PASSWORD_KEY, pw);
  } catch {
    /* 無痕模式存不了就每次輸入 */
  }
}

/** 密碼錯誤或過期時通知 App 顯示密碼畫面 */
let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: () => void): void {
  onUnauthorized = fn;
}

export class UnauthorizedError extends Error {}

async function request<T>(path: string, init: RequestInit = {}, password?: string): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("X-Client-Id", getClientId());
  const pw = password ?? getSavedPassword();
  if (pw) headers.set("X-App-Password", pw);

  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { ...init, headers });
  } catch {
    throw new Error("連不到伺服器，請檢查網路；如果剛打開網站，可能正在啟動，等 30 秒再試一次。");
  }

  if (res.status === 401) {
    if (password === undefined) onUnauthorized?.();
    throw new UnauthorizedError("密碼不正確。");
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
  health: () => request<{ password_required: boolean }>("/health"),
  checkPassword: (pw: string) => request<{ ok: boolean }>("/auth/check", { method: "POST" }, pw),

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
