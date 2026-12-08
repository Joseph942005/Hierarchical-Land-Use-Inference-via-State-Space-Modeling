/**
 * HELIOS ARMOR — Marine UI Controller
 * Connected to FastAPI backend:
 * - GET  /api/v1/marine/environment?lat=&lon=
 * - POST /api/v1/marine/debris/analyze
 * - POST /api/v1/marine/hab/analyze
 * - GET  /api/v1/marine/history
 * - POST /api/v1/marine/review/{analysis_id}
 */

const $ = id => document.getElementById(id);
const state = {
  lat: 9.802,
  lon: 76.281,
  env: null,
  debris: null,
  hab: null,
  auto: true,
  timer: null,
  maps: {},
  layers: {
    sstCircle: null,
    currentVector: null,
    driftVector: null,
    debrisMarker: null,
  },
  layerVis: {
    older: true,
    newer: true,
    loss: true,
  },
  timelines: {},
  currentTimelineDistrict: null,
  activeTimelineData: null,
  currentComparison: null,
};

function fmt(v, d = 2) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  return Number(v).toFixed(d);
}

function setText(id, v) {
  const el = $(id);
  if (el) el.textContent = v;
}

function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  }[c]));
}

async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) {
    const txt = await r.text().catch(() => '');
    throw new Error(`${r.status} ${r.statusText}: ${txt.slice(0, 150)}`);
  }
  return r.json();
}

async function postJSON(url, body) {
  const r = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const txt = await r.text().catch(() => '');
    throw new Error(`${r.status}: ${txt.slice(0, 180)}`);
  }
  return r.json();
}

function coords() {
  const latVal = parseFloat($('lat').value);
  const lonVal = parseFloat($('lon').value);
  state.lat = Number.isNaN(latVal) ? 9.802 : latVal;
  state.lon = Number.isNaN(lonVal) ? 76.281 : lonVal;
  return {
    lat: state.lat,
    lon: state.lon,
    radius_km: 5.0,
    max_cloud_cover_pct: 40.0,
  };
}

function initMap(id) {
  const el = $(id);
  if (!el) return null;
  const m = L.map(id, {
    zoomControl: true,
    preferCanvas: true,
    fadeAnimation: false,
    markerZoomAnimation: false,
  }).setView([state.lat, state.lon], 12);

  L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}', {
    attribution: '&copy; Esri &copy; OpenStreetMap contributors',
    maxZoom: 18,
  }).addTo(m);

  const marker = L.marker([state.lat, state.lon]).addTo(m);
  const locTitle = state.currentSector?.sector_name || 'Chellanam Coastal Sector';
  marker.bindPopup(`<b>${esc(locTitle)}</b><br>${state.lat.toFixed(4)}°N, ${state.lon.toFixed(4)}°E`);

  state.maps[id] = { m, marker };

  setTimeout(() => m.invalidateSize(), 50);
  setTimeout(() => m.invalidateSize(), 200);
  return m;
}

function syncMaps() {
  ['sstMap', 'currentMap'].forEach(id => {
    const entry = state.maps[id];
    if (entry && entry.m && entry.marker) {
      entry.m.setView([state.lat, state.lon], 12, { animate: false });
      entry.marker.setLatLng([state.lat, state.lon]);
      const title = state.currentSector?.sector_name || 'Chellanam Coastal Sector';
      entry.marker.setPopupContent(`<b>${esc(title)}</b><br>${state.lat.toFixed(4)}°N, ${state.lon.toFixed(4)}°E`);
      entry.m.invalidateSize();
    }
  });
}

function updateMapOverlays() {
  if (!state.env) return;

  // 1. SST Overlay on sstMap
  if (state.maps.sstMap) {
    const sst = state.env.sea_surface_temperature_c;
    const color = sst > 30 ? '#ef6262' : (sst > 28 ? '#e9a62b' : '#1684ef');
    if (state.layers.sstCircle) {
      state.maps.sstMap.m.removeLayer(state.layers.sstCircle);
    }
    state.layers.sstCircle = L.circle([state.lat, state.lon], {
      color: color,
      fillColor: color,
      fillOpacity: 0.22,
      radius: 4000,
      weight: 2,
    }).addTo(state.maps.sstMap.m);
    state.layers.sstCircle.bindTooltip(`Thermal zone: ${fmt(sst, 1)}°C`, { permanent: false, direction: 'top' });
  }

  // 2. Ocean Current Vector on currentMap
  if (state.maps.currentMap) {
    const speed = state.env.ocean_current_velocity_ms || 0.2;
    const dir = state.env.ocean_current_direction_deg || 0;
    const rad = (90 - dir) * (Math.PI / 180);
    const arrowLen = Math.max(0.02, (speed * 0.04));
    const endLat = state.lat + arrowLen * Math.sin(rad);
    const endLon = state.lon + arrowLen * Math.cos(rad);

    if (state.layers.currentVector) {
      state.maps.currentMap.m.removeLayer(state.layers.currentVector);
    }
    state.layers.currentVector = L.polyline([[state.lat, state.lon], [endLat, endLon]], {
      color: '#16b979',
      weight: 4,
      dashArray: '4, 4',
    }).addTo(state.maps.currentMap.m);
    state.layers.currentVector.bindTooltip(`Flow: ${fmt(speed, 2)} m/s @ ${fmt(dir, 0)}°`, { permanent: true });
  }
}

async function loadEnvironment() {
  try {
    const d = await getJSON(`/api/v1/marine/environment?lat=${state.lat}&lon=${state.lon}`);
    state.env = d;

    setText('sst', fmt(d.sea_surface_temperature_c, 1) + ' °C');
    setText('sstDelta', d.sea_surface_temperature_c > 29.5 ? 'High thermal stress' : 'Nominal temperature');
    setText('wave', fmt(d.wave_height_m, 2) + ' m');
    setText('current', fmt(d.ocean_current_velocity_ms, 2) + ' m/s');
    setText('currentDir', `Direction ${fmt(d.ocean_current_direction_deg, 0)}°`);
    setText('wind', fmt(d.wind_speed_10m_kmh, 1) + ' km/h');
    setText('windDir', `Direction ${fmt(d.wind_direction_10m_deg, 0)}°`);

    const seaLevel = d.sea_level_height_msl_m ?? d.sea_level_height_msl;
    setText('seaLevel', fmt(seaLevel, 2) + ' m');

    const tideStr = String(d.tidal_phase ?? '—').replaceAll('_', ' ').toUpperCase();
    setText('tide', tideStr);
    setText('tideDetail', `Live phase • ${d.source || 'Open-Meteo'}`);

    setText('forecastCurrent', fmt(d.ocean_current_velocity_ms, 2) + ' m/s');
    setText('forecastWave', fmt(d.wave_height_m, 2) + ' m');
    setText('forecastWind', fmt(d.wind_speed_10m_kmh, 1) + ' km/h');
    setText('forecastTide', tideStr);

    setText('lastUpdate', `Updated ${new Date().toLocaleTimeString()} (UTC ${d.timestamp ? d.timestamp.slice(11, 19) : ''})`);
    $('apiState').textContent = 'API online • Operational';
    $('apiState').style.color = '#16b979';

    updateMapOverlays();
  } catch (e) {
    $('apiState').textContent = 'API unavailable';
    $('apiState').style.color = '#ef6262';
    console.error('Environment load failed:', e);
  }
}

function alertClass(level) {
  const l = String(level || '').toUpperCase();
  if (l === 'CRITICAL' || l === 'CRITICAL_HAB') return 'critical';
  if (l === 'WARNING' || l === 'ADVISORY' || l === 'MODERATE_BLOOM') return 'warning';
  if (l === 'APPROVED') return 'approved';
  if (l === 'DISMISSED') return 'dismissed';
  return 'pending';
}

