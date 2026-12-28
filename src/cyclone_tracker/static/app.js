const statusLine = document.getElementById("status");

function showStatus(text, isError = false) {
  statusLine.textContent = text;
  statusLine.classList.toggle("error", isError);
}

async function getStorms(params = {}) {
  const response = await fetch(`api/storms?${new URLSearchParams(params)}`);
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    throw new Error(typeof detail === "string" ? detail : `Server error ${response.status}`);
  }
  return response.json();
}

// Leaflet renders popup strings as HTML, so build an element and set its text instead.
function popup(storm) {
  const wind = storm.peak_wind === null ? "unknown" : `${storm.peak_wind} kt`;
  const element = document.createElement("div");
  element.textContent = `${storm.name}, ${storm.season}. Peak wind: ${wind}`;
  return element;
}

function drawStorm(storm, layer) {
  const path = storm.points.map((p) => [p.lat, p.lon]);
  // A storm with a single point has no line to draw.
  const track =
    path.length > 1
      ? L.polyline(path, { color: "#0b5394", weight: 4 })
      : L.circleMarker(path[0], { color: "#0b5394", radius: 5 });
  track.bindPopup(() => popup(storm)).addTo(layer);
}

async function main() {
  const map = L.map("map", { preferCanvas: true }).setView([15, 77], 5);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  const tracks = L.featureGroup().addTo(map);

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
