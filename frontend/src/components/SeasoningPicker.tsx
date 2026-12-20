import { useState, type FormEvent } from "react";
import { api } from "../api";
import type { Seasoning } from "../types";

interface Props {
  seasonings: Seasoning[];
  onChange: (next: Seasoning[]) => void;
  loadError: string | null;
}

// 常備調味料：勾選狀態、新增、刪除都會直接寫進後端 SQLite
export default function SeasoningPicker({ seasonings, onChange, loadError }: Props) {
  const [newName, setNewName] = useState("");
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function toggle(s: Seasoning) {
    const next = !s.checked;
    onChange(seasonings.map((x) => (x.id === s.id ? { ...x, checked: next } : x))); // 先更新畫面
    try {
      await api.setSeasoningChecked(s.id, next);
    } catch (e) {
      onChange(seasonings); // 失敗就還原
      setError((e as Error).message);
    }
  }

  async function add(e: FormEvent) {
    e.preventDefault();
    const name = newName.trim();
    if (!name) return;
    setError(null);
    try {
      const created = await api.addSeasoning(name);
      onChange([...seasonings, created]);
      setNewName("");
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function remove(s: Seasoning) {
    setError(null);
    try {
      await api.deleteSeasoning(s.id);
      onChange(seasonings.filter((x) => x.id !== s.id));
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div>
      {loadError && <p className="error">{loadError}</p>}
      <div className="chips">
        {seasonings.map((s) => (
          <span key={s.id} className="chip-wrap">
            <button
              type="button"
              className={`chip ${s.checked ? "on" : ""}`}
              aria-pressed={s.checked}
              onClick={() => toggle(s)}
            >
              {s.checked ? "✓ " : ""}
              {s.name}
            </button>
            {editing && (
              <button type="button" className="chip-x" aria-label={`刪除 ${s.name}`} onClick={() => remove(s)}>
                ✕
              </button>
            )}
          </span>
        ))}
      </div>

      <div className="row between">
        <form className="row grow" onSubmit={add}>
          <input
            className="grow"
            placeholder="新增常備調味料，例如：米酒"
            value={newName}
            maxLength={30}
            onChange={(e) => setNewName(e.target.value)}
            aria-label="新增調味料"
          />
          <button type="submit" className="btn outline" disabled={!newName.trim()}>
            加入
          </button>
        </form>
        <button type="button" className="btn ghost" onClick={() => setEditing((v) => !v)}>
          {editing ? "完成" : "管理"}
        </button>
      </div>
      {error && <p className="error">{error}</p>}
    </div>
  );
}