function renderDebris(d) {
  state.debris = d;
  const level = d.alert_level || 'CLEAR';
  const dsiVal = d.dsi ?? 0;

  setText('debrisRisk', level);
  setText('dsi', `DSI ${fmt(dsiVal, 2)} / 10`);
  setText('debrisStatus', level);
  setText('debrisRing', fmt(dsiVal, 1));
  setText('factorDsi', `${fmt(dsiVal, 2)} / 10`);

  const areaSqm = d.estimated_area_sqm ?? d.flagged_area_m2;
  setText('factorArea', areaSqm ? `${fmt(areaSqm / 10000, 2)} ha` : (d.flagged_debris_pixels ? `${d.flagged_debris_pixels} pixels` : '0 ha'));

  const drift = d.drift || {};
  setText('factorDrift', drift.speed_ms !== undefined ? `${fmt(drift.speed_ms, 2)} m/s @ ${fmt(drift.direction_deg, 0)}°` : '—');

  const eta = drift.eta_hours ?? drift.landfall_eta_hours;
  setText('factorEta', eta !== undefined && eta !== null ? `${fmt(eta, 1)} h (${drift.moving_away_from_shore ? 'Offshore' : 'Coastward'})` : (drift.moving_away_from_shore ? 'Moving offshore' : 'No immediate landfall'));

  const narrative = d.dispatch_instructions || d.recommended_mitigation || (d.status === 'insufficient_data' ? `Sentinel-2: ${d.reason || 'Cloud cover exceeds threshold'}` : `Sentinel-2 scene ${d.scene_datetime || ''} analyzed.`);
  setText('debrisNarrative', narrative);

  const card = $('debrisCard');
  if (card) {
    card.style.background = (level === 'CRITICAL' || level === 'WARNING') ? '#fff7eb' : '#effaf5';
  }

  // Draw drift line on currentMap if drift vector exists
  if (drift.speed_ms && state.maps.currentMap) {
    const rad = (90 - drift.direction_deg) * (Math.PI / 180);
    const arrowLen = Math.max(0.025, drift.speed_ms * 0.05);
    const driftLat = state.lat + arrowLen * Math.sin(rad);
    const driftLon = state.lon + arrowLen * Math.cos(rad);

    if (state.layers.driftVector) {
      state.maps.currentMap.m.removeLayer(state.layers.driftVector);
    }
    state.layers.driftVector = L.polyline([[state.lat, state.lon], [driftLat, driftLon]], {
      color: '#ef6262',
      weight: 5,
    }).addTo(state.maps.currentMap.m);
    state.layers.driftVector.bindTooltip(`Drift Trajectory: ${fmt(drift.speed_ms, 2)} m/s`, { permanent: true });
  }
}

function renderHab(d) {
  state.hab = d;
  const level = d.alert_level || 'CLEAR';
  const tier = d.final_tier || level;
  const chl = d.chlorophyll_a_mg_m3;
  const ndci = d.ndci_mean ?? d.ndci;

  setText('waterQuality', tier);
  setText('chl', chl !== null && chl !== undefined ? `Chlorophyll-a ${fmt(chl, 2)} mg/m³` : 'Chlorophyll-a —');
  setText('habStatus', tier);
  setText('habRing', chl !== null && chl !== undefined ? fmt(chl, 1) : '—');
  setText('habNdci', fmt(ndci, 4));
  setText('habChl', chl !== null && chl !== undefined ? `${fmt(chl, 2)} mg/m³` : '—');

  const aqua = d.aquaculture_impact_rating ?? d.aquaculture_impact ?? 'Nominal';
  const health = d.public_health_risk ?? 'Nominal';
  setText('aquaculture', aqua);
  setText('health', health);

  const narrative = d.tidal_transport_note || d.dispatch_instructions || d.recommended_mitigation || `Alert level: ${level}`;
  setText('habNarrative', narrative);

  const card = $('habCard');
  if (card) {
    card.style.background = (level === 'CRITICAL' || level === 'WARNING' || tier === 'CRITICAL_HAB') ? '#fff7eb' : '#effaf5';
  }
}

async function runDebris() {
  const b = coords();
  const btn = $('debrisBtn');
  btn.disabled = true;
  btn.textContent = 'Analysing Sentinel-2…';
  try {
    const res = await postJSON('/api/v1/marine/debris/analyze', b);
    renderDebris(res);
    await loadHistory();
  } catch (e) {
    alert('Debris analysis request error:\n' + e.message);
    console.error('Debris error:', e);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Run debris analysis';
  }
}

async function runHab() {
  const b = coords();
  const btn = $('habBtn');
  btn.disabled = true;
  btn.textContent = 'Analysing Sentinel-2…';
  try {
    const res = await postJSON('/api/v1/marine/hab/analyze', b);
    renderHab(res);
    await loadHistory();
  } catch (e) {
    alert('HAB analysis request error:\n' + e.message);
    console.error('HAB error:', e);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Run HAB analysis';
  }
}

async function reviewAlert(analysisId, action) {
  try {
    await postJSON(`/api/v1/marine/review/${analysisId}`, { action, reviewer: 'Watch Officer' });
    await loadHistory();
  } catch (e) {
    alert('Review submission failed: ' + e.message);
  }
}

async function loadHistory() {
  try {
    const d = await getJSON('/api/v1/marine/history?limit=25');
    const list = d.analyses || [];
    const container = $('auditList');
    if (!container) return;

    if (!list.length) {
      container.innerHTML = '<div class="empty">No audit records loaded.</div>';
      return;
    }

    container.innerHTML = list.slice(0, 15).map(x => {
      const feat = x.feature_type === 'debris' ? '🚯 Floating Debris' : (x.feature_type === 'hab' ? '🦠 Harmful Algae (HAB)' : (x.feature_type || 'Marine Analysis'));
      const idStr = x.analysis_id || x.id || '';
      const dObj = x.created_at ? new Date(x.created_at) : null;
      const dt = dObj ? `${dObj.toLocaleDateString([], { month: 'short', day: 'numeric' })} ${dObj.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}` : '';
      const statusStr = x.review_status ? x.review_status.toUpperCase() : (x.alert_level || 'RECORDED');
      const badgeCls = alertClass(x.review_status || x.alert_level);
      const needsReview = (!x.review_status || x.review_status === 'pending_review') && (x.alert_level === 'CRITICAL' || x.alert_level === 'WARNING');
      const metricInfo = x.summary?.dsi !== null && x.summary?.dsi !== undefined
        ? `DSI ${fmt(x.summary.dsi, 2)}`
        : (x.summary?.final_tier ? x.summary.final_tier.replace('_', ' ') : '');

      return `
        <div class="audit-row">
          <div>
            <strong>${esc(feat)}</strong>
            <small>${esc(idStr)} • ${esc(dt)}${metricInfo ? ` • <b>${esc(metricInfo)}</b>` : ''}</small>
            ${x.reviewer ? `<small style="color: #10b981;">✓ Verified by ${esc(x.reviewer)}</small>` : ''}
          </div>
          <div style="display: flex; align-items: center; gap: 6px;">
            <span class="badge ${badgeCls}">${esc(statusStr)}</span>
            ${needsReview ? `
              <button onclick="reviewAlert('${esc(idStr)}', 'approve')" title="Approve operational alert" style="font-size: 10px; padding: 3px 8px; background: #16b979; color: #fff; border: 0; border-radius: 5px; cursor: pointer; font-weight: 600;">Approve</button>
              <button onclick="reviewAlert('${esc(idStr)}', 'dismiss')" title="Dismiss alert" style="font-size: 10px; padding: 3px 8px; background: #ef6262; color: #fff; border: 0; border-radius: 5px; cursor: pointer; font-weight: 600;">Dismiss</button>
            ` : ''}
          </div>
        </div>
      `;
    }).join('');
  } catch (e) {
    console.error('History load error:', e);
  }
}

