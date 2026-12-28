const statusLine = document.getElementById("status");
const form = document.getElementById("filters");

function showStatus(text, isError = false) {
  statusLine.textContent = text;
  statusLine.classList.toggle("error", isError);
}

const showError = (error) => showStatus(`Could not load storms: ${error.message}`, true);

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
  new ResizeObserver(() => map.invalidateSize()).observe(map.getContainer());
  const tracks = L.featureGroup().addTo(map);
  const categories = await getJson("api/categories");
  addLegend(map, categories);
  for (const { name, min_wind } of categories) {
    if (min_wind !== null) form.min_wind.add(new Option(`${name} or stronger`, min_wind));
  }

  let lastRequest = 0;
  async function update() {
    if (!form.reportValidity()) {
      showStatus("Years must be whole numbers from 1800 to 2100.", true);
      return;
    }
    const request = ++lastRequest;
    const params = new URLSearchParams(new FormData(form));
    // Blank fields stay in the URL: "all years" must differ from no query, the default view.
    history.replaceState(null, "", `?${params}`);
    const filled = [...params].filter(([, value]) => value.trim() !== "");
    showStatus("Loading storms…");
    try {
      const storms = await getStorms([...filled, ["include_points", "true"]]);
      if (request !== lastRequest) return; // a newer filter change replaced this one
      tracks.clearLayers();
      storms.forEach((storm) => drawStorm(storm, tracks));
      showStatus(
        storms.length === 0
          ? "No storms match these filters."
          : `${storms.length} storm${storms.length === 1 ? "" : "s"}`,
      );
    } catch (error) {
      if (request === lastRequest) showError(error);
    }
  }

  async function showDefaultView() {
    const seasons = (await getStorms()).map((storm) => storm.season);
    form.reset();
    // IBTrACS lists storms by start date, but take the maximum rather than rely on it.
    form.min_year.value = form.max_year.value = seasons.reduce((a, b) => Math.max(a, b), "");
    await update();
  }

  form.addEventListener("submit", (event) => event.preventDefault());
  form.addEventListener("change", update);
  document
    .getElementById("default-view") // an id of "reset" would hide form.reset()
    .addEventListener("click", () => showDefaultView().catch(showError));

  if (!location.search) return showDefaultView();
  const query = new URLSearchParams(location.search);
  for (const field of form.querySelectorAll("[name]")) field.value = query.get(field.name) ?? "";
  if (form.min_wind.selectedIndex === -1) form.min_wind.value = ""; // not one of the options
  return update();
}

main().catch(showError);
