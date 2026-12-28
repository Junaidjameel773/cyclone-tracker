const statusLine = document.getElementById("status");

function showStatus(text, isError = false) {
  statusLine.textContent = text;
  statusLine.classList.toggle("error", isError);
}

// Matplotlib's "inferno" steps: lightness falls steadily, so the order survives color blindness.
const COLORS = {
  "Tropical depression": "#fcffa4",
  "Tropical storm": "#fac228",
  "Category 1": "#f57d15",
  "Category 2": "#d44842",
  "Category 3": "#9f2a63",
  "Category 4": "#65156e",
  "Category 5": "#280b53",
};
const OUTLINE = "#222";
const UNKNOWN_COLOR = "#666";

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    throw new Error(typeof detail === "string" ? detail : `Server error ${response.status}`);
  }
  return response.json();
}

const getStorms = (params = {}) => getJson(`api/storms?${new URLSearchParams(params)}`);

// Leaflet renders popup strings as HTML, so build an element and set its text instead.
function popup(storm) {
  const wind = storm.peak_wind === null ? "unknown" : `${storm.peak_wind} kt`;
  const element = document.createElement("div");
  element.textContent = `${storm.name}, ${storm.season}. Peak wind: ${wind}`;
  return element;
}

// Join consecutive segments that start in the same category, so they draw as one line.
function categoryRuns(points) {
  const runs = [];
  points.slice(0, -1).forEach((point, i) => {
    if (runs.at(-1)?.category !== point.category) {
      runs.push({ category: point.category, path: [[point.lat, point.lon]] });
    }
    runs.at(-1).path.push([points[i + 1].lat, points[i + 1].lon]);
  });
  return runs;
}

function drawStorm(storm, layer) {
  const track = L.featureGroup();
  const [first] = storm.points;
  if (storm.points.length === 1) {
    // A single point has no line to draw.
    const fillColor = COLORS[first.category] ?? UNKNOWN_COLOR;
    L.circleMarker([first.lat, first.lon], {
      radius: 5,
      color: OUTLINE,
      weight: 1,
      fillColor,
      fillOpacity: 1,
    }).addTo(track);
  }
  for (const { category, path } of categoryRuns(storm.points)) {
    const color = COLORS[category];
    if (color) {
      // The dark outline keeps pale colors visible on the base map.
      L.polyline(path, { color: OUTLINE, weight: 6, opacity: 1 }).addTo(track);
      L.polyline(path, { color, weight: 4, opacity: 1 }).addTo(track);
    } else {
      L.polyline(path, { color: UNKNOWN_COLOR, weight: 3, opacity: 1, dashArray: "4 6" }).addTo(track);
    }
  }
  track.bindPopup(() => popup(storm)).addTo(layer);
}

function windRange({ min_wind, max_wind }) {
  if (min_wind === null) return "no wind data";
  if (max_wind === null) return `${min_wind} kt or more`;
  return min_wind === 0 ? `below ${max_wind + 1} kt` : `${min_wind}-${max_wind} kt`;
}

function addLegend(map, categories) {
  const legend = L.control({ position: "bottomleft" });
  legend.onAdd = () => {
    const box = L.DomUtil.create("div", "legend");
    L.DomUtil.create("h2", "", box).textContent = "Wind at segment start (1-minute)";
    const list = L.DomUtil.create("ul", "", box);
    for (const category of categories) {
      const item = L.DomUtil.create("li", "", list);
      const swatch = L.DomUtil.create("span", "swatch", item);
      const color = COLORS[category.name];
      if (color) swatch.style.background = color;
      else swatch.classList.add("unknown");
      item.append(`${category.name}: ${windRange(category)}`);
    }
    return box;
  };
  legend.addTo(map);
}

async function main() {
  const map = L.map("map", { preferCanvas: true }).setView([15, 77], 5);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  const tracks = L.featureGroup().addTo(map);
  addLegend(map, await getJson("api/categories"));

  const latest = (await getStorms()).reduce((year, s) => Math.max(year, s.season), -Infinity);
  if (latest === -Infinity) {
    showStatus("The dataset has no storms.");
    return;
  }
  const storms = await getStorms({ min_year: latest, max_year: latest, include_points: true });
  storms.forEach((storm) => drawStorm(storm, tracks));
  showStatus(`${latest} season: ${storms.length} storm${storms.length === 1 ? "" : "s"}`);
}

main().catch((error) => showStatus(`Could not load the map: ${error.message}`, true));