// KERALA COASTAL SECTORS FOR ZERO-LATENCY SYNCHRONOUS RESOLUTION
const KERALA_COASTAL_SECTORS = [
  { district: 'Kasaragod', name: 'Bekal / Pallikkara Stretch', lat: 12.40, lon: 75.00, bbox: [74.96, 12.36, 75.04, 12.44], presetValue: '12.4000,75.0000' },
  { district: 'Kannur', name: 'Muzhappilangad / Edakkad Coast', lat: 11.81, lon: 75.44, bbox: [75.40, 11.77, 75.48, 11.85], presetValue: '11.8100,75.4400' },
  { district: 'Kozhikode', name: 'Beypore Estuary & South Beach', lat: 11.17, lon: 75.80, bbox: [75.76, 11.13, 75.84, 11.21], presetValue: '11.1700,75.8000' },
  { district: 'Malappuram', name: 'Ponnani Harbor & Spit', lat: 10.78, lon: 75.92, bbox: [75.88, 10.74, 75.96, 10.82], presetValue: '10.7800,75.9200' },
  { district: 'Thrissur', name: 'Chavakkad / Chetwai Sector', lat: 10.53, lon: 76.04, bbox: [76.00, 10.49, 76.08, 10.57], presetValue: '10.5300,76.0400' },
  { district: 'Ernakulam', name: 'Chellanam Coastal Sector', lat: 9.802, lon: 76.281, bbox: [76.24, 9.77, 76.32, 9.85], presetValue: '9.8020,76.2810' },
  { district: 'Alappuzha', name: 'Purakkad / Thottappally Spillway Coast', lat: 9.32, lon: 76.38, bbox: [76.34, 9.28, 76.42, 9.36], presetValue: '9.3200,76.3800' },
  { district: 'Kollam', name: 'Tangasseri / Eravipuram Belt', lat: 8.88, lon: 76.60, bbox: [76.56, 8.84, 76.64, 8.92], presetValue: '8.8800,76.6000' },
  { district: 'Thiruvananthapuram', name: 'Valiyathura / Shanghumugham', lat: 8.49, lon: 76.94, bbox: [76.90, 8.45, 76.98, 8.53], presetValue: '8.4900,76.9400' },
];

function findSectorForCoords(lat, lon) {
  for (const s of KERALA_COASTAL_SECTORS) {
    if (lon >= s.bbox[0] && lat >= s.bbox[1] && lon <= s.bbox[2] && lat <= s.bbox[3]) {
      return s;
    }
  }
  let closest = KERALA_COASTAL_SECTORS[0];
  let minD = Infinity;
  for (const s of KERALA_COASTAL_SECTORS) {
    const d = Math.hypot(lat - s.lat, lon - s.lon);
    if (d < minD) {
      minD = d;
      closest = s;
    }
  }
  return closest;
}

function handleLocationChange(lat, lon, isPreset = false) {
  state.lat = lat;
  state.lon = lon;
  const sector = findSectorForCoords(lat, lon);

  // Synchronous, instant updates (0 ms!)
  if (sector) {
    setText('locationName', `${sector.name} • ${sector.district}`);
    const distSelect = $('retreatDistrictSelect');
    if (distSelect) distSelect.value = sector.district;

    // Immediately update retreat map and table if summary is available
    if (state.retreatSummary) {
      const allDistricts = [...(state.retreatSummary.ranked_districts || []), ...(state.retreatSummary.unranked_districts || [])];
      const match = allDistricts.find(d => d.district_name.toLowerCase() === sector.district.toLowerCase());
      if (match) {
        selectRetreatDistrict(match, null, { syncTopLocation: false });
      }
    }
  }

  // Update surveillance maps instantly
  syncMaps();

  // Non-blocking background telemetry fetch
  loadEnvironment();
  resolveLocationSector(lat, lon);
}

function selectRetreatDistrictByName(districtName, syncTopLocation = false) {
  if (!state.retreatSummary) return;
  _locSectorReqId++;
  const allDistricts = [...(state.retreatSummary.ranked_districts || []), ...(state.retreatSummary.unranked_districts || [])];
  const target = allDistricts.find(d => d.district_name.toLowerCase() === districtName.toLowerCase());
  if (target) {
    const row = $(`row-${districtName.toLowerCase()}`);
    selectRetreatDistrict(target, row, { syncTopLocation });
  }
}

let _locSectorReqId = 0;

async function resolveLocationSector(lat, lon) {
  const reqId = ++_locSectorReqId;
  try {
    const res = await getJSON(`/api/v1/marine/location-lookup?lat=${lat}&lon=${lon}`);
    if (reqId !== _locSectorReqId) return; // Stale request, ignore
    if (res && res.display_name) {
      state.currentSector = res;
      setText('locationName', res.display_name);

      // Match preset dropdown if close
      const preset = $('locationPreset');
      if (preset) {
        let matched = false;
        for (let i = 0; i < preset.options.length; i++) {
          const opt = preset.options[i];
          if (opt.value !== 'custom') {
            const [oLat, oLon] = opt.value.split(',').map(parseFloat);
            if (Math.hypot(lat - oLat, lon - oLon) < 0.05) {
              preset.selectedIndex = i;
              matched = true;
              break;
            }
          }
        }
        if (!matched) {
          preset.value = 'custom';
        }
      }

      // Sync with Coastal Retreat if summary is already loaded
      if (res.district_name && state.retreatSummary) {
        if (!state.currentComparison || state.currentComparison.district_name.toLowerCase() !== res.district_name.toLowerCase()) {
          syncRetreatWithDistrict(res.district_name);
        }
      }
      return res;
    }
  } catch (e) {
    console.warn('Location lookup fallback:', e);
    setText('locationName', `Selected Sector • ${lat.toFixed(4)}°N, ${lon.toFixed(4)}°E`);
  }
}

function syncRetreatWithDistrict(districtName) {
  if (!state.retreatSummary) return;
  const allDistricts = [...(state.retreatSummary.ranked_districts || []), ...(state.retreatSummary.unranked_districts || [])];
  const target = allDistricts.find(d => d.district_name.toLowerCase() === districtName.toLowerCase());
  if (target) {
    const row = $(`row-${districtName.toLowerCase()}`);
    selectRetreatDistrict(target, row, { syncTopLocation: false });
  }
}

async function refresh() {
  coords();
  handleLocationChange(state.lat, state.lon, false);
}

window.reviewAlert = reviewAlert;

window.addEventListener('load', async () => {
  initMap('sstMap');
  initMap('currentMap');
  initRetreatControls();

  const locPreset = $('locationPreset');
  if (locPreset) {
    locPreset.onchange = () => {
      const val = locPreset.value;
      if (val && val !== 'custom') {
        const [pLat, pLon] = val.split(',').map(parseFloat);
        $('lat').value = pLat.toFixed(4);
        $('lon').value = pLon.toFixed(4);
        handleLocationChange(pLat, pLon, true);
      }
    };
  }

  $('refreshBtn').onclick = () => {
    coords();
    handleLocationChange(state.lat, state.lon, false);
  };

  const latInput = $('lat');
  const lonInput = $('lon');
  if (latInput) latInput.onkeydown = e => { if (e.key === 'Enter') { coords(); handleLocationChange(state.lat, state.lon, false); } };
  if (lonInput) lonInput.onkeydown = e => { if (e.key === 'Enter') { coords(); handleLocationChange(state.lat, state.lon, false); } };

  $('debrisBtn').onclick = runDebris;
  $('habBtn').onclick = runHab;
  $('historyBtn').onclick = loadHistory;

  $('autoRefreshBtn').onclick = () => {
    state.auto = !state.auto;
    $('autoRefreshBtn').textContent = `Auto refresh: ${state.auto ? 'ON' : 'OFF'}`;
    if (state.timer) clearInterval(state.timer);
    if (state.auto) state.timer = setInterval(loadEnvironment, 300000);
  };

  const leftSelect = $('leftLayer');
  if (leftSelect) {
    leftSelect.onchange = () => {
      $('sstBadge').textContent = leftSelect.value === 'area' ? 'SECTOR • BOUNDS' : 'LIVE • SST';
    };
  }

  const rightSelect = $('rightLayer');
  if (rightSelect) {
    rightSelect.onchange = () => {
      $('currentBadge').textContent = rightSelect.value === 'drift' ? 'DRIFT • PROJECTION' : 'LIVE • CURRENT';
    };
  }

  // Preload Coastal Retreat summary data in background
  loadCoastalRetreatSummary();

  await refresh();
  await loadHistory();

  // Set 5-min auto refresh
  state.timer = setInterval(loadEnvironment, 300000);
});

