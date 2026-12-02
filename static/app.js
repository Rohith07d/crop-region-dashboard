/**
 * AgriStress — Farmer & Association Water Allocator
 * Clean Vanilla JavaScript Frontend (No Build Tools)
 * Pure MySQL CRUD + Open-Meteo Satellite Feed + Dual Stakeholder Modes + Multi-Language (EN, TE, HI)
 */

// Exact 15 Crops Supported by crop_stress_artifacts.joblib
const SUPPORTED_CROPS = [
  "Rice", "Cotton", "Maize", "Soybean", "Groundnut",
  "Chilli_Export", "Turmeric", "Gherkins", "Dragon_Fruit",
  "Pomegranate", "Avocado", "Quinoa", "Bell_Pepper",
  "Guava_Export", "Okra_Export"
];

const GROWTH_STAGES = ["Initial", "Development", "Mid_Season", "Late_Season"];

// Built-in Farm Clusters Fallback (Matches MySQL Seed Order)
const FALLBACK_CLUSTERS = [
  { cluster_id: 1, cluster_name: "Shadnagar Ayacut Cluster", state: "Telangana", soil_type: "Red_Sandy", latitude: 17.07, longitude: 78.21, association_water_quota_liters: 150000 },
  { cluster_id: 2, cluster_name: "Miryalaguda Canal Command", state: "Telangana", soil_type: "Black_Clay", latitude: 16.87, longitude: 79.56, association_water_quota_liters: 250000 },
  { cluster_id: 3, cluster_name: "Bodhan Nizamsagar Block", state: "Telangana", soil_type: "Black_Clay", latitude: 18.66, longitude: 77.88, association_water_quota_liters: 200000 },
  { cluster_id: 4, cluster_name: "Siddipet Komaticheruvu Farms", state: "Telangana", soil_type: "Red_Sandy", latitude: 18.10, longitude: 78.85, association_water_quota_liters: 120000 },
  { cluster_id: 5, cluster_name: "Tenali Western Canal Block", state: "Andhra Pradesh", soil_type: "Alluvial_Loam", latitude: 16.24, longitude: 80.64, association_water_quota_liters: 280000 },
  { cluster_id: 6, cluster_name: "Anantapur Tadipatri Drip Zone", state: "Andhra Pradesh", soil_type: "Red_Sandy", latitude: 14.91, longitude: 78.01, association_water_quota_liters: 100000 },
  { cluster_id: 7, cluster_name: "Bhimavaram Godavari Delta Block", state: "Andhra Pradesh", soil_type: "Alluvial_Loam", latitude: 16.54, longitude: 81.52, association_water_quota_liters: 300000 },
  { cluster_id: 8, cluster_name: "Nandyal KC Canal Ayacut", state: "Andhra Pradesh", soil_type: "Black_Clay", latitude: 15.48, longitude: 78.48, association_water_quota_liters: 180000 }
];

// Earthy Agrarian Theme Palette
const EARTHY_PALETTE = {
  charcoal: "#312C18",
  moss: "#4C543D",
  sage: "#A4B092",
  cream: "#EAE5D9",
  card: "#F6F3EC",
  amber: "#C68B38",
  terracotta: "#B85D3B",
  rust: "#9E2A2B",
  low: "#2E5A36"
};

const RISK_CONFIG = {
  Low: { color: EARTHY_PALETTE.low, badgeClass: "badge-low" },
  Moderate: { color: EARTHY_PALETTE.amber, badgeClass: "badge-moderate" },
  High: { color: EARTHY_PALETTE.terracotta, badgeClass: "badge-high" },
  Critical: { color: EARTHY_PALETTE.rust, badgeClass: "badge-critical" }
};

const CROP_ICONS = {
  Rice: "🌾", Cotton: "👕", Maize: "🌽", Soybean: "🌱", Groundnut: "🥜",
  Chilli_Export: "🌶️", Turmeric: "🟡", Gherkins: "🥒", Dragon_Fruit: "🐉",
  Pomegranate: "🍎", Avocado: "🥑", Quinoa: "🌾", Bell_Pepper: "🫑",
  Guava_Export: "🍐", Okra_Export: "🥬"
};

// Application State
let allClusters = [...FALLBACK_CLUSTERS];
let currentClusterId = 1;
let currentClusterObj = FALLBACK_CLUSTERS[0];
let activeStateFilter = "all";
let stakeholderRole = "Farmer";
let availableWaterLiters = 50000;
let waterSourceType = "Borewell";
let farmerPlots = [];
let supportedCrops = [...SUPPORTED_CROPS];
let currentLang = "en";

// Cached UI Data for Dynamic Re-translation
let lastClusterMeta = null;
let lastWeatherData = null;
let lastSimulationData = null;
let lastForecastData = null;
let lastProjectedMetrics = null;
let lastFutureCropsData = null;
let lastLogsData = [];

// Request Concurrency Guards
let activeDashboardRequestId = 0;
let activeSimulateRequestId = 0;
let activeFutureCropsRequestId = 0;

// Chart.js Instances
let riskChartInstance = null;
let allocationChartInstance = null;
let forecastChartInstance = null;

// ============================================================================
// Initialization & Event Binding
// ============================================================================
function initApp() {
  try {
    setupEventListeners();
  } catch (err) {
    console.warn("Event listeners setup warning:", err);
  }

  const savedLang = localStorage.getItem("app_lang");
  const welcomeModal = document.getElementById("welcomeLangModal");

  if (!savedLang) {
    currentLang = "en";
    if (welcomeModal) welcomeModal.style.display = "flex";
  } else {
    currentLang = ["en", "te", "hi"].includes(savedLang) ? savedLang : "en";
    if (welcomeModal) welcomeModal.style.display = "none";
  }

  applyLanguage(currentLang);
  renderClusterDropdown();
  loadClusters();
  loadClusterDashboard(currentClusterId);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initApp);
} else {
  initApp();
}

