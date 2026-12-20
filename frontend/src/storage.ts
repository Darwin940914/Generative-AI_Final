// 食材和產出的食譜存在瀏覽器 localStorage，煮到一半重新整理也不會消失。
// （調味料是存在後端的 SQLite）

export function load<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export function save(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* 無痕模式或空間不夠就算了 */
  }
}