// ---------------------------------------------------------------------------
// COASTAL RETREAT UI CONTROLLER
// ---------------------------------------------------------------------------

function initRetreatControls() {
  const tabSurv = $('tabSurveillance');
  const tabRet = $('tabRetreat');
  const survView = $('surveillanceView');
  const retView = $('retreatView');
  const refRetBtn = $('refreshRetreatBtn');
  const distSelect = $('retreatDistrictSelect');

  if (distSelect) {
    distSelect.onchange = () => {
      _locSectorReqId++;
      selectRetreatDistrictByName(distSelect.value, true);
    };
  }

  if (tabSurv && tabRet) {
    tabSurv.onclick = () => {
      tabSurv.classList.add('active');
      tabRet.classList.remove('active');
      if (survView) survView.style.display = 'block';
      if (retView) retView.style.display = 'none';

      setTimeout(() => {
        if (state.maps.sstMap) state.maps.sstMap.m.invalidateSize();
        if (state.maps.currentMap) state.maps.currentMap.m.invalidateSize();
      }, 50);
    };

    tabRet.onclick = () => {
      tabRet.classList.add('active');
      tabSurv.classList.remove('active');
      if (survView) survView.style.display = 'none';
      if (retView) retView.style.display = 'block';

      // Ensure browser reflows visible layout before initializing Leaflet
      setTimeout(() => {
        if (!state.maps.retreatMap) {
          initRetreatMap();
        } else {
          state.maps.retreatMap.m.invalidateSize();
        }

        if (state.currentComparison) {
          renderComparisonOnMap(state.currentComparison);
        } else if (!state.retreatSummary) {
          loadCoastalRetreatSummary();
        }
      }, 50);
    };
  }

  if (refRetBtn) {
    refRetBtn.onclick = async () => {
      await loadCoastalRetreatSummary(true);
    };
  }

  // Layer Toggles
  const btnOlder = $('toggleOlder');
  const btnNewer = $('toggleNewer');
  const btnLoss = $('toggleLoss');
  if (btnOlder) {
    btnOlder.onclick = () => {
      state.layerVis.older = !state.layerVis.older;
      applyLayerVisibilities();
    };
  }
  if (btnNewer) {
    btnNewer.onclick = () => {
      state.layerVis.newer = !state.layerVis.newer;
      applyLayerVisibilities();
    };
  }
  if (btnLoss) {
    btnLoss.onclick = () => {
      state.layerVis.loss = !state.layerVis.loss;
      applyLayerVisibilities();
    };
  }

  // Blink / Compare Mode Button
  const blinkBtn = $('blinkCompareBtn');
  if (blinkBtn) {
    blinkBtn.onclick = toggleBlinkCompare;
  }

  // Auto-activate Coastal Retreat tab if specified in URL
  if (window.location.hash === '#retreat' || window.location.search.includes('tab=retreat')) {
    if (tabRet) tabRet.click();
  }
}

function initRetreatMap() {
  const el = $('retreatMap');
  if (!el) return null;

  // If container is hidden (display: none), defer Leaflet initialization
  if (el.offsetWidth === 0 || el.offsetHeight === 0) {
    return null;
  }

  if (state.maps.retreatMap) {
    state.maps.retreatMap.m.invalidateSize();
    return state.maps.retreatMap.m;
  }

  const m = L.map('retreatMap', {
    zoomControl: true,
    preferCanvas: true,
    fadeAnimation: false,
    markerZoomAnimation: false,
  }).setView([9.8, 76.28], 11);

  L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}', {
    attribution: '&copy; Esri &copy; OpenStreetMap contributors | Sentinel-2 L2A',
    maxZoom: 18,
  }).addTo(m);

  // Explicit Leaflet Layer Groups for strict layer isolation (Section 9)
  const windowLayerGroup = L.layerGroup().addTo(m);
  const landLossLayerGroup = L.layerGroup().addTo(m);
  const shorelineLayerGroup = L.layerGroup().addTo(m);

  state.maps.retreatMap = {
    m,
    windowLayerGroup,
    landLossLayerGroup,
    shorelineLayerGroup,
    olderLayer: null,
    newerLayer: null,
    lossLayer: null,
    bboxLayer: null,
  };

  setTimeout(() => m.invalidateSize(), 50);
  setTimeout(() => m.invalidateSize(), 200);
  return m;
}

async function preloadDistrictTimelines() {
  if (!state.retreatSummary) return;
  const all = [...(state.retreatSummary.ranked_districts || []), ...(state.retreatSummary.unranked_districts || [])];
  for (const d of all) {
    const name = d.district_name;
    if (!state.timelines[name]) {
      try {
        const res = await getJSON(`/api/v1/marine/shoreline/timeline?district=${encodeURIComponent(name)}`);
        state.timelines[name] = res;
      } catch (err) {
        // silent prefetch catch
      }
    }
  }
}

async function loadCoastalRetreatSummary(forceRefresh = false) {
  if (!forceRefresh && state.retreatSummary) {
    return;
  }
  const tbody = $('retreatTableBody');
  if (tbody && !state.retreatSummary) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-row" style="text-align: center; padding: 25px; color: #64748b;">Processing Sentinel-2 coastal observations across all 9 districts…</td></tr>`;
  }

  try {
    const url = `/api/v1/marine/shoreline/kerala-summary${forceRefresh ? '?refresh=true' : ''}`;
    const data = await getJSON(url);
    state.retreatSummary = data;

    // 1. Statewide Headline
    setText('statewideAreaLost', `${fmt(data.statewide_total_area_lost_km2, 2)} km²`);
    setText('statewideRetreatRate', `${fmt(data.average_retreat_rate_m_per_km, 1)} m/km`);
    setText('statewideCoverage', data.coverage_ratio);
    setText('statewideExclusionNotes', data.exclusion_statement || 'Valid Sentinel-2 observations');
    setText('statewideTideFlags', `${data.districts_with_tide_warnings} Flagged`);
    setText('retreatComparisonYears', data.years_compared);
    setText('districtCountBadge', `${data.districts_requested} Districts`);

    // 2. Table Render
    if (!tbody) return;
    tbody.innerHTML = '';

    const allDistricts = [...(data.ranked_districts || []), ...(data.unranked_districts || [])];

    if (allDistricts.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; padding: 20px; color: #94a3b8;">No coastal retreat observations available.</td></tr>`;
      return;
    }

    allDistricts.forEach((d, idx) => {
      const tr = document.createElement('tr');
      tr.id = `row-${d.district_name.toLowerCase()}`;
      const isValid = d.status === 'VALID_COMPARISON';
      const rankHtml = d.rank ? `<span class="rank-cell">#${d.rank}</span>` : `<span style="color:#94a3b8">—</span>`;
      const yearsHtml = (d.newer_year && d.older_year) ? `${d.newer_year}–${d.older_year}` : `—`;
      const retreatHtml = d.retreat_m !== null ? `<b>${fmt(d.retreat_m, 1)} m</b>` : `<span style="color:#94a3b8">—</span>`;
      const areaHtml = d.area_lost_km2 !== null ? `${fmt(d.area_lost_km2, 3)} km²` : `<span style="color:#94a3b8">—</span>`;

      let tideHtml = `<span style="color:#16a34a">✓ Valid</span>`;
      if (d.tide_flag) {
        tideHtml = `<span class="badge-tide">⚠ Flag</span>`;
      } else if (!isValid) {
        tideHtml = `<span style="color:#94a3b8">—</span>`;
      }

      let statusHtml = `<span class="badge-valid">VALID</span>`;
      if (d.status === 'NO_USABLE_SCENE') {
        statusHtml = `<span class="badge-no-scene">NO SCENE</span>`;
      } else if (d.status === 'NO_VALID_COMPARISON') {
        statusHtml = `<span class="badge-no-scene">NO COMPARISON</span>`;
      } else if (!isValid) {
        statusHtml = `<span class="badge-no-scene">${esc(d.status)}</span>`;
      }

      tr.innerHTML = `
        <td>${rankHtml}</td>
        <td><strong>${esc(d.district_name)}</strong><br><small style="color:#64748b">${esc(d.reference_area)}</small></td>
        <td>${yearsHtml}</td>
        <td>${retreatHtml}</td>
        <td>${areaHtml}</td>
        <td>${tideHtml}</td>
        <td>${statusHtml}</td>
      `;

      tr.onclick = () => {
        selectRetreatDistrict(d, tr, { syncTopLocation: true });
      };
      tbody.appendChild(tr);
    });

    // Auto-select district matching current sector, query param, or default
    if (allDistricts.length > 0) {
      let targetDistrict = allDistricts[0];
      const urlParams = new URLSearchParams(window.location.search);
      const districtParam = urlParams.get('district') || (window.location.hash ? window.location.hash.replace('#', '') : null);
      if (districtParam && districtParam !== 'retreat') {
        const paramMatch = allDistricts.find(d => d.district_name.toLowerCase() === districtParam.toLowerCase());
        if (paramMatch) targetDistrict = paramMatch;
      } else {
        const sector = findSectorForCoords(state.lat, state.lon);
        const match = allDistricts.find(d => d.district_name.toLowerCase() === sector.district.toLowerCase());
        if (match) targetDistrict = match;
      }
      const targetRow = $(`row-${targetDistrict.district_name.toLowerCase()}`) || tbody.querySelector('tr');
      selectRetreatDistrict(targetDistrict, targetRow, { syncTopLocation: false });
    }

    // Pre-cache district timelines in background
    setTimeout(preloadDistrictTimelines, 300);
  } catch (err) {
    console.error('Coastal Retreat summary error:', err);
    if (tbody) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; padding: 25px; color: #ef4444;">Failed to fetch coastal retreat summary: ${esc(err.message)}</td></tr>`;
    }
  }
}