function setupEventListeners() {
  // Pre-Dashboard Language Modal
  document.querySelectorAll(".lang-option-card").forEach((card) => {
    card.addEventListener("click", () => {
      const chosenLang = card.dataset.lang;
      if (chosenLang && ["en", "te", "hi"].includes(chosenLang)) {
        setLanguage(chosenLang);
        const welcomeModal = document.getElementById("welcomeLangModal");
        if (welcomeModal) welcomeModal.style.display = "none";
        loadClusterDashboard(currentClusterId);
      }
    });
  });

  // Top Header Language Pill Switcher
  document.querySelectorAll(".lang-pill-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const chosenLang = btn.dataset.lang;
      if (chosenLang && ["en", "te", "hi"].includes(chosenLang)) {
        setLanguage(chosenLang);
      }
    });
  });

  // Dual Stakeholder Mode Switcher
  document.querySelectorAll(".role-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const role = btn.dataset.role;
      if (role && (role === "Farmer" || role === "Association_Officer")) {
        switchStakeholderRole(role);
      }
    });
  });

  // State Filter
  const stateFilter = document.getElementById("stateFilter");
  if (stateFilter) {
    stateFilter.addEventListener("change", (e) => {
      activeStateFilter = e.target.value;
      renderClusterDropdown();
    });
  }

  // Cluster Dropdown
  const clusterSelect = document.getElementById("clusterSelect");
  if (clusterSelect) {
    clusterSelect.addEventListener("change", (e) => {
      currentClusterId = parseInt(e.target.value, 10) || 1;
      loadClusterDashboard(currentClusterId);
    });
  }

  // Cluster Modal Triggers
  const browseBtn = document.getElementById("browseClustersBtn");
  if (browseBtn) browseBtn.addEventListener("click", openClusterModal);

  const changeBtn = document.getElementById("changeClusterBtn");
  if (changeBtn) changeBtn.addEventListener("click", openClusterModal);

  const closeBtn = document.getElementById("closeClusterModalBtn");
  if (closeBtn) closeBtn.addEventListener("click", closeClusterModal);

  const clusterModal = document.getElementById("clusterModal");
  if (clusterModal) {
    clusterModal.addEventListener("click", (e) => {
      if (e.target === clusterModal) closeClusterModal();
    });
  }

  // Modal State Tabs
  document.querySelectorAll(".modal-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".modal-tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      renderClusterModalGrid(tab.dataset.tabState);
    });
  });

  // Plot CRUD Modal Events
  const closePlotBtn = document.getElementById("closePlotModalBtn");
  if (closePlotBtn) closePlotBtn.addEventListener("click", closePlotModal);

  const cancelPlotBtn = document.getElementById("cancelPlotModalBtn");
  if (cancelPlotBtn) cancelPlotBtn.addEventListener("click", closePlotModal);

  const plotCrudModal = document.getElementById("plotCrudModal");
  if (plotCrudModal) {
    plotCrudModal.addEventListener("click", (e) => {
      if (e.target === plotCrudModal) closePlotModal();
    });
  }

  const plotCrudForm = document.getElementById("plotCrudForm");
  if (plotCrudForm) {
    plotCrudForm.addEventListener("submit", handlePlotFormSubmit);
  }

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeClusterModal();
      closePlotModal();
    }
  });

  // Sync Weather
  const syncBtn = document.getElementById("syncWeatherBtn");
  if (syncBtn) {
    syncBtn.addEventListener("click", () => {
      const msg = currentLang === "te"
        ? "ఉపగ్రహ సమాచారాన్ని రీఫ్రెష్ చేస్తోంది..."
        : (currentLang === "hi" ? "लाइव उपग्रह मौसम डेटा रीफ़्रेश किया जा रहा है..." : "Re-fetching live Open-Meteo satellite feed...");
      showToast(msg);
      loadClusterDashboard(currentClusterId);
    });
  }

  // Water Supply Input & Slider
  const waterInput = document.getElementById("waterSupplyInput");
  const waterSlider = document.getElementById("waterSupplySlider");

  if (waterInput && waterSlider) {
    waterInput.addEventListener("change", (e) => {
      const val = Math.max(1000, parseFloat(e.target.value) || 10000);
      availableWaterLiters = val;
      waterSlider.value = Math.min(val, parseFloat(waterSlider.max));
      simulateAllocation();
    });

    waterSlider.addEventListener("input", (e) => {
      const val = parseFloat(e.target.value);
      availableWaterLiters = val;
      waterInput.value = val;
      simulateAllocation();
    });
  }

  // Quick Water Presets
  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const val = parseFloat(btn.dataset.liters);
      setAvailableWaterUI(val);
      simulateAllocation();
    });
  });

  // Water Source Select
  const waterSourceSelect = document.getElementById("waterSourceSelect");
  if (waterSourceSelect) {
    waterSourceSelect.addEventListener("change", (e) => {
      waterSourceType = e.target.value;
      simulateAllocation();
    });
  }

  // Use Canal Quota Button (Association Officer)
  const useQuotaBtn = document.getElementById("useQuotaBtn");
  if (useQuotaBtn) {
    useQuotaBtn.addEventListener("click", () => {
      if (currentClusterObj) {
        const quota = parseFloat(currentClusterObj.association_water_quota_liters) || 150000;
        setAvailableWaterUI(quota);
        simulateAllocation();
      }
    });
  }

  // Save Allocation Schedule Button (Association Officer -> MySQL irrigation_logs)
  const saveScheduleBtn = document.getElementById("saveScheduleBtn");
  if (saveScheduleBtn) {
    saveScheduleBtn.addEventListener("click", saveAllocationScheduleLog);
  }

  // Add Field Plot Button -> Opens Plot Modal (POST /api/clusters/{id}/plots)
  const addPlotBtn = document.getElementById("addPlotBtn");
  if (addPlotBtn) {
    addPlotBtn.addEventListener("click", () => openPlotModal(null));
  }

  // Simulate Button
  const recalcBtn = document.getElementById("recalculateBtn");
  if (recalcBtn) {
    recalcBtn.addEventListener("click", () => {
      simulateAllocation();
      const msg = currentLang === "te"
        ? "ఉపగ్రహ సమాచారంతో నీటి కేటాయింపులు లెక్కించబడ్డాయి."
        : (currentLang === "hi" ? "लाइव उपग्रह डेटा के साथ सिंचाई आवंटन की गणना की गई।" : "Allocation recalculated with live ECMWF satellite feed.");
      showToast(msg);
    });
  }
}

function setAvailableWaterUI(liters) {
  availableWaterLiters = liters;
  const waterInput = document.getElementById("waterSupplyInput");
  const waterSlider = document.getElementById("waterSupplySlider");
  if (waterInput) waterInput.value = liters;
  if (waterSlider) waterSlider.value = Math.min(liters, parseFloat(waterSlider.max));
}

// ============================================================================
// Dual Stakeholder Mode Management
// ============================================================================
function switchStakeholderRole(role) {
  stakeholderRole = role;
  document.querySelectorAll(".role-btn").forEach((btn) => {
    if (btn.dataset.role === role) btn.classList.add("active");
    else btn.classList.remove("active");
  });

  const quotaStrip = document.getElementById("officerQuotaStrip");
  const logsCard = document.getElementById("associationLogsCard");
  const sourceSelect = document.getElementById("waterSourceSelect");

  if (role === "Association_Officer") {
    if (quotaStrip) quotaStrip.style.display = "flex";
    if (logsCard) logsCard.style.display = "block";
    if (currentClusterObj) {
      setAvailableWaterUI(parseFloat(currentClusterObj.association_water_quota_liters) || 150000);
    }
    if (sourceSelect) {
      sourceSelect.value = "Canal Lift";
      waterSourceType = "Canal Lift";
    }
    loadIrrigationLogs(currentClusterId);
  } else {
    if (quotaStrip) quotaStrip.style.display = "none";
    if (logsCard) logsCard.style.display = "none";
    setAvailableWaterUI(50000);
    if (sourceSelect) {
      sourceSelect.value = "Borewell";
      waterSourceType = "Borewell";
    }
  }

  simulateAllocation();
}

// ============================================================================
// Multi-Language Management & Dynamic DOM Translation
// ============================================================================
function setLanguage(lang) {
  if (!["en", "te", "hi"].includes(lang)) lang = "en";
  currentLang = lang;
  localStorage.setItem("app_lang", lang);
  applyLanguage(lang);

  const toastMsg = lang === "te"
    ? "భాషను తెలుగులోకి మార్చడం జరిగింది"
    : (lang === "hi" ? "भाषा को हिन्दी में बदल दिया गया है" : "Language switched to English");
  showToast(toastMsg);
}

