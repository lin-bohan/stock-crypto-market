const PAGE_SIZE = 20;

const state = {
  type: "all",
  search: "",
  page: 1,
};

const sparklineCharts = new Map();

const rowsEl = document.getElementById("asset-rows");
const paginationEl = document.getElementById("pagination");
const tabsEl = document.getElementById("filter-tabs");
const searchEl = document.getElementById("search-input");

function assetIdentifier(asset) {
  return asset.id.split(":").slice(1).join(":");
}

function buildQuery() {
  const params = new URLSearchParams({
    type: state.type,
    search: state.search,
    page: String(state.page),
    page_size: String(PAGE_SIZE),
    favorites: getFavorites().join(","),
  });
  return params.toString();
}

function destroySparklines() {
  for (const chart of sparklineCharts.values()) {
    chart.destroy();
  }
  sparklineCharts.clear();
}

function renderRows(items) {
  destroySparklines();

  if (items.length === 0) {
    rowsEl.innerHTML = `<tr><td colspan="7" class="empty-state">No assets found.</td></tr>`;
    return;
  }

  rowsEl.innerHTML = items
    .map((asset, idx) => {
      const favorited = isFavorite(asset.id);
      return `
        <tr class="asset-row" data-href="/asset/${asset.type}/${assetIdentifier(asset)}">
          <td class="col-star">
            <button class="star-btn ${favorited ? "favorited" : ""}" data-id="${asset.id}">★</button>
          </td>
          <td class="col-name">
            <div class="name-cell">
              <span class="name">${asset.name}</span>
              <span class="symbol">${asset.symbol}</span>
            </div>
          </td>
          <td class="col-num">${formatPrice(asset.price)}</td>
          <td class="col-num ${colorClass(asset.change_1h)}">${formatPercent(asset.change_1h)}</td>
          <td class="col-num ${colorClass(asset.change_24h)}">${formatPercent(asset.change_24h)}</td>
          <td class="col-num ${colorClass(asset.change_7d)}">${formatPercent(asset.change_7d)}</td>
          <td class="sparkline-cell"><canvas id="spark-${idx}"></canvas></td>
        </tr>
      `;
    })
    .join("");

  items.forEach((asset, idx) => {
    const canvas = document.getElementById(`spark-${idx}`);
    if (!canvas || !asset.sparkline_7d || asset.sparkline_7d.length < 2) return;
    const data = asset.sparkline_7d;
    const trendUp = data[data.length - 1] >= data[0];
    const chart = new Chart(canvas, {
      type: "line",
      data: {
        labels: data.map((_, i) => i),
        datasets: [
          {
            data,
            borderColor: trendUp ? "#22c55e" : "#ef4444",
            borderWidth: 1.5,
            pointRadius: 0,
            tension: 0.2,
          },
        ],
      },
      options: {
        responsive: false,
        animation: false,
        plugins: { legend: { display: false }, tooltip: { enabled: false } },
        scales: { x: { display: false }, y: { display: false } },
      },
    });
    sparklineCharts.set(idx, chart);
  });

  rowsEl.querySelectorAll(".asset-row").forEach((row) => {
    row.addEventListener("click", () => {
      window.location.href = row.dataset.href;
    });
  });

  rowsEl.querySelectorAll(".star-btn").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      toggleFavorite(btn.dataset.id);
      loadAssets();
    });
  });
}

function renderPagination(total, page, pageSize) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const buttons = [];

  buttons.push(
    `<button class="page-btn" data-page="${page - 1}" ${page <= 1 ? "disabled" : ""}>Prev</button>`
  );

  const windowStart = Math.max(1, page - 2);
  const windowEnd = Math.min(totalPages, page + 2);
  for (let p = windowStart; p <= windowEnd; p++) {
    buttons.push(
      `<button class="page-btn ${p === page ? "active" : ""}" data-page="${p}">${p}</button>`
    );
  }

  buttons.push(
    `<button class="page-btn" data-page="${page + 1}" ${page >= totalPages ? "disabled" : ""}>Next</button>`
  );

  paginationEl.innerHTML = buttons.join("");
  paginationEl.querySelectorAll(".page-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const p = Number(btn.dataset.page);
      if (p >= 1 && p <= totalPages) {
        state.page = p;
        loadAssets();
      }
    });
  });
}

async function loadAssets() {
  try {
    const resp = await fetch(`/api/assets?${buildQuery()}`);
    if (!resp.ok) throw new Error(`Request failed: ${resp.status}`);
    const data = await resp.json();
    renderRows(data.items);
    renderPagination(data.total, data.page, data.page_size);
  } catch (err) {
    rowsEl.innerHTML = `<tr><td colspan="7" class="empty-state">Failed to load assets. <button class="retry-btn" id="retry-btn">Retry</button></td></tr>`;
    const retryBtn = document.getElementById("retry-btn");
    if (retryBtn) retryBtn.addEventListener("click", loadAssets);
  }
}

tabsEl.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    tabsEl.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    state.type = tab.dataset.type;
    state.page = 1;
    loadAssets();
  });
});

const debouncedSearch = debounce(() => {
  state.search = searchEl.value;
  state.page = 1;
  loadAssets();
}, 300);

searchEl.addEventListener("input", debouncedSearch);

loadAssets();
setInterval(loadAssets, 60000);