function validateShorelineCoords(geo, bbox, districtName) {
  if (!geo || !geo.coordinates) {
    return { valid: false, lines: [], reason: 'Missing geometry or coordinates' };
  }
  const rawLines = geo.type === 'LineString' ? [geo.coordinates] : (geo.type === 'MultiLineString' ? geo.coordinates : []);
  if (!rawLines || rawLines.length === 0) {
    return { valid: false, lines: [], reason: 'Empty line geometry' };
  }

  const validLines = [];
  const minLon = bbox ? bbox[0] - 0.015 : 74.0;
  const minLat = bbox ? bbox[1] - 0.015 : 8.0;
  const maxLon = bbox ? bbox[2] + 0.015 : 78.0;
  const maxLat = bbox ? bbox[3] + 0.015 : 13.5;

  // District-specific inland longitude boundaries facing Arabian Sea
  let inlandLonLimit = maxLon;
  if (districtName === 'Malappuram') inlandLonLimit = 75.928;
  if (districtName === 'Thrissur') inlandLonLimit = 76.052;

  for (const line of rawLines) {
    if (!Array.isArray(line) || line.length < 2) continue;
    const cleanPts = [];
    for (const pt of line) {
      if (!Array.isArray(pt) || pt.length < 2) continue;
      const [lon, lat] = pt;
      if (typeof lon !== 'number' || typeof lat !== 'number' || isNaN(lon) || isNaN(lat)) {
        continue;
      }
      // Spatial corridor bounding checks
      if (lon < minLon || lon > maxLon || lat < minLat || lat > maxLat) {
        continue;
      }
      // Strict filter against inland river/estuary incursions
      if (lon > inlandLonLimit) {
        continue;
      }
      cleanPts.push([lon, lat]);
    }
    if (cleanPts.length >= 3) {
      validLines.push(cleanPts);
    }
  }

  if (validLines.length === 0) {
    return { valid: false, lines: [], reason: 'Insufficient valid coastal shoreline observation for this period' };
  }

  return { valid: true, lines: validLines };
}

function cleanShorelineCoords(geo, bbox, districtName) {
  const res = validateShorelineCoords(geo, bbox, districtName);
  return res.valid ? res.lines : [];
}