function applyLanguage(lang) {
  const dicts = window.TRANSLATIONS || {};
  if (!dicts[lang]) lang = "en";
  currentLang = lang;

  const metaTitle = dicts[lang]?.meta?.title;
  if (metaTitle) document.title = metaTitle;

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const keyPath = el.getAttribute("data-i18n");
    const val = getNestedTranslation(dicts[lang], keyPath);
    if (val !== undefined) {
      el.textContent = val;
    }
  });

  document.querySelectorAll("[data-i18n-optgroup]").forEach((el) => {
    const stateKey = el.getAttribute("data-i18n-optgroup");
    const translatedState = dicts[lang]?.states?.[stateKey] || stateKey;
    el.label = `📍 ${translatedState}`;
  });

  document.querySelectorAll(".lang-pill-btn").forEach((btn) => {
    if (btn.dataset.lang === lang) btn.classList.add("active");
    else btn.classList.remove("active");
  });

  const stateFilter = document.getElementById("stateFilter");
  if (stateFilter) {
    Array.from(stateFilter.options).forEach((opt) => {
      if (opt.value === "all") opt.textContent = dicts[lang]?.states?.all || "All States";
      else if (opt.value === "Telangana") opt.textContent = dicts[lang]?.states?.Telangana || "Telangana";
      else if (opt.value === "Andhra Pradesh") opt.textContent = dicts[lang]?.states?.["Andhra Pradesh"] || "Andhra Pradesh";
    });
  }

  const waterSourceSelect = document.getElementById("waterSourceSelect");
  if (waterSourceSelect) {
    Array.from(waterSourceSelect.options).forEach((opt) => {
      const trans = dicts[lang]?.sources?.[opt.value];
      if (trans) opt.textContent = trans;
    });
  }

  if (lastClusterMeta) renderClusterMeta(lastClusterMeta.cluster, lastClusterMeta.dbType);
  if (lastWeatherData) renderLiveWeatherRibbon(lastWeatherData);
  renderClusterDropdown();
  renderFarmerFieldsConfigTable();
  populatePlotModalSelects();
  if (lastSimulationData) renderSimulationResults(lastSimulationData);
  if (lastForecastData && lastProjectedMetrics) renderForecastChart(lastForecastData, lastProjectedMetrics);
  if (lastFutureCropsData) renderFutureCropsList(lastFutureCropsData);
  if (lastLogsData) renderIrrigationLogs(lastLogsData);

  const modal = document.getElementById("clusterModal");
  if (modal && modal.style.display !== "none") {
    const activeTab = document.querySelector(".modal-tab.active");
    renderClusterModalGrid(activeTab ? activeTab.dataset.tabState : "all");
  }
}

function getNestedTranslation(obj, path) {
  if (!obj || !path) return undefined;
  const parts = path.split(".");
  let cur = obj;
  for (let i = 0; i < parts.length; i++) {
    if (cur[parts[i]] === undefined) return undefined;
    cur = cur[parts[i]];
  }
  return cur;
}

// ============================================================================
// Farm Clusters Loading & Modal
// ============================================================================
async function loadClusters() {
  try {
    const res = await fetch("/api/clusters");
    if (!res.ok) throw new Error("API status " + res.status);
    const data = await res.json();
    if (data.clusters && data.clusters.length > 0) {
      allClusters = data.clusters;
      const found = allClusters.find((c) => c.cluster_id === currentClusterId);
      currentClusterObj = found || allClusters[0];
      currentClusterId = currentClusterObj.cluster_id;
    }
    if (data.supported_crops && data.supported_crops.length > 0) {
      supportedCrops = data.supported_crops;
    }
  } catch (err) {
    console.warn("Failed to load clusters from API:", err);
  } finally {
    renderClusterDropdown();
  }
}

function renderClusterDropdown() {
  const select = document.getElementById("clusterSelect");
  if (!select) return;
  select.innerHTML = "";

  const filtered = activeStateFilter === "all"
    ? allClusters
    : allClusters.filter((c) => c.state === activeStateFilter);

  if (filtered.length === 0) {
    const opt = document.createElement("option");
    opt.value = "";
    opt.textContent = "No clusters found";
    select.appendChild(opt);
    return;
  }

  const byState = {};
  for (let i = 0; i < filtered.length; i++) {
    const c = filtered[i];
    if (!byState[c.state]) byState[c.state] = [];
    byState[c.state].push(c);
  }

  const dicts = window.TRANSLATIONS || {};
  Object.keys(byState).sort().forEach((stateName) => {
    const optgroup = document.createElement("optgroup");
    const translatedState = dicts[currentLang]?.states?.[stateName] || stateName;
    optgroup.label = `📍 ${translatedState}`;

    byState[stateName].forEach((c) => {
      const opt = document.createElement("option");
      opt.value = String(c.cluster_id);
      const soilLabel = dicts[currentLang]?.soils?.[c.soil_type] || c.soil_type.replace("_", " ");
      opt.textContent = `${c.cluster_name} (${soilLabel})`;
      if (c.cluster_id === currentClusterId) opt.selected = true;
      optgroup.appendChild(opt);
    });
    select.appendChild(optgroup);
  });

  if (!filtered.some((c) => c.cluster_id === currentClusterId)) {
    currentClusterId = filtered[0].cluster_id;
  }
  select.value = String(currentClusterId);
}

function openClusterModal() {
  const modal = document.getElementById("clusterModal");
  if (!modal) return;
  modal.style.display = "flex";
  document.querySelectorAll(".modal-tab").forEach((t) => {
    if (t.dataset.tabState === "all") t.classList.add("active");
    else t.classList.remove("active");
  });
  renderClusterModalGrid("all");
}

function closeClusterModal() {
  const modal = document.getElementById("clusterModal");
  if (modal) modal.style.display = "none";
}

function renderClusterModalGrid(filterState = "all") {
  const grid = document.getElementById("clusterModalGrid");
  if (!grid) return;
  grid.innerHTML = "";

  const clusters = filterState === "all"
    ? allClusters
    : allClusters.filter((c) => c.state === filterState);

  const dicts = window.TRANSLATIONS || {};
  const soilWord = dicts[currentLang]?.modal?.soil_label || "Soil:";
  const gpsWord = dicts[currentLang]?.modal?.gps_label || "GPS:";
  const activeWord = dicts[currentLang]?.modal?.active_badge || "✓ Active";
  const quotaWord = dicts[currentLang]?.planner?.canal_quota_label || "Quota:";

  clusters.forEach((c) => {
    const isSelected = c.cluster_id === currentClusterId;
    const soilLabel = dicts[currentLang]?.soils?.[c.soil_type] || c.soil_type.replace("_", " ");
    const stateLabel = dicts[currentLang]?.states?.[c.state] || c.state;

    const card = document.createElement("div");
    card.className = `cluster-card-item ${isSelected ? "selected" : ""}`;
    card.innerHTML = `
      <div class="cluster-card-header">
        <div>
          <div class="cluster-card-title">${c.cluster_name}</div>
          <div class="cluster-card-assoc">${quotaWord} ${formatNumber(c.association_water_quota_liters)} L</div>
        </div>
        <span class="meta-pill state-pill" style="font-size: 11px;">${stateLabel}</span>
      </div>
      <div class="cluster-card-details">
        <span><b>${soilWord}</b> ${soilLabel}</span>
        <span><b>${gpsWord}</b> ${Number(c.latitude).toFixed(2)}°N, ${Number(c.longitude).toFixed(2)}°E</span>
        ${isSelected ? `<span style="background: var(--accent-forest); color: #fff; font-weight: bold; border-color: var(--accent-forest);">${activeWord}</span>` : ""}
      </div>
    `;

    card.addEventListener("click", () => {
      currentClusterId = c.cluster_id;
      const stateFilter = document.getElementById("stateFilter");
      if (stateFilter && stateFilter.value !== "all" && stateFilter.value !== c.state) {
        stateFilter.value = "all";
        activeStateFilter = "all";
      }
      renderClusterDropdown();
      loadClusterDashboard(currentClusterId);
      closeClusterModal();
      showToast(`Loaded ${c.cluster_name}`);
    });
    grid.appendChild(card);
  });
}

