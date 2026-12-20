import { useState } from "react";
import type { Ingredient, Recipe } from "../types";
import CookingChat from "./CookingChat";

interface Props {
  recipe: Recipe;
  ingredients: Ingredient[];
  seasonings: string[];
}

export default function RecipeCard({ recipe, ingredients, seasonings }: Props) {
  const [done, setDone] = useState<boolean[]>(() => recipe.steps.map(() => false));
  const [chatOpen, setChatOpen] = useState(false);
  const finished = done.filter(Boolean).length;

  return (
    <article className="card recipe">
      <header>
        <h3>{recipe.name}</h3>
        <p className="muted">{recipe.description}</p>
        <div className="meta">
          <span className="badge">⏱ {recipe.cook_time_minutes} 分鐘</span>
          <span className={`badge diff-${recipe.difficulty}`}>{recipe.difficulty}</span>
          <span className="badge">🍽 {recipe.servings} 人份</span>
        </div>
      </header>

      <div className="two-col">
        <section>
          <h4>食材</h4>
          <ul className="kv">
            {recipe.ingredients.map((it) => (
              <li key={it.name}>
                <span>{it.name}</span>
                <span className="muted">{it.amount}</span>
              </li>
            ))}
          </ul>
        </section>
        <section>
          <h4>調味料</h4>
          {recipe.seasonings.length === 0 ? (
            <p className="muted small">不用調味料</p>
          ) : (
            <ul className="kv">
              {recipe.seasonings.map((it) => (
                <li key={it.name}>
                  <span>{it.name}</span>
                  <span className="muted">{it.amount}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section>
        <h4>
          步驟 <span className="muted small">（點一下標記完成 {finished}/{recipe.steps.length}）</span>
        </h4>
        <ol className="steps">
          {recipe.steps.map((step, i) => (
            <li key={i}>
              <button
                type="button"
                className={`step ${done[i] ? "done" : ""}`}
                aria-pressed={done[i]}
                onClick={() => setDone((d) => d.map((v, j) => (j === i ? !v : v)))}
              >
                <span className="step-no">{done[i] ? "✓" : i + 1}</span>
                <span>{step}</span>
              </button>
            </li>
          ))}
        </ol>
      </section>

      {recipe.tips.length > 0 && (
        <section className="tips">
          <h4>💡 小撇步</h4>
          <ul>
            {recipe.tips.map((t, i) => (
              <li key={i}>{t}</li>
            ))}
          </ul>
        </section>
      )}

      <button type="button" className="btn outline full" onClick={() => setChatOpen((v) => !v)}>
        {chatOpen ? "收起對話" : "🧑‍🍳 邊煮邊問"}
      </button>
      {/* 收起時保留對話紀錄，用 hidden 而不是卸載元件 */}
      <div hidden={!chatOpen}>
        <CookingChat recipe={recipe} ingredients={ingredients} seasonings={seasonings} />
      </div>
    </article>
  );
}