function selectRetreatDistrict(d, rowEl, options = {}) {
  state.currentComparison = d;

  // Highlight table row
  document.querySelectorAll('.retreat-table tbody tr').forEach(r => r.classList.remove('selected'));
  const targetRow = rowEl || $(`row-${d.district_name.toLowerCase()}`);
  if (targetRow) {
    targetRow.classList.add('selected');
    targetRow.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  // Sync quick district selector dropdown reliably (both value and selectedIndex)
  const distSelect = $('retreatDistrictSelect');
  if (distSelect) {
    distSelect.value = d.district_name;
    for (let i = 0; i < distSelect.options.length; i++) {
      if (distSelect.options[i].value.toLowerCase() === d.district_name.toLowerCase()) {
        distSelect.selectedIndex = i;
        break;
      }
    }
  }

  // Sync top location inputs and preset if requested
  if (options.syncTopLocation) {
    const sec = KERALA_COASTAL_SECTORS.find(s => s.district.toLowerCase() === d.district_name.toLowerCase());
    if (sec) {
      $('lat').value = sec.lat.toFixed(4);
      $('lon').value = sec.lon.toFixed(4);
      state.lat = sec.lat;
      state.lon = sec.lon;
      setText('locationName', `${sec.name} • ${sec.district}`);
      const preset = $('locationPreset');
      if (preset) preset.value = sec.presetValue;
      syncMaps();
      loadEnvironment(); // Non-blocking background telemetry update
    }
  }

  // Update Detail Card
  setText('detailDistrictName', d.district_name);
  setText('detailReferenceArea', d.reference_area);

  const statusBadge = $('detailStatusBadge');
  if (statusBadge) {
    statusBadge.textContent = d.status;
    statusBadge.className = 'badge ' + (d.status === 'VALID_COMPARISON' ? 'approved' : 'critical');
  }

  setText('detailOlderSceneId', d.older_scene_id || 'NO USABLE SCENE');
  setText('detailOlderMeta', d.older_scene_id ? `Cloud: ${fmt(d.older_cloud_cover, 1)}% | ${d.older_acquisition_datetime ? d.older_acquisition_datetime.slice(0, 10) : '—'}` : 'Not available');

  setText('detailNewerSceneId', d.newer_scene_id || 'NO USABLE SCENE');
  setText('detailNewerMeta', d.newer_scene_id ? `Cloud: ${fmt(d.newer_cloud_cover, 1)}% | ${d.newer_acquisition_datetime ? d.newer_acquisition_datetime.slice(0, 10) : '—'}` : 'Not available');

  setText('detailRetreatVal', d.retreat_m !== null ? `${fmt(d.retreat_m, 1)} m` : 'NO RETREAT VALUE');
  setText('detailAreaVal', d.area_lost_km2 !== null ? `${fmt(d.area_lost_km2, 4)} km²` : '—');

  setText('detailTideState', `${d.newer_tide_state || 'unknown'} (Older: ${d.older_tide_state || 'unknown'})`);
  setText('detailTideWarning', d.tide_flag ? (d.tide_warning || 'Potential tidal stage influence') : 'Tidal stage within normal operational limits');

  setText('detailRationale', d.status_message || 'Representative high-energy coastal monitoring sector.');

  // Update Legend Labels
  setText('legendOlderYear', `${d.older_year || 2025} Baseline (Blue)`);
  setText('legendNewerYear', `${d.newer_year || 2026} Shoreline (Dashed Red)`);

  // Render on Map INSTANTLY with zero animation lag
  renderComparisonOnMap(d);

  // Load and Render 5-Year Historical Timeline (uses cache if available)
  loadDistrictTimeline(d.district_name);
}

function applyLayerVisibilities() {
  const rm = state.maps.retreatMap;
  if (!rm || !rm.m) return;
  const { landLossLayerGroup, shorelineLayerGroup, m } = rm;

  const btnOlder = $('toggleOlder');
  const btnNewer = $('toggleNewer');
  const btnLoss = $('toggleLoss');

  if (btnOlder) btnOlder.className = 'toggle-pill ' + (state.layerVis.older ? 'active' : 'off');
  if (btnNewer) btnNewer.className = 'toggle-pill ' + (state.layerVis.newer ? 'active' : 'off');
  if (btnLoss) btnLoss.className = 'toggle-pill ' + (state.layerVis.loss ? 'active' : 'off');

  // Add loss layer first so it rests beneath the shoreline vectors
  if (rm.lossLayer) {
    if (state.layerVis.loss) {
      if (landLossLayerGroup) {
        if (!landLossLayerGroup.hasLayer(rm.lossLayer)) landLossLayerGroup.addLayer(rm.lossLayer);
      } else if (!m.hasLayer(rm.lossLayer)) {
        m.addLayer(rm.lossLayer);
      }
    } else {
      if (landLossLayerGroup) {
        if (landLossLayerGroup.hasLayer(rm.lossLayer)) landLossLayerGroup.removeLayer(rm.lossLayer);
      } else if (m.hasLayer(rm.lossLayer)) {
        m.removeLayer(rm.lossLayer);
      }
    }
  }

  if (rm.olderLayer) {
    if (state.layerVis.older) {
      if (shorelineLayerGroup) {
        if (!shorelineLayerGroup.hasLayer(rm.olderLayer)) shorelineLayerGroup.addLayer(rm.olderLayer);
      } else if (!m.hasLayer(rm.olderLayer)) {
        m.addLayer(rm.olderLayer);
      }
    } else {
      if (shorelineLayerGroup) {
        if (shorelineLayerGroup.hasLayer(rm.olderLayer)) shorelineLayerGroup.removeLayer(rm.olderLayer);
      } else if (m.hasLayer(rm.olderLayer)) {
        m.removeLayer(rm.olderLayer);
      }
    }
  }

  if (rm.newerLayer) {
    if (state.layerVis.newer) {
      if (shorelineLayerGroup) {
        if (!shorelineLayerGroup.hasLayer(rm.newerLayer)) shorelineLayerGroup.addLayer(rm.newerLayer);
      } else if (!m.hasLayer(rm.newerLayer)) {
        m.addLayer(rm.newerLayer);
      }
    } else {
      if (shorelineLayerGroup) {
        if (shorelineLayerGroup.hasLayer(rm.newerLayer)) shorelineLayerGroup.removeLayer(rm.newerLayer);
      } else if (m.hasLayer(rm.newerLayer)) {
        m.removeLayer(rm.newerLayer);
      }
    }
  }
}

function buildLossPolygon(lines1, lines2) {
  if (!lines1 || !lines2 || lines1.length === 0 || lines2.length === 0) return null;
  // If input is an array of segments, pick the primary segment
  const c1 = Array.isArray(lines1[0]) && Array.isArray(lines1[0][0]) ? lines1.slice().sort((a, b) => b.length - a.length)[0] : lines1;
  const c2 = Array.isArray(lines2[0]) && Array.isArray(lines2[0][0]) ? lines2.slice().sort((a, b) => b.length - a.length)[0] : lines2;
  if (!c1 || !c2 || c1.length < 2 || c2.length < 2) return null;
  let pts2 = c2.slice();

  // Align directionality (North-to-South or South-to-North)
  const dStartStart = Math.hypot(c1[0][0] - pts2[0][0], c1[0][1] - pts2[0][1]);
  const dStartEnd = Math.hypot(c1[0][0] - pts2[pts2.length - 1][0], c1[0][1] - pts2[pts2.length - 1][1]);
  if (dStartEnd < dStartStart) {
    pts2.reverse();
  }

  // Convert GeoJSON [lon, lat] to Leaflet [lat, lon]
  const latlngs1 = c1.map(pt => [pt[1], pt[0]]);
  const latlngs2 = pts2.map(pt => [pt[1], pt[0]]).reverse();
  return [...latlngs1, ...latlngs2];
}

function renderComparisonOnMap(comp) {
  state.currentComparison = comp;
  const el = $('retreatMap');
  if (!el || el.offsetWidth === 0 || el.offsetHeight === 0) {
    return;
  }
  if (!state.maps.retreatMap) {
    initRetreatMap();
  }
  if (!state.maps.retreatMap) return;
  const rm = state.maps.retreatMap;
  const m = rm.m;
  m.invalidateSize();

  // 1. Strict Layer Clearance: Clear previous layers completely to prevent stale geometry overlap (Section 9)
  if (rm.windowLayerGroup) rm.windowLayerGroup.clearLayers();
  if (rm.landLossLayerGroup) rm.landLossLayerGroup.clearLayers();
  if (rm.shorelineLayerGroup) rm.shorelineLayerGroup.clearLayers();

  if (rm.bboxLayer) { m.removeLayer(rm.bboxLayer); rm.bboxLayer = null; }
  if (rm.olderLayer) { m.removeLayer(rm.olderLayer); rm.olderLayer = null; }
  if (rm.newerLayer) { m.removeLayer(rm.newerLayer); rm.newerLayer = null; }
  if (rm.lossLayer) { m.removeLayer(rm.lossLayer); rm.lossLayer = null; }

  // 2. Add Purple Bounding Box Analysis Window
  let bboxBounds = null;
  if (comp.bbox && comp.bbox.length === 4) {
    bboxBounds = [[comp.bbox[1], comp.bbox[0]], [comp.bbox[3], comp.bbox[2]]];
    rm.bboxLayer = L.rectangle(bboxBounds, {
      color: '#9333ea',
      weight: 2,
      dashArray: '6, 6',
      fill: false,
    });
    if (rm.windowLayerGroup) {
      rm.windowLayerGroup.addLayer(rm.bboxLayer);
    } else {
      rm.bboxLayer.addTo(m);
    }
    rm.bboxLayer.bindPopup(`<b>${esc(comp.district_name)}</b><br>${esc(comp.reference_area)}<br><small>Representative Analysis Window</small>`);
  }

  // 3. Strict Geometry Validation Before Display (Section 10)
  const olderValidation = validateShorelineCoords(comp.older_shoreline_geojson, comp.bbox, comp.district_name);
  const newerValidation = validateShorelineCoords(comp.newer_shoreline_geojson, comp.bbox, comp.district_name);
  const isValidComparison = comp.status === 'VALID_COMPARISON' && olderValidation.valid && newerValidation.valid;

  // Handle non-valid status cleanly without drawing misleading or inland lines
  if (!isValidComparison) {
    applyLayerVisibilities();
    setText('retreatMapTitle', `${comp.district_name} Shoreline Vectors`);
    const statusMsg = "Insufficient valid coastal shoreline observation for this period";
    setText('retreatMapSubtitle', `${comp.reference_area} • ${comp.older_year} vs ${comp.newer_year} • ${statusMsg}`);
    setText('retreatMapBadge', `SENTINEL-2 L2A • ${comp.older_year} vs ${comp.newer_year}`);
    if (bboxBounds) {
      try {
        m.fitBounds(bboxBounds, { padding: [25, 25], maxZoom: 15, animate: false });
      } catch (e) {}
    }
    return;
  }

  const cOlder = olderValidation.lines;
  const cNewer = newerValidation.lines;

  // 4. Shaded Land Loss Zone Ribbon Polygon (Section 14: strictly adjacent to actual coastal boundary)
  if (comp.loss_polygon_geojson && comp.loss_polygon_geojson.coordinates && comp.loss_polygon_geojson.coordinates.length > 0) {
    rm.lossLayer = L.geoJSON(comp.loss_polygon_geojson, {
      style: {
        color: '#dc2626',
        weight: 1.5,
        opacity: 0.9,
        dashArray: '4, 4',
        fillColor: '#ef4444',
        fillOpacity: 0.45,
      }
    });
    rm.lossLayer.bindPopup(`
      <div style="font-family: inherit; font-size: 13px; line-height: 1.4;">
        <strong style="color: #ef4444; font-size: 14px;">${esc(comp.district_name)} Coastal Land Loss Zone</strong><br>
        <span style="color: #64748b;">Period:</span> <b>${comp.older_year} → ${comp.newer_year}</b><br>
        <span style="color: #64748b;">Shoreline Retreat:</span> <b style="color: #dc2626;">${comp.retreat_m !== null ? fmt(comp.retreat_m, 1) + ' m' : '—'}</b><br>
        <span style="color: #64748b;">Submerged Land Area:</span> <b style="color: #dc2626;">${comp.area_lost_km2 !== null ? fmt(comp.area_lost_km2, 4) + ' km²' : '—'}</b>
      </div>
    `);
  } else {
    const lossCoords = buildLossPolygon(cOlder, cNewer);
    if (lossCoords && lossCoords.length >= 4) {
      rm.lossLayer = L.polygon(lossCoords, {
        color: '#dc2626',
        weight: 2,
        opacity: 0.9,
        dashArray: '4, 4',
        fillColor: '#ef4444',
        fillOpacity: 0.45,
      });
      rm.lossLayer.bindPopup(`
        <div style="font-family: inherit; font-size: 13px; line-height: 1.4;">
          <strong style="color: #ef4444; font-size: 14px;">${esc(comp.district_name)} Coastal Land Loss Zone</strong><br>
          <span style="color: #64748b;">Period:</span> <b>${comp.older_year} → ${comp.newer_year}</b><br>
          <span style="color: #64748b;">Shoreline Retreat:</span> <b style="color: #dc2626;">${comp.retreat_m !== null ? fmt(comp.retreat_m, 1) + ' m' : '—'}</b><br>
          <span style="color: #64748b;">Submerged Land Area:</span> <b style="color: #dc2626;">${comp.area_lost_km2 !== null ? fmt(comp.area_lost_km2, 4) + ' km²' : '—'}</b>
        </div>
      `);
    }
  }

  // 5. Baseline Shoreline (Solid Cobalt Blue, Weight 4)
  if (cOlder.length > 0) {
    const olderLatLngs = cOlder.map(line => line.map(p => [p[1], p[0]]));
    rm.olderLayer = L.polyline(olderLatLngs, {
      color: '#0284c7',
      weight: 4,
      opacity: 0.95,
      lineCap: 'round',
      lineJoin: 'round',
    });
    rm.olderLayer.bindPopup(`<b>${esc(comp.district_name)} Baseline Shoreline (${comp.older_year})</b>`);
  }

  // 6. Current Shoreline (Dashed Crimson Red, Weight 4)
  if (cNewer.length > 0) {
    const newerLatLngs = cNewer.map(line => line.map(p => [p[1], p[0]]));
    rm.newerLayer = L.polyline(newerLatLngs, {
      color: '#ef4444',
      weight: 4,
      dashArray: '8, 8',
      opacity: 1.0,
      lineCap: 'round',
      lineJoin: 'round',
    });
    rm.newerLayer.bindPopup(`
      <b>${esc(comp.district_name)} Comparison Shoreline (${comp.newer_year})</b><br>
      Retreat: <b>${comp.retreat_m !== null ? fmt(comp.retreat_m, 1) + ' m' : '—'}</b>
    `);
  }

  applyLayerVisibilities();

  // 7. Auto-fit Map to Valid Shoreline Geometry (Section 17: use actual valid shoreline bounds)
  const allShorelineLatLngs = [];
  cOlder.forEach(line => line.forEach(p => allShorelineLatLngs.push([p[1], p[0]])));
  cNewer.forEach(line => line.forEach(p => allShorelineLatLngs.push([p[1], p[0]])));

  if (allShorelineLatLngs.length > 0) {
    const shorelineBounds = L.latLngBounds(allShorelineLatLngs);
    try {
      m.fitBounds(shorelineBounds, { padding: [35, 35], maxZoom: 15, animate: false });
    } catch (e) {
      console.warn('fitBounds skipped:', e);
    }
  } else if (bboxBounds) {
    try {
      m.fitBounds(bboxBounds, { padding: [25, 25], maxZoom: 15, animate: false });
    } catch (e) {}
  }

  setText('retreatMapTitle', `${comp.district_name} Shoreline Vectors`);
  setText('retreatMapSubtitle', `${comp.reference_area} • ${comp.older_year} vs ${comp.newer_year} • Real Sentinel-2 shoreline comparison`);
  setText('retreatMapBadge', `SENTINEL-2 L2A • ${comp.older_year} vs ${comp.newer_year}`);
}

async function loadDistrictTimeline(districtName) {
  state.currentTimelineDistrict = districtName;
  setText('timelineTitle', `5-Year Historical Timeline Explorer • ${districtName}`);
  setText('timelineSubtitle', `Past 5 years land-to-sea conversion & retreat progression`);

  // Instant render if cached in memory
  if (state.timelines[districtName]) {
    const cached = state.timelines[districtName];
    state.activeTimelineData = cached;
    setText('timelineCumLoss', `${fmt(cached.cumulative_area_lost_km2, 4)} km²`);
    renderTimelineUI(cached);
    return;
  }

  const container = $('timelineBarsContainer');
  if (container) {
    container.innerHTML = `<div style="color: #64748b; font-size: 11px; padding: 25px; text-align: center; width: 100%;">Loading 5-year Sentinel-2 L2A historical observations for ${esc(districtName)}…</div>`;
  }

  try {
    const data = await getJSON(`/api/v1/marine/shoreline/timeline?district=${encodeURIComponent(districtName)}`);
    if (state.currentTimelineDistrict !== districtName) return; // Discard outdated response
    state.timelines[districtName] = data;
    state.activeTimelineData = data;

    setText('timelineCumLoss', `${fmt(data.cumulative_area_lost_km2, 4)} km²`);
    renderTimelineUI(data);
  } catch (err) {
    console.error('Timeline error:', err);
    if (container) {
      container.innerHTML = `<div style="color: #ef4444; font-size: 11px; padding: 20px; text-align: center; width: 100%;">Failed to load timeline: ${esc(err.message)}</div>`;
    }
  }
}

function renderTimelineUI(data) {
  const tabsContainer = $('timelinePeriodTabs');
  const barsContainer = $('timelineBarsContainer');
  if (!tabsContainer || !barsContainer) return;

  const pairwise = data.pairwise_comparisons || [];
  if (pairwise.length === 0) return;

  // Update cumulative loss badge and subtitle
  setText('timelineCumLoss', `${fmt(data.cumulative_area_lost_km2, 4)} km²`);
  const subtitle = $('timelineSubtitle');
  if (subtitle) {
    if (data.valid_periods_count !== undefined) {
      subtitle.textContent = `Valid periods: ${data.valid_periods_count} / ${data.total_periods_count} • Sentinel-2 multi-year retreat progression`;
    } else {
      subtitle.textContent = `Past multi-year Sentinel-2 retreat progression`;
    }
  }

  // Render Tabs dynamically from backend pairwise observations
  tabsContainer.innerHTML = '';
  pairwise.forEach((comp, idx) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 't-pill' + (idx === pairwise.length - 1 ? ' active' : '');
    btn.textContent = `${comp.older_year} → ${comp.newer_year}`;
    btn.onclick = () => selectTimelinePeriod(comp, btn);
    tabsContainer.appendChild(btn);
  });

  // Cumulative Button
  const totalBtn = document.createElement('button');
  totalBtn.type = 'button';
  totalBtn.className = 't-pill total';
  totalBtn.textContent = '★ Multi-Year Total';
  totalBtn.onclick = () => selectTimelineCumulative(data, totalBtn);
  tabsContainer.appendChild(totalBtn);

  // Render Bars
  barsContainer.innerHTML = '';
  const validCompLosses = pairwise.filter(p => p.status === 'VALID_COMPARISON').map(p => p.area_lost_km2 || 0);
  const maxLoss = Math.max(...validCompLosses, 0.01);

  pairwise.forEach((comp, idx) => {
    const col = document.createElement('div');
    col.className = 't-bar-col';
    const isValid = comp.status === 'VALID_COMPARISON' && comp.area_lost_km2 !== null;
    const val = isValid ? comp.area_lost_km2 : 0;
    const heightPct = isValid ? Math.max(10, Math.min(100, Math.round((val / maxLoss) * 85))) : 8;
    const valDisplay = isValid ? fmt(val, 3) : 'N/A';
    const tooltip = isValid
      ? `${comp.older_year}–${comp.newer_year}: ${fmt(val, 4)} km² lost, ${fmt(comp.retreat_m, 1)}m retreat`
      : `${comp.older_year}–${comp.newer_year}: ${comp.status_message || comp.status}`;

    col.innerHTML = `
      <div class="t-bar-val" style="${!isValid ? 'color: #94a3b8; font-size: 9px;' : ''}">${valDisplay}</div>
      <div class="t-bar-fill ${!isValid ? 'excluded' : ''}" style="height: ${heightPct}px; ${!isValid ? 'background: #94a3b8; opacity: 0.6;' : ''}" title="${esc(tooltip)}"></div>
      <div class="t-bar-lbl">${comp.older_year}–${comp.newer_year.toString().slice(2)}</div>
    `;
    col.onclick = () => {
      const targetBtn = tabsContainer.children[idx];
      selectTimelinePeriod(comp, targetBtn);
    };
    barsContainer.appendChild(col);
  });

  // Add cumulative total bar
  const totalCol = document.createElement('div');
  totalCol.className = 't-bar-col';
  totalCol.innerHTML = `
    <div class="t-bar-val" style="color: #7c3aed;">${fmt(data.cumulative_area_lost_km2, 2)}</div>
    <div class="t-bar-fill highlight" style="height: 88px;" title="Cumulative Valid Loss: ${fmt(data.cumulative_area_lost_km2, 4)} km² (${data.valid_periods_count || pairwise.length} valid periods)"></div>
    <div class="t-bar-lbl" style="color: #7c3aed; font-weight: 700;">Total</div>
  `;
  totalCol.onclick = () => selectTimelineCumulative(data, totalBtn);
  barsContainer.appendChild(totalCol);

  // Activate the latest year (2025 -> 2026) by default
  const latestComp = pairwise[pairwise.length - 1];
  const latestBtn = tabsContainer.children[pairwise.length - 1];
  selectTimelinePeriod(latestComp, latestBtn);
}