// ============================================================================
// Load Dashboard, Weather & MySQL Plots for Selected Cluster
// ============================================================================
async function loadClusterDashboard(clusterId) {
  const reqId = ++activeDashboardRequestId;
  try {
    const res = await fetch(
      `/api/clusters/${clusterId}/dashboard?stakeholder_role=${encodeURIComponent(stakeholderRole)}`
    );
    if (!res.ok) throw new Error("Dashboard API returned " + res.status);
    const data = await res.json();
    if (reqId !== activeDashboardRequestId) return;

    currentClusterObj = data.cluster;
    currentClusterId = data.cluster.cluster_id;

    if (stakeholderRole === "Association_Officer") {
      setAvailableWaterUI(parseFloat(data.cluster.association_water_quota_liters) || 150000);
    }

    if (data.supported_crops && data.supported_crops.length > 0) {
      supportedCrops = data.supported_crops;
    }

    renderClusterMeta(data.cluster, data.database_backend);
    renderLiveWeatherRibbon(data.weather);

    const quotaEl = document.getElementById("officerQuotaValue");
    if (quotaEl) {
      quotaEl.textContent = `${formatNumber(data.cluster.association_water_quota_liters)} L`;
    }

    farmerPlots = (data.db_plots || []).map((p) => ({
      plot_id: p.plot_id,
      farmer_name: p.farmer_name,
      crop_code: p.crop_code,
      growth_stage: p.growth_stage,
      area_acres: parseFloat(p.area_acres) || 1.5,
      soil_moisture_root: p.soil_moisture_root !== null ? parseFloat(p.soil_moisture_root) : 0.35
    }));

    renderFarmerFieldsConfigTable();
    renderSimulationResults({
      cluster_id: data.cluster.cluster_id,
      cluster_name: data.cluster.cluster_name,
      water_budget: data.water_budget,
      summary: data.summary,
      plots: data.plots
    });
    renderIrrigationLogs(data.recent_logs || []);

    loadFutureCrops(clusterId);
  } catch (err) {
    console.error("Cluster dashboard load failed:", err);
    showToast("Failed to load cluster data from MySQL");
  }
}

function renderClusterMeta(c, dbType) {
  lastClusterMeta = { cluster: c, dbType };
  const dicts = window.TRANSLATIONS || {};
  document.getElementById("clusterNameTitle").textContent = c.cluster_name;

  const quotaWord = dicts[currentLang]?.planner?.canal_quota_label || "Association Canal Quota:";
  document.getElementById("clusterAssocName").textContent = `${quotaWord} ${formatNumber(c.association_water_quota_liters)} L`;

  const stateLabel = dicts[currentLang]?.states?.[c.state] || c.state;
  document.getElementById("clusterStatePill").textContent = stateLabel;
  document.getElementById("clusterCoords").textContent = `${Number(c.latitude).toFixed(2)}°N, ${Number(c.longitude).toFixed(2)}°E`;

  const soilLabel = dicts[currentLang]?.soils?.[c.soil_type] || c.soil_type.replace("_", " ");
  document.getElementById("clusterSoil").textContent = soilLabel;
  document.getElementById("dbSourceVal").textContent = `${dbType} (${c.cluster_id ? "crop_regional_db" : "DB"})`;
}

function renderLiveWeatherRibbon(w) {
  lastWeatherData = w;
  const dicts = window.TRANSLATIONS || {};
  const sourceLabel = w.is_live
    ? (dicts[currentLang]?.weather?.source_live || "Live Open-Meteo Satellite Feed")
    : (dicts[currentLang]?.weather?.source_cache || "Fallback Cache");
  document.getElementById("weatherSourceBadge").textContent = sourceLabel;

  const latSuffix = dicts[currentLang]?.weather?.latency_suffix || "ms latency";
  document.getElementById("weatherLatencyBadge").textContent = `${w.client_latency_ms || 115} ${latSuffix}`;
  document.getElementById("weatherDateBadge").textContent = w.today_date || (dicts[currentLang]?.weather?.today || "Today");

  document.getElementById("wTemp").textContent = `${w.temp_max}° / ${w.temp_min}°C`;
  document.getElementById("wHumidity").textContent = `${w.humidity}%`;
  document.getElementById("wWind").textContent = `${w.wind_speed} m/s`;
  document.getElementById("wSolar").textContent = `${w.solar_radiation} MJ/m²`;
  document.getElementById("wRain").textContent = `${w.rainfall_10d} mm`;
  document.getElementById("wEt0").textContent = `${w.et0_10d} mm`;
  document.getElementById("wSoilRoot").textContent = `${w.soil_moisture_root} m³/m³`;
  document.getElementById("wSoilTopProf").textContent = `${w.soil_moisture_top} / ${w.soil_moisture_prof}`;
}

