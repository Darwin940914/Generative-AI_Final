import { useEffect, useState } from "react";
import { api } from "../api";
import type { Ingredient, RecognizedItem } from "../types";

interface Props {
  onConfirm: (items: Ingredient[]) => void;
}

interface Row extends RecognizedItem {
  keep: boolean;
}

// 第二階段：拍照辨識 → 跳出確認清單讓使用者修改 → 才加進食材清單
export default function PhotoUpload({ onConfirm }: Props) {
  const [preview, setPreview] = useState<string | null>(null);
  const [rows, setRows] = useState<Row[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview);
  }, [preview]);

  async function handleFile(file: File | undefined) {
    if (!file) return;
    setError(null);
    setRows(null);
    setPreview(URL.createObjectURL(file));
    setLoading(true);
    try {
      const res = await api.recognize(file);
      // 信心低的預設不勾，讓使用者自己確認
      setRows(res.items.map((it) => ({ ...it, keep: it.confidence !== "低" })));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  function update(idx: number, patch: Partial<Row>) {
    setRows((prev) => prev && prev.map((r, i) => (i === idx ? { ...r, ...patch } : r)));
  }

  function confirm() {
    if (!rows) return;
    onConfirm(
      rows.filter((r) => r.keep && r.name.trim()).map((r) => ({
        name: r.name.trim(),
        quantity: r.quantity === "不確定" ? "" : r.quantity.trim(),
      })),
    );
    setRows(null);
    setPreview(null);
  }

  return (
    <div className="photo-upload">
      <label className="btn outline file-btn">
        📷 拍照或選擇冰箱照片
        <input
          type="file"
          accept="image/*"
          capture="environment"
          hidden
          onChange={(e) => {
            handleFile(e.target.files?.[0]);
            e.target.value = ""; // 讓同一張照片可以再選一次
          }}
        />
      </label>

      {preview && <img className="photo-preview" src={preview} alt="上傳的冰箱照片" />}
      {loading && <p className="muted">AI 正在看你的冰箱…</p>}
      {error && <p className="error">{error}</p>}

      {rows && (
        <div className="confirm-box">
          <h3>確認辨識結果</h3>
          {rows.length === 0 ? (
            <p className="muted">沒有認出食材，換個角度或開燈再拍一次試試。</p>
          ) : (
            <>
              <p className="muted small">冰箱光線暗可能會認錯，名稱和數量都可以直接改；不要的取消勾選。</p>
              <ul className="confirm-list">
                {rows.map((r, idx) => (
                  <li key={idx} className={r.keep ? "" : "dim"}>
                    <input
                      type="checkbox"
                      checked={r.keep}
                      onChange={(e) => update(idx, { keep: e.target.checked })}
                      aria-label={`保留 ${r.name}`}
                    />
                    <input
                      className="grow"
                      value={r.name}
                      onChange={(e) => update(idx, { name: e.target.value })}
                      aria-label="食材名稱"
                    />
                    <input
                      className="qty"
                      value={r.quantity}
                      onChange={(e) => update(idx, { quantity: e.target.value })}
                      aria-label="數量"
                    />
                    <span className={`badge conf-${r.confidence}`}>{r.confidence}</span>
                  </li>
                ))}
              </ul>
              <div className="row end">
                <button className="btn ghost" onClick={() => setRows(null)}>
                  取消
                </button>
                <button className="btn primary" onClick={confirm}>
                  加入食材清單
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