function selectTimelinePeriod(comp, btnEl) {
  document.querySelectorAll('#timelinePeriodTabs .t-pill').forEach(b => b.classList.remove('active'));
  if (btnEl) btnEl.classList.add('active');

  const isValid = comp.status === 'VALID_COMPARISON';

  setText('tmPeriodLoss', isValid && comp.area_lost_km2 !== null ? `${fmt(comp.area_lost_km2, 4)} km²` : '—');
  setText('tmPeriodRetreat', isValid && comp.retreat_m !== null ? `${fmt(comp.retreat_m, 1)} m` : (comp.status === 'NO_USABLE_SCENE' ? 'No usable scene' : '—'));
  setText('tmPeriodLength', `${fmt(comp.coastline_length_km, 1)} km`);

  // Tidal Stage Validation: Problem 12
  const isTideUnavailable = (comp.older_tide_state && comp.older_tide_state.includes('unavailable')) ||
                            (comp.newer_tide_state && comp.newer_tide_state.includes('unavailable'));
  if (isTideUnavailable) {
    setText('tmPeriodTide', 'Historical tide unavailable');
  } else if (comp.tide_flag) {
    setText('tmPeriodTide', '⚠ Tidal Flag');
  } else {
    setText('tmPeriodTide', '✓ Normal');
  }

  // Update Legend Labels dynamically (Problem 4)
  setText('legendOlderYear', `${comp.older_year} Baseline (Blue)`);
  setText('legendNewerYear', `${comp.newer_year} Shoreline (Dashed Red)`);

  // Update Detail Card dynamically (Problem 4)
  setText('detailOlderSceneId', comp.older_scene_id || 'NO USABLE SCENE');
  setText('detailOlderMeta', comp.older_scene_id ? `Cloud: ${fmt(comp.older_cloud_cover, 1)}% | ${comp.older_acquisition_datetime ? comp.older_acquisition_datetime.slice(0, 10) : '—'}` : (comp.older_year ? `${comp.older_year} Scene Unavailable` : 'Not available'));
  setText('detailNewerSceneId', comp.newer_scene_id || 'NO USABLE SCENE');
  setText('detailNewerMeta', comp.newer_scene_id ? `Cloud: ${fmt(comp.newer_cloud_cover, 1)}% | ${comp.newer_acquisition_datetime ? comp.newer_acquisition_datetime.slice(0, 10) : '—'}` : (comp.newer_year ? `${comp.newer_year} Scene Unavailable` : 'Not available'));

  setText('detailRetreatVal', isValid && comp.retreat_m !== null ? `${fmt(comp.retreat_m, 1)} m` : (comp.status === 'NO_USABLE_SCENE' ? 'NO USABLE SCENE' : '—'));
  setText('detailAreaVal', isValid && comp.area_lost_km2 !== null ? `${fmt(comp.area_lost_km2, 4)} km²` : '—');
  setText('detailCoastLength', `${fmt(comp.coastline_length_km, 1)} km`);

  if (isTideUnavailable) {
    setText('detailTideState', 'Historical tide unavailable');
    setText('detailTideWarning', 'Historical tide state cannot be reliably reconstructed for this acquisition.');
  } else if (comp.older_tide_state && comp.newer_tide_state) {
    setText('detailTideState', `${comp.older_tide_state} → ${comp.newer_tide_state}`);
    setText('detailTideWarning', comp.tide_warning || 'Tidal phase verified via Open-Meteo MSL.');
  } else {
    setText('detailTideState', 'Historical tide unavailable');
    setText('detailTideWarning', 'Historical tide data unavailable.');
  }

  const statusBadge = $('detailStatusBadge');
  if (statusBadge) {
    statusBadge.textContent = isValid ? 'VALID' : (comp.status === 'NO_USABLE_SCENE' ? 'NO USABLE SCENE' : (comp.status === 'INVALID_GEOMETRY' ? 'INVALID GEOMETRY' : 'INSUFFICIENT DATA'));
    statusBadge.className = 'badge ' + (isValid ? 'approved' : 'critical');
  }

  setText('detailRationale', comp.status_message || 'Representative high-energy coastal monitoring sector.');

  // Update map to show this period
  renderComparisonOnMap(comp);
}

