function colorClass(v) {
  if (v === null || v === undefined) return "flat";
  return v >= 0 ? "up" : "down";
}

function formatPercent(v) {
  if (v === null || v === undefined) return "—";
  const sign = v >= 0 ? "+" : "";
  return `${sign}${v.toFixed(2)}%`;
}

function formatPrice(v) {
  if (v === null || v === undefined) return "—";
  const digits = v < 1 ? 6 : 2;
  return v.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function debounce(fn, delayMs) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), delayMs);
  };
}
