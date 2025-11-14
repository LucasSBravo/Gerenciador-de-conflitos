const API_BASE = `${location.protocol}//${location.hostname}:5500`;

const els = {
  country: document.getElementById("filter-country"),
  startDate: document.getElementById("filter-start-date"),
  endDate: document.getElementById("filter-end-date"),
  type: document.getElementById("filter-type"),
  version: document.getElementById("filter-version"),
  applyBtn: document.getElementById("apply-filters-btn"),

  modal: document.getElementById("info-panel"),
  backdrop: document.getElementById("modal-backdrop"),
  closeModalBtn: document.getElementById("close-info-panel"),

  infoTitle: document.getElementById("modal-title"),
  infoPais: document.getElementById("info-pais"),
  infoTipo: document.getElementById("info-tipo"),
  infoData: document.getElementById("info-data"),
  infoIntensidade: document.getElementById("info-intensidade"),
  infoResumo: document.getElementById("info-summary"),
  infoLink: document.getElementById("info-link"),
  infoLinkRow: document.getElementById("info-link-row"),

  toggleHeatmap: document.getElementById("toggle-heatmap")
};

mapboxgl.accessToken =
  "pk.eyJ1Ijoicm9nZXJpb3BpYmMiLCJhIjoiY21nZ2xqcG5hMGhxczJsb2hhM2E1a3ZhcCJ9.-syi0ddg2FvX7i2OKTH9LQ";

const map = new mapboxgl.Map({
  container: "map",
  style: "mapbox://styles/mapbox/satellite-streets-v12",
  center: [20, 25],
  zoom: 1.5,
  projection: "globe",
});

const popup = new mapboxgl.Popup({ closeButton: false, closeOnClick: false });
let heatmapEnabled = false;

// ---------- util ----------
function pick(v1, v2, v3) {
  return v1 ?? v2 ?? v3 ?? "";
}
function cleanDate(d) {
  if (!d) return "—";
  return (d.split ? d.split("T")[0] : d) || d || "—";
}

// ---------- modal ----------
function showModal(props) {
  const p = props || {};

  const title = pick(p.titulo, p.source_headline, "Evento");
  const country = pick(p.pais, p.country, "Desconhecido");
  const tipo = pick(p.tipo_conflito, p.type_of_violence, "—");
  const data = cleanDate(p.data || p.date_start);
  const fat = pick(p.intensidade, p.best, 0);
  const resumo = pick(p.resumo, p.source_article, "Sem resumo disponível.");
  const link = pick(p.source_url, p.url, null);

  els.infoTitle.textContent = title;
  els.infoPais.textContent = country;
  els.infoTipo.textContent = tipo;
  els.infoData.textContent = data;
  els.infoIntensidade.textContent = fat;
  els.infoResumo.textContent = resumo;

  if (els.infoLink && els.infoLinkRow) {
    if (link) {
      els.infoLink.href = link;
      els.infoLink.textContent = "Abrir notícia";
      els.infoLinkRow.style.display = "";
    } else {
      els.infoLink.href = "#";
      els.infoLink.textContent = "Sem link disponível";
    }
  }

  els.modal.classList.remove("hidden");
  els.backdrop.classList.remove("hidden");
}

function closeModal() {
  els.modal.classList.add("hidden");
  els.backdrop.classList.add("hidden");
}
els.closeModalBtn.addEventListener("click", closeModal);
els.backdrop.addEventListener("click", closeModal);

// ---------- fetch ----------
async function fetchConflicts() {
  const params = new URLSearchParams();
  if (els.country.value) params.append("country", els.country.value);
  if (els.startDate.value) params.append("startDate", els.startDate.value);
  if (els.endDate.value) params.append("endDate", els.endDate.value);
  if (els.type.value && els.type.value !== "todos")
    params.append("type", els.type.value);
  if (els.version && els.version.value)
    params.append("version", els.version.value);

  const url = `${API_BASE}/api/conflicts?${params.toString()}`;
  console.log("[FETCH]", url);

  try {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    updateMap(data);
  } catch (err) {
    console.error("[ERRO]", err);
  }
}

// ---------- mapa ----------
function updateMap(data) {
  const features = (data || []).map((ev) => ({
    type: "Feature",
    geometry: { type: "Point", coordinates: [ev.longitude, ev.latitude] },
    properties: ev,
  }));

  const geojsonData = { type: "FeatureCollection", features };

  if (map.getSource("conflicts")) {
    map.getSource("conflicts").setData(geojsonData);
    return;
  }

  map.addSource("conflicts", { type: "geojson", data: geojsonData });

  // layer de bolinhas
  map.addLayer({
    id: "points",
    type: "circle",
    source: "conflicts",
    paint: {
      "circle-radius": 5,
      "circle-color": "#f28cb1",
      "circle-stroke-width": 1,
      "circle-stroke-color": "#fff",
    },
  });

  // layer de calor
  map.addLayer({
    id: "heatmap",
    type: "heatmap",
    source: "conflicts",
    maxzoom: 9,
    layout: { visibility: "none" },
    paint: {
      "heatmap-weight": ["interpolate", ["linear"], ["get", "best"], 0, 0, 100, 1],
      "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 0, 1, 9, 3],
      "heatmap-color": [
        "interpolate",
        ["linear"],
        ["heatmap-density"],
        0, "rgba(33,102,172,0)",
        0.2, "rgb(103,169,207)",
        0.4, "rgb(209,229,240)",
        0.6, "rgb(253,219,199)",
        0.8, "rgb(239,138,98)",
        1, "rgb(178,24,43)"
      ],
      "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 0, 2, 9, 20],
      "heatmap-opacity": 0.85
    }
  });

  // hover → popup
  map.on("mouseenter", "points", (e) => {
    const f = e.features[0];
    const p = f.properties;

    const title = pick(p.titulo, p.source_headline, "Evento");
    const country = pick(p.pais, p.country, "Desconhecido");
    const tipo = pick(p.tipo_conflito, p.type_of_violence, "—");
    const data = cleanDate(p.data || p.date_start);
    const fat = pick(p.intensidade, p.best, 0);

    popup
      .setLngLat(f.geometry.coordinates)
      .setHTML(
        `<div style="font-family:Arial; font-size:13px; color:#0A294E">
          <b>${title}</b><br>
          <strong>País:</strong> ${country}<br>
          <strong>Tipo:</strong> ${tipo}<br>
          <strong>Data:</strong> ${data}<br>
          <strong>Fatalidades:</strong> ${fat}
        </div>`
      )
      .addTo(map);
    map.getCanvas().style.cursor = "pointer";
  });

  map.on("mouseleave", "points", () => {
    map.getCanvas().style.cursor = "";
    popup.remove();
  });

  // click → modal
  map.on("click", "points", (e) => {
    const p = e.features[0].properties;
    showModal(p);
  });
}

// ---------- alternância de visualização ----------
els.toggleHeatmap.addEventListener("click", () => {
  heatmapEnabled = !heatmapEnabled;
  if (heatmapEnabled) {
    map.setLayoutProperty("points", "visibility", "none");
    map.setLayoutProperty("heatmap", "visibility", "visible");
    els.toggleHeatmap.textContent = "🟣 Mapa de Pontos";
  } else {
    map.setLayoutProperty("points", "visibility", "visible");
    map.setLayoutProperty("heatmap", "visibility", "none");
    els.toggleHeatmap.textContent = "🔥 Mapa de Calor";
  }
});

// ---------- init ----------
els.applyBtn.addEventListener("click", fetchConflicts);
map.on("load", () => {
  console.log("[MAP] Mapa carregado");
  fetchConflicts();
});