function selectTimelineCumulative(data, btnEl) {
  document.querySelectorAll('#timelinePeriodTabs .t-pill').forEach(b => b.classList.remove('active'));
  if (btnEl) btnEl.classList.add('active');

  setText('tmPeriodLoss', `${fmt(data.cumulative_area_lost_km2, 4)} km²`);
  setText('tmPeriodRetreat', `${fmt(data.cumulative_retreat_m, 1)} m`);
  setText('tmPeriodLength', `Multi-Year Coast`);
  setText('tmPeriodTide', 'Multi-Year Trend');

  if (data.baseline_5year_comparison) {
    renderComparisonOnMap(data.baseline_5year_comparison);
  }
}

let blinkInterval = null;
let blinkState = 0;

function toggleBlinkCompare() {
  const btn = $('blinkCompareBtn');
  if (blinkInterval) {
    clearInterval(blinkInterval);
    blinkInterval = null;
    if (btn) {
      btn.classList.remove('active');
      btn.textContent = '⚡ Blink / Compare';
    }
    state.layerVis.older = true;
    state.layerVis.newer = true;
    state.layerVis.loss = true;
    applyLayerVisibilities();
    if (state.currentComparison) {
      setText('retreatMapBadge', `SENTINEL-2 L2A • ${state.currentComparison.older_year} vs ${state.currentComparison.newer_year}`);
    }
  } else {
    if (btn) {
      btn.classList.add('active');
      btn.textContent = '⏸ Stop Blink';
    }
    blinkState = 0;
    blinkInterval = setInterval(() => {
      blinkState = 1 - blinkState;
      if (blinkState === 0) {
        state.layerVis.older = true;
        state.layerVis.newer = false;
        state.layerVis.loss = false;
        setText('retreatMapBadge', `VIEWING: 🔵 ${state.currentComparison?.older_year || 2025} BASELINE`);
      } else {
        state.layerVis.older = false;
        state.layerVis.newer = true;
        state.layerVis.loss = true;
        setText('retreatMapBadge', `VIEWING: 🔴 ${state.currentComparison?.newer_year || 2026} CURRENT RETREAT`);
      }
      applyLayerVisibilities();
    }, 650);
  }
}

