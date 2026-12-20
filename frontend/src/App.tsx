import { useEffect, useRef, useState } from "react";
import { api, getSavedPassword, setUnauthorizedHandler } from "./api";
import PasswordGate from "./components/PasswordGate";
import IngredientInput from "./components/IngredientInput";
import PhotoUpload from "./components/PhotoUpload";
import RecipeCard from "./components/RecipeCard";
import SeasoningPicker from "./components/SeasoningPicker";
import { load, save } from "./storage";
import type { Ingredient, Recipe, Seasoning } from "./types";

// 想先只做第一階段（手動輸入），把這個改成 false 就會隱藏拍照功能
const ENABLE_PHOTO = true;

interface SavedResult {
  recipes: Recipe[];
  warnings: string[];
  ingredients: Ingredient[]; // 產生食譜當下的庫存，邊煮邊問用
  seasonings: string[];
}

export default function App() {
  const [ingredients, setIngredients] = useState<Ingredient[]>(() => load("ingredients", []));
  const [requirements, setRequirements] = useState<string>(() => load("requirements", ""));
  const [seasonings, setSeasonings] = useState<Seasoning[]>([]);
  const [seasoningError, setSeasoningError] = useState<string | null>(null);

  const [result, setResult] = useState<SavedResult | null>(() => load("result", null));
  const [generation, setGeneration] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const resultRef = useRef<HTMLElement>(null);
  const requestId = useRef(0); // 重新開始後，忽略還沒回來的舊請求
  const [resetKey, setResetKey] = useState(0); // 換 key 讓拍照區、食材輸入框一起清空

  useEffect(() => save("ingredients", ingredients), [ingredients]);
  useEffect(() => save("requirements", requirements), [requirements]);
  useEffect(() => save("result", result), [result]);

  // 線上版需要密碼：先問後端要不要密碼，存過的密碼還有效就直接進入
  const [auth, setAuth] = useState<"checking" | "need" | "ok">("checking");
  useEffect(() => {
    setUnauthorizedHandler(() => setAuth("need"));
    api
      .health()
      .then(async (h) => {
        if (!h.password_required) return setAuth("ok");
        const saved = getSavedPassword();
        if (!saved) return setAuth("need");
        try {
          await api.checkPassword(saved);
          setAuth("ok");
        } catch {
          setAuth("need");
        }
      })
      .catch(() => setAuth("ok")); // 連不到就先顯示畫面，錯誤訊息會出現在各區塊
  }, []);

  useEffect(() => {
    if (auth !== "ok") return;
    api
      .listSeasonings()
      .then((list) => {
        setSeasonings(list);
        setSeasoningError(null);
      })
      .catch((e: Error) => setSeasoningError(e.message));
  }, [auth]);

  function mergeIngredients(items: Ingredient[]) {
    setIngredients((prev) => {
      const next = [...prev];
      for (const it of items) {
        const found = next.findIndex((x) => x.name === it.name);
        if (found >= 0) next[found] = { ...next[found], quantity: it.quantity || next[found].quantity };
        else next.push(it);
      }
      return next;
    });
  }

  const hasAnything = ingredients.length > 0 || requirements.trim() !== "" || result !== null;

  function resetAll() {
    if (!window.confirm("要清掉目前的食材、需求和產生的食譜（含對話紀錄）嗎？\n常備調味料會保留。")) return;
    requestId.current += 1;
    setIngredients([]);
    setRequirements("");
    setResult(null);
    setError(null);
    setLoading(false);
    setResetKey((k) => k + 1);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function generate() {
    const checked = seasonings.filter((s) => s.checked).map((s) => s.name);
    const myId = ++requestId.current;
    setLoading(true);
    setError(null);
    try {
      const res = await api.generateRecipes({ ingredients, seasonings: checked, requirements });
      if (myId !== requestId.current) return; // 已經按過重新開始
      setResult({ ...res, ingredients, seasonings: checked });
      setGeneration((g) => g + 1);
      setTimeout(() => resultRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
    } catch (e) {
      if (myId === requestId.current) setError((e as Error).message);
    } finally {
      if (myId === requestId.current) setLoading(false);
    }
  }

  if (auth === "checking") {
    return <div className="gate"><p className="muted">載入中…（網站剛啟動時可能要等 30 秒左右）</p></div>;
  }
  if (auth === "need") {
    return <PasswordGate onPass={() => setAuth("ok")} />;
  }

  return (
    <div className="app">
      <header className="app-header">
        <div className="title-row">
          <h1>🥬 冰箱剩食食譜小幫手</h1>
          <button type="button" className="btn reset" onClick={resetAll} disabled={!hasAnything}>
            ↺ 重新開始
          </button>
        </div>
        <p>把冰箱剩下的東西告訴我，幫你變出做得出來的菜。</p>
      </header>

      <main>
        <section className="card">
          <h2>
            <span className="step-badge">1</span> 冰箱裡有什麼？
          </h2>
          {ENABLE_PHOTO && <PhotoUpload key={`photo-${resetKey}`} onConfirm={mergeIngredients} />}
          <IngredientInput key={`ing-${resetKey}`} ingredients={ingredients} onChange={setIngredients} />
        </section>

        <section className="card">
          <h2>
            <span className="step-badge">2</span> 家裡有的調味料
          </h2>
          <SeasoningPicker seasonings={seasonings} onChange={setSeasonings} loadError={seasoningError} />
        </section>

        <section className="card">
          <h2>
            <span className="step-badge">3</span> 其他需求（選填）
          </h2>
          <input
            className="full"
            placeholder="例如：15 分鐘內煮完、不要辣、一人份"
            value={requirements}
            maxLength={200}
            onChange={(e) => setRequirements(e.target.value)}
          />
        </section>

        <div className="sticky-action">
          <button
            className="btn primary big full"
            disabled={loading || ingredients.length === 0}
            aria-busy={loading}
            onClick={generate}
          >
            {loading ? (
              <>
                <span className="spinner" aria-hidden="true" />
                食譜生成中，大約 10～20 秒…
              </>
            ) : result ? (
              "重新生成食譜"
            ) : (
              "幫我想食譜"
            )}
          </button>
          {error && <p className="error">{error}</p>}
        </div>

        {result && (
          <section ref={resultRef} className="results">
            <h2>可以做這些 👇</h2>
            {result.warnings.map((w) => (
              <p key={w} className="warning">
                {w}
              </p>
            ))}
            {result.recipes.map((r, i) => (
              <RecipeCard
                key={`${generation}-${i}-${r.name}`}
                recipe={r}
                ingredients={result.ingredients}
                seasonings={result.seasonings}
              />
            ))}
          </section>
        )}
      </main>

      <footer className="muted small">食譜由 AI 產生，肉類、海鮮、蛋請確認煮熟再吃。</footer>
    </div>
  );
}
