export const pkr = (n: number | null | undefined) =>
  n == null ? "-" : "Rs " + Math.round(Number(n)).toLocaleString("en-PK");
export const pct = (n: number | null | undefined, d = 1) => (n == null ? "-" : (Number(n) * 100).toFixed(d) + "%");
export const num = (n: number | null | undefined, d = 2) => (n == null ? "-" : Number(n).toFixed(d));
export const PALETTE = ["#0b6b5c", "#2f7fd1", "#d98a00", "#b4476b", "#6a5acd", "#2aa198", "#c9572b", "#7d8b99", "#4f9d2d", "#a35fd0"];
