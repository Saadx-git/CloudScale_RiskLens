export const pkr = (n: number | null | undefined) =>
  n == null ? "-" : "Rs " + Math.round(Number(n)).toLocaleString("en-PK");
export const pct = (n: number | null | undefined, d = 1) => (n == null ? "-" : (Number(n) * 100).toFixed(d) + "%");
export const num = (n: number | null | undefined, d = 2) => (n == null ? "-" : Number(n).toFixed(d));
export const PALETTE = ["#2fc0a6", "#38bdf8", "#fbbf24", "#f472b6", "#a78bfa", "#34d399", "#fb923c", "#94a3b8", "#a3e635", "#c084fc"];
