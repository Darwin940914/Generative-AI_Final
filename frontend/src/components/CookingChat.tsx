import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../api";
import type { ChatMessage, Ingredient, Recipe } from "../types";

interface Props {
  recipe: Recipe;
  ingredients: Ingredient[];
  seasonings: string[];
}

const QUICK_QUESTIONS = ["沒有米酒怎麼辦？", "怎麼看熟了沒？", "想做成小份量要怎麼調？", "可以不放糖嗎？"];

export default function CookingChat({ recipe, ingredients, seasonings }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages, loading]);

  async function send(text: string) {
    const content = text.trim();
    if (!content || loading) return;
    const next: ChatMessage[] = [...messages, { role: "user", content }];
    setMessages(next);
    setInput("");
    setError(null);
    setLoading(true);
    try {
      // 只送最近 20 則，避免對話太長
      const res = await api.chat({ recipe, ingredients, seasonings, messages: next.slice(-20) });
      setMessages([...next, { role: "assistant", content: res.reply }]);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    send(input);
  }

  return (
    <div className="chat">
      <div className="chat-log" aria-live="polite">
        {messages.length === 0 && (
          <p className="muted small">煮到一半缺東西、不確定火候，都可以直接問。</p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`bubble ${m.role}`}>
            {m.content}
          </div>
        ))}
        {loading && <div className="bubble assistant typing">思考中…</div>}
        <div ref={bottomRef} />
      </div>

      <div className="quick-picks">
        {QUICK_QUESTIONS.map((q) => (
          <button key={q} type="button" className="chip ghost" disabled={loading} onClick={() => send(q)}>
            {q}
          </button>
        ))}
      </div>

      <form className="row" onSubmit={handleSubmit}>
        <input
          className="grow"
          placeholder="例如：沒有米酒怎麼辦？"
          value={input}
          maxLength={500}
          onChange={(e) => setInput(e.target.value)}
          aria-label="輸入問題"
        />
        <button type="submit" className="btn primary" disabled={loading || !input.trim()}>
          送出
        </button>
      </form>
      {error && <p className="error">{error}</p>}
    </div>
  );
}