// ============================================================================
// MySQL CRUD Operations on Farmer Plots (POST / PUT / DELETE)
// ============================================================================
function renderFarmerFieldsConfigTable() {
  const tbody = document.getElementById("farmerFieldsConfigTbody");
  if (!tbody) return;
  tbody.innerHTML = "";

  const dicts = window.TRANSLATIONS || {};

  if (farmerPlots.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding: 20px; color: var(--text-muted);">No plots found in MySQL for this cluster. Click '+ Add Field Plot' to insert one.</td></tr>`;
    return;
  }

  for (let idx = 0; idx < farmerPlots.length; idx++) {
    const p = farmerPlots[idx];
    const tr = document.createElement("tr");

    const cropOptions = supportedCrops.map((c) => {
      const translatedCrop = dicts[currentLang]?.crops?.[c] || c.replace("_", " ");
      return `<option value="${c}" ${c === p.crop_code ? "selected" : ""}>${CROP_ICONS[c] || "🌱"} ${translatedCrop}</option>`;
    }).join("");

    const stageOptions = GROWTH_STAGES.map((s) => {
      const translatedStage = dicts[currentLang]?.stages?.[s] || s.replace("_", " ");
      return `<option value="${s}" ${s === p.growth_stage ? "selected" : ""}>${translatedStage}</option>`;
    }).join("");

    const acLabel = currentLang === "te" ? "ఎక." : (currentLang === "hi" ? "एकड़" : "ac");
    const editTitle = dicts[currentLang]?.planner?.btn_edit || "Edit";
    const removeTitle = dicts[currentLang]?.planner?.btn_remove || "Remove";

    tr.innerHTML = `
      <td><strong>#${p.plot_id}</strong></td>
      <td>
        <input type="text" class="table-input" value="${p.farmer_name}" style="width: 150px;"
               onchange="inlineUpdatePlot(${idx}, 'farmer_name', this.value)" />
      </td>
      <td>
        <select class="table-input" onchange="inlineUpdatePlot(${idx}, 'crop_code', this.value)">
          ${cropOptions}
        </select>
      </td>
      <td>
        <select class="table-input" onchange="inlineUpdatePlot(${idx}, 'growth_stage', this.value)">
          ${stageOptions}
        </select>
      </td>
      <td>
        <input type="number" class="table-input area-input" min="0.1" max="100" step="0.1" value="${p.area_acres}"
               onchange="inlineUpdatePlot(${idx}, 'area_acres', parseFloat(this.value) || 1.0)" />
        <span style="font-size: 11px; color: var(--text-muted);">${acLabel}</span>
      </td>
      <td>
        <input type="number" class="table-input area-input" min="0.05" max="0.95" step="0.01" value="${p.soil_moisture_root}"
               onchange="inlineUpdatePlot(${idx}, 'soil_moisture_root', parseFloat(this.value) || 0.35)" />
      </td>
      <td style="text-align: center; white-space: nowrap;">
        <button type="button" class="btn btn-secondary btn-sm" onclick="openPlotModal(${idx})" title="${editTitle}">✏️</button>
        <button type="button" class="btn btn-danger btn-sm" onclick="deletePlotFromMySQL(${p.plot_id}, ${idx})" title="${removeTitle}">🗑️</button>
      </td>
    `;
    tbody.appendChild(tr);
  }
}

async function inlineUpdatePlot(index, field, value) {
  const plot = farmerPlots[index];
  if (!plot) return;
  plot[field] = value;

  try {
    const res = await fetch(`/api/plots/${plot.plot_id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ [field]: value })
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Update failed");
    }
    showToast(`Saved ${plot.farmer_name} (#${plot.plot_id}) to MySQL`);
    simulateAllocation();
  } catch (err) {
    console.error("PUT /api/plots failed:", err);
    showToast("MySQL update error: " + err.message);
  }
}

async function deletePlotFromMySQL(plotId, index) {
  if (farmerPlots.length <= 1) {
    const warning = currentLang === "te"
      ? "కనీసం ఒక పొలం నమోదు తప్పనిసరి."
      : (currentLang === "hi" ? "कम से कम एक खेत का होना अनिवार्य है।" : "At least one field plot is required.");
    showToast(warning);
    return;
  }

  try {
    const res = await fetch(`/api/plots/${plotId}`, { method: "DELETE" });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Delete failed");
    }
    farmerPlots.splice(index, 1);
    renderFarmerFieldsConfigTable();
    simulateAllocation();
    showToast(`Deleted plot #${plotId} from MySQL`);
  } catch (err) {
    console.error("DELETE /api/plots failed:", err);
    showToast("MySQL delete error: " + err.message);
  }
}

function populatePlotModalSelects() {
  const cropSel = document.getElementById("plotCropSelect");
  const stageSel = document.getElementById("plotStageSelect");
  const dicts = window.TRANSLATIONS || {};

  if (cropSel) {
    const prevVal = cropSel.value;
    cropSel.innerHTML = "";
    supportedCrops.forEach((c) => {
      const opt = document.createElement("option");
      opt.value = c;
      const label = dicts[currentLang]?.crops?.[c] || c.replace("_", " ");
      opt.textContent = `${CROP_ICONS[c] || "🌱"} ${label}`;
      cropSel.appendChild(opt);
    });
    if (prevVal && supportedCrops.includes(prevVal)) cropSel.value = prevVal;
  }

  if (stageSel) {
    const prevStage = stageSel.value;
    stageSel.innerHTML = "";
    GROWTH_STAGES.forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s;
      opt.textContent = dicts[currentLang]?.stages?.[s] || s.replace("_", " ");
      stageSel.appendChild(opt);
    });
    if (prevStage && GROWTH_STAGES.includes(prevStage)) stageSel.value = prevStage;
  }
}

function openPlotModal(index = null) {
  const modal = document.getElementById("plotCrudModal");
  if (!modal) return;
  populatePlotModalSelects();

  const dicts = window.TRANSLATIONS || {};
  const titleEl = document.getElementById("plotModalTitle");
  const idInput = document.getElementById("editPlotIdInput");
  const farmerInput = document.getElementById("plotFarmerNameInput");
  const cropSel = document.getElementById("plotCropSelect");
  const stageSel = document.getElementById("plotStageSelect");
  const areaInput = document.getElementById("plotAreaInput");
  const moistureInput = document.getElementById("plotMoistureInput");

  if (index !== null && farmerPlots[index]) {
    const p = farmerPlots[index];
    if (titleEl) titleEl.textContent = dicts[currentLang]?.planner?.modal_edit_plot || "Edit Farmer Plot (MySQL)";
    idInput.value = String(p.plot_id);
    farmerInput.value = p.farmer_name;
    cropSel.value = p.crop_code;
    stageSel.value = p.growth_stage;
    areaInput.value = p.area_acres;
    moistureInput.value = p.soil_moisture_root;
  } else {
    if (titleEl) titleEl.textContent = dicts[currentLang]?.planner?.modal_add_plot || "Add New Farmer Plot (MySQL)";
    idInput.value = "";
    farmerInput.value = "";
    cropSel.value = "Cotton";
    stageSel.value = "Mid_Season";
    areaInput.value = "2.0";
    moistureInput.value = "0.35";
  }

  modal.style.display = "flex";
}

function closePlotModal() {
  const modal = document.getElementById("plotCrudModal");
  if (modal) modal.style.display = "none";
}

