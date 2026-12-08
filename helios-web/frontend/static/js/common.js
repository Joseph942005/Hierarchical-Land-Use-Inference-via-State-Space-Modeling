// Shared frontend API and telemetry helpers

const HeliosAPI = {
  async getLiveEnvironment(lat = 9.802, lon = 76.281, refresh = false) {
    const url = `/api/v1/marine/environment?lat=${lat}&lon=${lon}&refresh=${refresh}`;
    return (await fetch(url)).json();
  },
  async runDebrisAnalysis(payload) {
    const res = await fetch("/api/v1/marine/debris/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    return res.json();
  },
  async runHABAnalysis(payload) {
    const res = await fetch("/api/v1/marine/hab/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    return res.json();
  },
  async getHistory(limit = 25) {
    const url = `/api/v1/marine/history?limit=${limit}`;
    return (await fetch(url)).json();
  },
  async reviewAlert(analysisId, action, notes = "") {
    const res = await fetch("/api/v1/marine/review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ analysis_id: analysisId, action, notes }),
    });
    return res.json();
  },
};

function todayStr() {
  const d = new Date();
  return d.toISOString().slice(0, 10);
}

function fmtDelta(v) {
  const sign = v >= 0 ? "▲" : "▼";
  const cls = v >= 0 ? "up" : "down";
  return `<span class="delta ${cls}">${sign} ${Math.abs(v)}%</span>`;
}

function setLoading(btn, isLoading, labelIdle) {
  btn.disabled = isLoading;
  btn.textContent = isLoading ? "Running…" : labelIdle;
}
