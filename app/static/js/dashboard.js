// ─── State ────────────────────────────────────────────────────────────────────
let allHeadlines   = [];
let activeFilter   = "ALL";
let trendChart     = null;
let distChart      = null;

// ─── Init ─────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
    loadAll();

    // Auto-refresh every 30 minutes
    setInterval(loadAll, 30 * 60 * 1000);

    // Filter buttons
    document.querySelectorAll(".filter-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            document.querySelectorAll(".filter-btn").forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            activeFilter = btn.dataset.filter;
            renderTable();
        });
    });
});

async function loadAll() {
    await Promise.all([
        loadSummary(),
        loadAggregates(),
        loadHeadlines(),
    ]);
    document.getElementById("last-updated").textContent = new Date().toLocaleTimeString();
}

// ─── Summary Cards ────────────────────────────────────────────────────────────
async function loadSummary() {
    try {
        const res  = await fetch("/api/aggregates?days=1");
        const json = await res.json();
        const day  = json.data[0];

        if (!day) return;

        const label = day.sentiment_label;
        const card  = document.getElementById("today-card");

        document.getElementById("today-label").textContent    = label;
        document.getElementById("today-compound").textContent = `Compound: ${day.average_compound.toFixed(4)}`;
        document.getElementById("today-positive").textContent = day.positive_count;
        document.getElementById("today-negative").textContent = day.negative_count;
        document.getElementById("today-neutral").textContent  = day.neutral_count;
        document.getElementById("today-total").textContent    = day.total_headlines;

        card.style.borderColor = label === "POSITIVE" ? "var(--positive)"
                               : label === "NEGATIVE" ? "var(--negative)"
                               : "var(--border)";

        document.getElementById("today-label").style.color = label === "POSITIVE" ? "var(--positive)"
                                                           : label === "NEGATIVE" ? "var(--negative)"
                                                           : "var(--neutral)";
    } catch (e) {
        console.error("Failed to load summary:", e);
    }
}

// ─── Trend Chart ──────────────────────────────────────────────────────────────
async function loadAggregates() {
    try {
        const res  = await fetch("/api/aggregates?days=30");
        const json = await res.json();
        const data = json.data;

        const labels    = data.map(d => d.date);
        const compounds = data.map(d => d.average_compound);
        const colors    = compounds.map(c => c >= 0.05 ? "#4ade80" : c <= -0.05 ? "#f87171" : "#94a3b8");

        if (trendChart) trendChart.destroy();

        trendChart = new Chart(document.getElementById("trendChart"), {
            type: "line",
            data: {
                labels,
                datasets: [{
                    label:           "Compound Score",
                    data:            compounds,
                    borderColor:     "#6366f1",
                    backgroundColor: "rgba(99,102,241,0.1)",
                    pointBackgroundColor: colors,
                    pointRadius:     5,
                    tension:         0.3,
                    fill:            true,
                }]
            },
            options: {
                responsive:          true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    y: {
                        min:   -1,
                        max:    1,
                        grid:  { color: "rgba(255,255,255,0.05)" },
                        ticks: { color: "#8892a4" }
                    },
                    x: {
                        grid:  { display: false },
                        ticks: { color: "#8892a4", maxTicksLimit: 10 }
                    }
                }
            }
        });

        // Load distribution chart using summary stats
        loadDistribution();

    } catch (e) {
        console.error("Failed to load aggregates:", e);
    }
}

// ─── Distribution Chart ───────────────────────────────────────────────────────
async function loadDistribution() {
    try {
        const res  = await fetch("/api/summary");
        const json = await res.json();
        const s    = json.data;

        if (distChart) distChart.destroy();

        distChart = new Chart(document.getElementById("distributionChart"), {
            type: "doughnut",
            data: {
                labels:   ["Positive", "Negative", "Neutral"],
                datasets: [{
                    data:            [s.positive_count, s.negative_count, s.neutral_count],
                    backgroundColor: ["#4ade80", "#f87171", "#94a3b8"],
                    borderWidth:     0,
                }]
            },
            options: {
                responsive:          true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: "bottom",
                        labels:   { color: "#e2e8f0", padding: 20 }
                    }
                }
            }
        });

    } catch (e) {
        console.error("Failed to load distribution:", e);
    }
}

// ─── Headlines Table ──────────────────────────────────────────────────────────
async function loadHeadlines() {
    try {
        const res  = await fetch("/api/headlines?limit=50");
        const json = await res.json();
        allHeadlines = json.data;
        renderTable();
    } catch (e) {
        console.error("Failed to load headlines:", e);
    }
}

function renderTable() {
    const tbody = document.getElementById("headlines-body");
    const rows  = activeFilter === "ALL"
        ? allHeadlines
        : allHeadlines.filter(h => h.sentiment_label === activeFilter);

    if (rows.length === 0) {
        tbody.innerHTML = `<tr><td colspan="5" class="loading">No headlines found.</td></tr>`;
        return;
    }

    tbody.innerHTML = rows.map(h => {
        const title     = h.title.length > 80 ? h.title.slice(0, 80) + "…" : h.title;
        const published = new Date(h.published_at).toLocaleString("en-IN", {
            day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"
        });
        const score = h.compound_score >= 0
            ? `+${h.compound_score.toFixed(4)}`
            : h.compound_score.toFixed(4);

        return `
            <tr>
                <td>${h.source}</td>
                <td><a href="${h.url}" target="_blank" rel="noopener">${title}</a></td>
                <td><span class="badge badge-${h.sentiment_label}">${h.sentiment_label}</span></td>
                <td>${score}</td>
                <td>${published}</td>
            </tr>
        `;
    }).join("");
}