async function handlePlotFormSubmit(e) {
  e.preventDefault();
  const plotIdVal = document.getElementById("editPlotIdInput").value;
  const payload = {
    farmer_name: document.getElementById("plotFarmerNameInput").value.trim(),
    crop_code: document.getElementById("plotCropSelect").value,
    growth_stage: document.getElementById("plotStageSelect").value,
    area_acres: parseFloat(document.getElementById("plotAreaInput").value) || 1.5,
    soil_moisture_root: parseFloat(document.getElementById("plotMoistureInput").value) || 0.35
  };

  try {
    if (plotIdVal) {
      // UPDATE existing plot via PUT /api/plots/{plot_id}
      const res = await fetch(`/api/plots/${plotIdVal}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Failed to update plot");
      }
      const data = await res.json();
      const idx = farmerPlots.findIndex((x) => x.plot_id === parseInt(plotIdVal, 10));
      if (idx !== -1 && data.plot) {
        farmerPlots[idx] = {
          plot_id: data.plot.plot_id,
          farmer_name: data.plot.farmer_name,
          crop_code: data.plot.crop_code,
          growth_stage: data.plot.growth_stage,
          area_acres: parseFloat(data.plot.area_acres),
          soil_moisture_root: parseFloat(data.plot.soil_moisture_root)
        };
      }
      showToast(`Updated plot #${plotIdVal} in MySQL`);
    } else {
      // CREATE new plot via POST /api/clusters/{cluster_id}/plots
      const res = await fetch(`/api/clusters/${currentClusterId}/plots`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Failed to create plot");
      }
      const data = await res.json();
      if (data.plot) {
        farmerPlots.push({
          plot_id: data.plot.plot_id,
          farmer_name: data.plot.farmer_name,
          crop_code: data.plot.crop_code,
          growth_stage: data.plot.growth_stage,
          area_acres: parseFloat(data.plot.area_acres),
          soil_moisture_root: parseFloat(data.plot.soil_moisture_root)
        });
      }
      showToast(`Added ${payload.farmer_name}'s plot to MySQL`);
    }

    closePlotModal();
    renderFarmerFieldsConfigTable();
    simulateAllocation();
  } catch (err) {
    console.error("Plot CRUD error:", err);
    showToast("MySQL save error: " + err.message);
  }
}

window.inlineUpdatePlot = inlineUpdatePlot;
window.deletePlotFromMySQL = deletePlotFromMySQL;
window.openPlotModal = openPlotModal;

// ============================================================================
// Allocation Simulation (POST /api/simulate-allocation)
// ============================================================================
async function simulateAllocation() {
  if (farmerPlots.length === 0 || !currentClusterId) return;
  const reqId = ++activeSimulateRequestId;

  const payload = {
    stakeholder_role: stakeholderRole,
    cluster_id: currentClusterId,
    available_water_liters: availableWaterLiters,
    water_source_type: waterSourceType,
    plots: farmerPlots.map((p) => ({
      plot_id: p.plot_id,
      farmer_name: p.farmer_name,
      crop_code: p.crop_code,
      growth_stage: p.growth_stage,
      area_acres: p.area_acres,
      soil_moisture_root: p.soil_moisture_root
    }))
  };

  try {
    const res = await fetch("/api/simulate-allocation", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Simulation failed");
    }
    const data = await res.json();
    if (reqId !== activeSimulateRequestId) return;
    renderSimulationResults(data);
  } catch (err) {
    console.error("Simulation error:", err);
    showToast("Allocation simulation error: " + err.message);
  }
}

function renderSimulationResults(data) {
  lastSimulationData = data;
  const budget = data.water_budget;
  const summary = data.summary;
  const plots = data.plots;
  const dicts = window.TRANSLATIONS || {};

  // Deficit / Surplus Banner
  const banner = document.getElementById("deficitSurplusBanner");
  const iconElem = document.getElementById("feedbackIcon");
  const statusElem = document.getElementById("feedbackStatus");
  const msgElem = document.getElementById("feedbackMessage");
  const covElem = document.getElementById("feedbackCoverage");

  banner.className = `water-feedback-banner ${budget.water_status === "SURPLUS" ? "surplus" : "deficit"}`;
  iconElem.textContent = budget.water_status === "SURPLUS" ? "✅" : "⚠️";
  statusElem.textContent = budget.water_status === "SURPLUS"
    ? (dicts[currentLang]?.planner?.status_surplus || "SUFFICIENT WATER SUPPLY")
    : (dicts[currentLang]?.planner?.status_deficit || "WATER DEFICIT ALERT");

  msgElem.textContent = generateFeedbackMessage(
    budget.water_status,
    budget.available_water_liters,
    budget.water_balance_liters,
    budget.coverage_pct,
    currentLang
  );

  const demandMetText = dicts[currentLang]?.planner?.stress_met_suffix || "Stress Demand Met";
  covElem.textContent = `${budget.coverage_pct}% ${demandMetText}`;

  // KPI Cards
  document.getElementById("kpiTotalAcres").textContent = summary.total_acreage;
  document.getElementById("kpiPlotCount").textContent = summary.total_plots;

  const varietiesWord = dicts[currentLang]?.kpi?.varieties_unit || "crop types";
  document.getElementById("kpiCropVarieties").textContent = `${new Set(plots.map((p) => p.crop_code)).size} ${varietiesWord}`;

  document.getElementById("kpiAvgCsi").textContent = summary.farm_avg_csi.toFixed(3);
  const csiBadge = document.getElementById("kpiCsiBadge");
  const avgCsi = summary.farm_avg_csi;
  const riskLabels = dicts[currentLang]?.risks || {};

  if (avgCsi < 0.25) {
    csiBadge.textContent = riskLabels.Low || "Low";
    csiBadge.className = "badge badge-low";
  } else if (avgCsi < 0.50) {
    csiBadge.textContent = riskLabels.Moderate || "Moderate";
    csiBadge.className = "badge badge-moderate";
  } else if (avgCsi < 0.70) {
    csiBadge.textContent = riskLabels.High || "High";
    csiBadge.className = "badge badge-high";
  } else {
    csiBadge.textContent = riskLabels.Critical || "Critical";
    csiBadge.className = "badge badge-critical";
  }

  document.getElementById("kpiTotalDemand").textContent = formatNumber(budget.total_recommended_liters);
  document.getElementById("kpiCoverageFooter").textContent = `Supply: ${formatNumber(budget.available_water_liters)} L (${budget.coverage_pct}%)`;

  renderAllocationResultsTable(plots);
  renderRiskDonutChart(summary.risk_distribution);
  renderAllocationBarChart(plots);
}

function renderAllocationResultsTable(plots) {
  const tbody = document.getElementById("allocationResultsTbody");
  if (!tbody) return;
  tbody.innerHTML = "";
  const dicts = window.TRANSLATIONS || {};

  for (let i = 0; i < plots.length; i++) {
    const p = plots[i];
    const tr = document.createElement("tr");

    let rankClass = "rank-badge";
    if (p.priority_rank === 1) rankClass += " rank-1";
    else if (p.priority_rank === 2) rankClass += " rank-2";

    const riskBadgeClass = (RISK_CONFIG[p.risk_level] || {}).badgeClass || "badge-moderate";
    const icon = CROP_ICONS[p.crop_code] || "🌱";
    const cropLabel = dicts[currentLang]?.crops?.[p.crop_code] || p.crop_code.replace("_", " ");
    const stageLabel = dicts[currentLang]?.stages?.[p.growth_stage] || p.growth_stage.replace("_", " ");
    const riskLabel = dicts[currentLang]?.risks?.[p.risk_level] || p.risk_level;
    const translatedDriver = translateStressDriver(p.primary_driver, currentLang);
    const depthWord = currentLang === "te" ? "లోతు" : (currentLang === "hi" ? "गहराई" : "depth");
    const shareWord = currentLang === "te" ? "వాటా" : (currentLang === "hi" ? "हिस्सा" : "share");
    const acWord = currentLang === "te" ? "ఎక." : (currentLang === "hi" ? "एकड़" : "ac");

    tr.innerHTML = `
      <td><span class="${rankClass}">#${p.priority_rank}</span></td>
      <td><strong>#${p.plot_id}</strong></td>
      <td><strong>${p.farmer_name || "Farmer"}</strong></td>
      <td><span>${icon} ${cropLabel}</span></td>
      <td><span class="meta-pill" style="background:#EAE5D9; color:var(--text-main); font-size:11px;">${stageLabel}</span></td>
      <td><b>${p.area_acres}</b> ${acWord}</td>
      <td>${p.blended_soil_moisture}</td>
      <td><b>${p.predicted_csi.toFixed(3)}</b></td>
      <td><span class="badge ${riskBadgeClass}">${riskLabel}</span></td>
      <td><b style="color: var(--accent-forest);">${p.priority_score}</b></td>
      <td>
        <strong>${formatNumber(p.ideal_liters)} L</strong>
        <div style="font-size: 11px; color: var(--text-faint);">${p.ideal_depth_mm} mm ${depthWord}</div>
      </td>
      <td>
        <strong style="color: var(--primary-dark); font-size: 14px;">${formatNumber(p.allocated_liters)} L</strong>
        <div style="font-size: 11px; color: var(--accent-forest); font-weight: 700;">${p.water_share_pct}% ${shareWord}</div>
      </td>
      <td>
        <span class="badge" style="background: #EAE5D9; color: var(--accent-forest); font-weight: 700;">${p.allocated_depth_mm} mm</span>
      </td>
      <td class="stress-driver-cell" title="${translatedDriver}">${translatedDriver}</td>
    `;
    tbody.appendChild(tr);
  }
}

// ============================================================================
// Association Officer Logs (POST / GET /api/clusters/{cluster_id}/logs)
// ============================================================================
async function saveAllocationScheduleLog() {
  if (!currentClusterId) return;
  if (!lastSimulationData || lastSimulationData.water_budget.available_water_liters !== availableWaterLiters) {
    await simulateAllocation();
  }
  if (!lastSimulationData) return;

  const payload = {
    stakeholder_role: stakeholderRole,
    total_water_allocated_liters: availableWaterLiters,
    avg_csi: lastSimulationData.summary.farm_avg_csi,
    plots_served: lastSimulationData.summary.total_plots
  };

  try {
    const res = await fetch(`/api/clusters/${currentClusterId}/logs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Failed to save log");
    }
    showToast("Saved allocation schedule to MySQL irrigation_logs");
    loadIrrigationLogs(currentClusterId);
  } catch (err) {
    console.error("Save log error:", err);
    showToast("Error saving log: " + err.message);
  }
}

async function loadIrrigationLogs(clusterId) {
  try {
    const res = await fetch(`/api/clusters/${clusterId}/logs`);
    if (!res.ok) return;
    const data = await res.json();
    renderIrrigationLogs(data.logs || []);
  } catch (err) {
    console.warn("Failed to load logs:", err);
  }
}

function renderIrrigationLogs(logs) {
  lastLogsData = logs;
  const tbody = document.getElementById("irrigationLogsTbody");
  if (!tbody) return;
  tbody.innerHTML = "";
  const dicts = window.TRANSLATIONS || {};

  if (!logs || logs.length === 0) {
    const emptyText = dicts[currentLang]?.planner?.no_logs || "No allocation schedules logged for this cluster yet.";
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding: 14px; color: var(--text-muted);">${emptyText}</td></tr>`;
    return;
  }

  for (let i = 0; i < logs.length; i++) {
    const log = logs[i];
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><strong>#${log.log_id}</strong></td>
      <td>${log.created_at || "—"}</td>
      <td><span class="meta-pill" style="background:#EAE5D9; color:var(--text-main); font-size:11px;">${log.stakeholder_role}</span></td>
      <td><strong>${formatNumber(log.total_water_allocated_liters)} L</strong></td>
      <td><b>${Number(log.avg_csi).toFixed(3)}</b></td>
      <td>${log.plots_served}</td>
    `;
    tbody.appendChild(tr);
  }
}

// ============================================================================
// Charts (Risk Donut + Allocation Bar + 14-Day Forecast)
// ============================================================================
function renderRiskDonutChart(riskDist) {
  const ctx = document.getElementById("riskChart").getContext("2d");
  if (riskChartInstance) riskChartInstance.destroy();

  const dicts = window.TRANSLATIONS || {};
  const rawLabels = ["Low", "Moderate", "High", "Critical"];
  const displayLabels = rawLabels.map((l) => dicts[currentLang]?.risks?.[l] || l);
  const counts = rawLabels.map((l) => riskDist[l] || 0);

  riskChartInstance = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: displayLabels,
      datasets: [{
        data: counts,
        backgroundColor: [EARTHY_PALETTE.low, EARTHY_PALETTE.amber, EARTHY_PALETTE.terracotta, EARTHY_PALETTE.rust],
        borderColor: "#FFFFFF",
        borderWidth: 2,
        hoverOffset: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: "bottom",
          labels: {
            color: EARTHY_PALETTE.charcoal,
            font: { size: 12, weight: "bold", family: "'Plus Jakarta Sans', 'Noto Sans Telugu', 'Noto Sans Devanagari', sans-serif" },
            padding: 14
          }
        }
      },
      cutout: "68%"
    }
  });
}

function renderAllocationBarChart(plots) {
  const ctx = document.getElementById("allocationChart").getContext("2d");
  if (allocationChartInstance) allocationChartInstance.destroy();

  const dicts = window.TRANSLATIONS || {};
  const labels = plots.map((p) => {
    const cName = dicts[currentLang]?.crops?.[p.crop_code] || p.crop_code.replace("_", " ");
    return `#${p.plot_id} (${cName})`;
  });

  allocationChartInstance = new Chart(ctx, {
    type: "bar",
    data: {
      labels: labels,
      datasets: [
        {
          label: dicts[currentLang]?.charts?.alloc_bar_label || "Allocated Water (L)",
          data: plots.map((p) => p.allocated_liters),
          backgroundColor: "rgba(76, 84, 61, 0.85)",
          borderColor: EARTHY_PALETTE.moss,
          borderWidth: 1,
          borderRadius: 4,
          yAxisID: "y"
        },
        {
          label: dicts[currentLang]?.charts?.area_line_label || "Field Area (Acres)",
          data: plots.map((p) => p.area_acres),
          type: "line",
          borderColor: EARTHY_PALETTE.amber,
          backgroundColor: "rgba(198, 139, 56, 0.2)",
          borderWidth: 2.5,
          pointRadius: 4,
          pointBackgroundColor: EARTHY_PALETTE.amber,
          yAxisID: "y1"
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      scales: {
        x: {
          ticks: { color: EARTHY_PALETTE.charcoal, font: { size: 11, weight: "600", family: "'Plus Jakarta Sans', 'Noto Sans Telugu', 'Noto Sans Devanagari', sans-serif" } },
          grid: { color: "rgba(164, 176, 146, 0.3)" }
        },
        y: {
          type: "linear",
          position: "left",
          ticks: { color: EARTHY_PALETTE.moss, callback: (v) => `${(v / 1000).toFixed(0)}k L` },
          grid: { color: "rgba(164, 176, 146, 0.3)" }
        },
        y1: {
          type: "linear",
          position: "right",
          ticks: { color: EARTHY_PALETTE.amber },
          grid: { drawOnChartArea: false }
        }
      },
      plugins: {
        legend: {
          position: "top",
          labels: { color: EARTHY_PALETTE.charcoal, font: { size: 11, weight: "bold", family: "'Plus Jakarta Sans', 'Noto Sans Telugu', 'Noto Sans Devanagari', sans-serif" } }
        }
      }
    }
  });
}

// ============================================================================
// Section 2: 14-Day Forecast & Top 5 Future Crops
// ============================================================================
async function loadFutureCrops(clusterId) {
  const reqId = ++activeFutureCropsRequestId;
  try {
    const res = await fetch(`/api/clusters/${clusterId}/future-crops`);
    if (!res.ok) throw new Error("Future crops API returned " + res.status);
    const data = await res.json();
    if (reqId !== activeFutureCropsRequestId) return;

    renderForecastChart(data.forecast_14d, data.projected_metrics);
    renderFutureCropsList(data.top_future_crops);
  } catch (err) {
    console.error("Future crops error:", err);
  }
}

function renderForecastChart(forecast, metrics) {
  lastForecastData = forecast;
  lastProjectedMetrics = metrics;

  const dicts = window.TRANSLATIONS || {};
  const tmaxWord = dicts[currentLang]?.charts?.avg_tmax_label || "Avg Temp Max:";
  const rainWord = dicts[currentLang]?.charts?.total_rain_label || "Total Rain (14d):";
  const et0Word = dicts[currentLang]?.charts?.et0_label || "ET0 Demand:";
  const netDeficitWord = currentLang === "te" ? "నికర లోటు:" : (currentLang === "hi" ? "शुद्ध कमी:" : "Water Balance:");

  const pillsWrap = document.getElementById("forecastPills");
  pillsWrap.innerHTML = `
    <span class="f-pill">${tmaxWord} <b>${metrics.avg_future_temp_max}°C</b></span>
    <span class="f-pill">${rainWord} <b>${metrics.sum_future_rainfall_14d} mm</b></span>
    <span class="f-pill">${et0Word} <b>${metrics.sum_future_et0_14d} mm</b></span>
    <span class="f-pill">${netDeficitWord} <b>${metrics.projected_water_balance} mm</b></span>
  `;

  const ctx = document.getElementById("forecastChart").getContext("2d");
  if (forecastChartInstance) forecastChartInstance.destroy();

  const labels = forecast.map((f) => {
    const parts = f.date.split("-");
    return `${parts[1]}/${parts[2]}`;
  });

  const tmaxLabel = currentLang === "te" ? "గరిష్ట ఉష్ణోగ్రత (°C)" : (currentLang === "hi" ? "अधिकतम तापमान (°C)" : "Projected Max Temp (°C)");
  const rainLabel = currentLang === "te" ? "వర్షపాతం (మి.మీ)" : (currentLang === "hi" ? "वर्षा (मिमी)" : "Precipitation (mm)");
  const et0Label = currentLang === "te" ? "ET0 బాష్పీభవనం (మి.మీ)" : (currentLang === "hi" ? "ET0 वाष्पोत्सर्जन (मिमी)" : "ET0 Evapotranspiration (mm)");

  forecastChartInstance = new Chart(ctx, {
    type: "bar",
    data: {
      labels: labels,
      datasets: [
        {
          label: tmaxLabel,
          data: forecast.map((f) => f.temp_max),
          type: "line",
          borderColor: EARTHY_PALETTE.terracotta,
          backgroundColor: "rgba(184, 93, 59, 0.15)",
          borderWidth: 2.5,
          pointRadius: 3,
          yAxisID: "yTemp",
          tension: 0.3
        },
        {
          label: rainLabel,
          data: forecast.map((f) => f.rainfall),
          backgroundColor: "rgba(76, 84, 61, 0.8)",
          borderColor: EARTHY_PALETTE.moss,
          borderWidth: 1,
          yAxisID: "yRain",
          borderRadius: 3
        },
        {
          label: et0Label,
          data: forecast.map((f) => f.et0),
          backgroundColor: "rgba(164, 176, 146, 0.7)",
          borderColor: EARTHY_PALETTE.sage,
          borderWidth: 1,
          yAxisID: "yRain",
          borderRadius: 3
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      scales: {
        x: {
          ticks: { color: EARTHY_PALETTE.charcoal, font: { size: 10, family: "'Plus Jakarta Sans', 'Noto Sans Telugu', 'Noto Sans Devanagari', sans-serif" } },
          grid: { color: "rgba(164, 176, 146, 0.3)" }
        },
        yTemp: {
          type: "linear",
          position: "right",
          title: { display: true, text: "°C", color: EARTHY_PALETTE.terracotta },
          ticks: { color: EARTHY_PALETTE.terracotta },
          grid: { drawOnChartArea: false }
        },
        yRain: {
          type: "linear",
          position: "left",
          title: { display: true, text: "mm", color: EARTHY_PALETTE.moss },
          ticks: { color: EARTHY_PALETTE.moss },
          grid: { color: "rgba(164, 176, 146, 0.3)" }
        }
      },
      plugins: {
        legend: {
          position: "top",
          labels: { color: EARTHY_PALETTE.charcoal, font: { size: 11, weight: "bold", family: "'Plus Jakarta Sans', 'Noto Sans Telugu', 'Noto Sans Devanagari', sans-serif" } }
        }
      }
    }
  });
}

function renderFutureCropsList(crops) {
  lastFutureCropsData = crops;
  const container = document.getElementById("futureCropsList");
  if (!container) return;
  container.innerHTML = "";
  const dicts = window.TRANSLATIONS || {};

  if (!crops || crops.length === 0) {
    container.innerHTML = `<div class="loading-state">No crop recommendations available.</div>`;
    return;
  }

  const fitWord = dicts[currentLang]?.charts?.fit_suffix || "Fit";
  const projCsiWord = dicts[currentLang]?.charts?.proj_csi || "Projected CSI:";
  const riskWord = dicts[currentLang]?.charts?.risk || "Risk:";
  const heatTolWord = dicts[currentLang]?.charts?.heat_tol || "Heat Tol:";

  for (let idx = 0; idx < crops.length; idx++) {
    const c = crops[idx];
    const card = document.createElement("div");
    card.className = "crop-card";
    const icon = CROP_ICONS[c.crop_code] || "🌱";
    const badgeClass = (RISK_CONFIG[c.risk_level] || {}).badgeClass || "badge-low";
    const cropLabel = dicts[currentLang]?.crops?.[c.crop_code] || c.crop_code.replace("_", " ");
    const riskLabel = dicts[currentLang]?.risks?.[c.risk_level] || c.risk_level;
    const translatedReasoning = translateFutureReasoning(c.reasoning, currentLang);

    card.innerHTML = `
      <div class="crop-card-top">
        <span class="crop-name">${icon} #${idx + 1} ${cropLabel}</span>
        <span class="crop-suitability">${c.suitability_score_pct}% ${fitWord}</span>
      </div>
      <div class="crop-card-metrics">
        <span>${projCsiWord} <b>${c.projected_csi.toFixed(3)}</b></span>
        <span>${riskWord} <span class="badge ${badgeClass}">${riskLabel}</span></span>
        <span>${heatTolWord} <b>${c.temp_tolerance}°C</b></span>
      </div>
      <div class="crop-card-rationale">${translatedReasoning}</div>
    `;
    container.appendChild(card);
  }
}

// ============================================================================
// Helper Utilities
// ============================================================================
function formatNumber(num) {
  if (num === undefined || num === null) return "0";
  return Number(num).toLocaleString("en-US", { maximumFractionDigits: 1 });
}

function showToast(message) {
  const toast = document.getElementById("toast");
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add("show");
  setTimeout(() => {
    toast.classList.remove("show");
  }, 3000);
}
