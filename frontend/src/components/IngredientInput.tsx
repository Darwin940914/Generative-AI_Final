import { useState, type FormEvent } from "react";
import type { Ingredient } from "../types";

interface Props {
  ingredients: Ingredient[];
  onChange: (next: Ingredient[]) => void;
}

const QUICK_PICKS = ["雞蛋", "高麗菜", "豆腐", "洋蔥", "番茄", "青蔥", "紅蘿蔔", "白飯"];

export default function IngredientInput({ ingredients, onChange }: Props) {
  const [name, setName] = useState("");
  const [quantity, setQuantity] = useState("");

  const has = (n: string) => ingredients.some((i) => i.name === n);

  function add(n: string, q: string) {
    const trimmed = n.trim();
    if (!trimmed) return;
    if (has(trimmed)) {
      // 已經有就更新數量
      onChange(ingredients.map((i) => (i.name === trimmed ? { ...i, quantity: q.trim() || i.quantity } : i)));
    } else {
      onChange([...ingredients, { name: trimmed, quantity: q.trim() }]);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    add(name, quantity);
    setName("");
    setQuantity("");
  }

  return (
    <div>
      <form className="row" onSubmit={handleSubmit}>
        <input
          className="grow"
          placeholder="食材，如高麗菜"
          value={name}
          onChange={(e) => setName(e.target.value)}
          maxLength={30}
          aria-label="食材名稱"
        />
        <input
          className="qty"
          placeholder="數量"
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
          maxLength={30}
          aria-label="數量"
        />
        <button type="submit" className="btn primary" disabled={!name.trim()}>
          新增
        </button>
      </form>

      <div className="quick-picks">
        {QUICK_PICKS.filter((n) => !has(n)).map((n) => (
          <button key={n} type="button" className="chip ghost" onClick={() => add(n, "")}>
            + {n}
          </button>
        ))}
      </div>

      {ingredients.length === 0 ? (
        <p className="muted">還沒有食材，先加幾樣冰箱裡有的東西吧。</p>
      ) : (
        <>
          <p className="muted small list-count">共 {ingredients.length} 樣，數量可以直接點下去改</p>
          <ul className="ingredient-grid">
            {ingredients.map((ing, idx) => (
              <li key={ing.name} className="ing-card">
                <div className="ing-card-top">
                  <span className="ing-name" title={ing.name}>
                    {ing.name}
                  </span>
                  <button
                    type="button"
                    className="icon-btn small"
                    aria-label={`刪除 ${ing.name}`}
                    onClick={() => onChange(ingredients.filter((_, i) => i !== idx))}
                  >
                    ✕
                  </button>
                </div>
                <input
                  className="ing-qty"
                  value={ing.quantity}
                  placeholder="數量"
                  aria-label={`${ing.name} 的數量`}
                  maxLength={30}
                  onChange={(e) =>
                    onChange(ingredients.map((x, i) => (i === idx ? { ...x, quantity: e.target.value } : x)))
                  }
                />
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
