import { useState, type FormEvent } from "react";
import { api, savePassword, UnauthorizedError } from "../api";

interface Props {
  onPass: () => void;
}

// 部署到線上時的進入密碼（後端有設定 APP_PASSWORD 才會出現）
export default function PasswordGate({ onPass }: Props) {
  const [pw, setPw] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!pw.trim()) return;
    setLoading(true);
    setError(null);
    try {
      await api.checkPassword(pw.trim());
      savePassword(pw.trim());
      onPass();
    } catch (err) {
      setError(err instanceof UnauthorizedError ? "密碼不正確，再試一次。" : (err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="gate">
      <form className="card gate-card" onSubmit={submit}>
        <h2>請輸入密碼</h2>
        <p className="muted small">這個網站會呼叫 Gemini API，為了避免額度被濫用，需要密碼才能使用。</p>
        <input
          className="full"
          type="password"
          autoComplete="current-password"
          placeholder="密碼"
          value={pw}
          onChange={(e) => setPw(e.target.value)}
          aria-label="密碼"
          autoFocus
        />
        <button className="btn primary full" disabled={loading || !pw.trim()}>
          {loading ? "確認中…" : "進入"}
        </button>
        {error && <p className="error">{error}</p>}
      </form>
    </div>
  );
}
