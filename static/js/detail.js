const root = document.getElementById("detail-root");
const assetType = root.dataset.assetType;
const identifier = root.dataset.identifier;

const headerEl = document.getElementById("detail-header");
const chartStatusEl = document.getElementById("chart-status");
const canvasEl = document.getElementById("detail-chart");
const rangeToggleEl = document.getElementById("range-toggle");

let chartInstance = null;
let currentRange = "1y";

async function loadHeader() {
  try {
    const resp = await fetch(`/api/assets/${assetType}/${identifier}`);
    if (!resp.ok) throw new Error(`Request failed: ${resp.status}`);
    const asset = await resp.json();
    headerEl.innerHTML = `
      <span class="name">${asset.name}</span>
      <span class="symbol">${asset.symbol}</span>
      <span class="price">${formatPrice(asset.price)}</span>
      <span class="${colorClass(asset.change_24h)}">${formatPercent(asset.change_24h)} (24h)</span>
    `;
  } catch (err) {
    headerEl.innerHTML = `<div class="empty-state">Failed to load asset. <button class="retry-btn" id="retry-header">Retry</button></div>`;
    const retryBtn = document.getElementById("retry-header");
    if (retryBtn) retryBtn.addEventListener("click", loadHeader);
  }
}

async function loadHistory(range) {
  currentRange = range;
  rangeToggleEl.querySelectorAll(".range-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.range === range);
  });

  chartStatusEl.textContent = "Loading…";
  canvasEl.style.display = "none";

  try {
    const resp = await fetch(`/api/assets/${assetType}/${identifier}/history?range=${range}`);
    if (!resp.ok) throw new Error(`Request failed: ${resp.status}`);
    const points = await resp.json();

    if (!points.length) {
      chartStatusEl.textContent = "No history data available.";
      return;
    }

    chartStatusEl.textContent = "";
    canvasEl.style.display = "block";

    const prices = points.map((p) => p.price);
    const labels = points.map((p) => new Date(p.t).toLocaleDateString());
    const trendUp = prices[prices.length - 1] >= prices[0];
    const color = trendUp ? "#22c55e" : "#ef4444";

    if (chartInstance) {
      chartInstance.destroy();
    }
    chartInstance = new Chart(canvasEl, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            data: prices,
            borderColor: color,
            backgroundColor: color + "22",
            fill: true,
            borderWidth: 1.5,
            pointRadius: 0,
            tension: 0.15,
          },
        ],
      },
      options: {
        responsive: true,
        animation: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { maxTicksLimit: 8 }, grid: { display: false } },
          y: { grid: { color: "#2a2f37" } },
        },
      },
    });
  } catch (err) {
    chartStatusEl.innerHTML = `Failed to load chart data. <button class="retry-btn" id="retry-chart">Retry</button>`;
    const retryBtn = document.getElementById("retry-chart");
    if (retryBtn) retryBtn.addEventListener("click", () => loadHistory(currentRange));
  }
}

rangeToggleEl.querySelectorAll(".range-btn").forEach((btn) => {
  btn.addEventListener("click", () => loadHistory(btn.dataset.range));
});

loadHeader();
loadHistory(currentRange);
