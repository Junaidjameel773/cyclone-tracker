const HOUR = 3600 * 1000;

const utc = (time) => new Date(time).toISOString().slice(0, 16).replace("T", " ");
const windText = (wind) => (wind === null ? "no wind data" : `${wind} kt`);

function svg(name, attributes, parent, text = "") {
  const element = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  element.textContent = text;
  parent.append(element);
  return element;
}

// Draw at the container's real width, so text keeps its size on narrow screens.
function drawChart(container, points) {
  container.replaceChildren();
  const winds = points.map((point) => point.wind).filter((wind) => wind !== null);
  if (winds.length === 0) {
    container.textContent = "No wind values are recorded for this storm.";
    return;
  }

  const width = container.clientWidth;
  const height = 260;
  const [left, right, top, bottom] = [40, width - 12, 24, height - 44];
  const times = points.map((point) => Date.parse(point.time));
  const start = times[0];
  const span = Math.max(times.at(-1) - start, HOUR); // a single point has no duration
  const maxWind = Math.max(40, Math.ceil(Math.max(...winds) / 20) * 20);
  const x = (time) => left + ((time - start) / span) * (right - left);
  const y = (wind) => bottom - (wind / maxWind) * (bottom - top);

  const chart = svg(
    "svg",
    { width, height, role: "img", "aria-label": "Line chart of wind in knots against UTC time" },
    container,
  );
  svg("text", { x: 0, y: 12 }, chart, "Wind (kt)");
  svg("text", { x: right, y: height - 4, "text-anchor": "end" }, chart, "Time (UTC)");

  for (let wind = 0; wind <= maxWind; wind += maxWind > 80 ? 40 : 20) {
    svg("line", { class: "grid", x1: left, x2: right, y1: y(wind), y2: y(wind) }, chart);
    svg("text", { x: left - 6, y: y(wind) + 4, "text-anchor": "end" }, chart, wind);
  }

  // Ticks fall on round UTC hours, spaced widely enough that "04-25 18:00" labels do not touch.
  const fits = (hours) => ((hours * HOUR) / span) * (right - left) >= 85;
  const step = ([1, 3, 6, 12, 24, 48, 96, 192, 384].find(fits) ?? 768) * HOUR;
  for (let time = Math.ceil(start / step) * step; time <= start + span; time += step) {
    svg("line", { class: "grid", x1: x(time), x2: x(time), y1: bottom, y2: bottom + 5 }, chart);
    const anchor = x(time) > right - 40 ? "end" : x(time) < left + 40 ? "start" : "middle";
    const label = utc(time).slice(5, step < 24 * HOUR ? 16 : 10);
    svg("text", { x: x(time), y: bottom + 20, "text-anchor": anchor }, chart, label);
  }

  let path = "";
  points.forEach(({ wind }, i) => {
    if (wind === null) return;
    const before = points[i - 1]?.wind ?? null;
    const after = points[i + 1]?.wind ?? null;
    path += `${before === null ? "M" : "L"}${x(times[i])} ${y(wind)}`;
    // A value with no neighbor has no line to draw.
    if (before === null && after === null) {
      svg("circle", { class: "dot", cx: x(times[i]), cy: y(wind), r: 4 }, chart);
    }
  });
  svg("path", { class: "wind", d: path }, chart);

  // Invisible full-height bands: hovering anywhere near a point shows its values.
  points.forEach((point, i) => {
    const from = i === 0 ? left : (x(times[i - 1]) + x(times[i])) / 2;
    const to = i === points.length - 1 ? right : (x(times[i]) + x(times[i + 1])) / 2;
    const band = svg(
      "rect",
      { class: "band", x: from, y: top, width: Math.max(to - from, 0), height: bottom - top },
      chart,
    );
    svg("title", {}, band, `${utc(point.time)} UTC: ${windText(point.wind)}, ${point.category}`);
  });
}

function fillTable(points) {
  const body = document.getElementById("points");
  for (const point of points) {
    const row = body.insertRow();
    const wind = point.wind ?? "no data";
    for (const value of [utc(point.time), wind, point.category, point.lat, point.lon]) {
      row.insertCell().textContent = value;
    }
  }
}

async function main() {
  const sid = new URLSearchParams(location.search).get("sid");
  if (!sid) throw new Error("No storm ID in the address");
  const storm = await getJson(`api/storms/${encodeURIComponent(sid)}`);
  const categories = await getJson("api/categories");

  const title = `${storm.name}, ${storm.season}`;
  document.title = `${title} - Cyclone Tracker`;
  document.getElementById("title").textContent = title;
  document.getElementById("details").hidden = false; // before drawing: hidden boxes have no size

  const map = createMap();
  map.fitBounds(drawStorm(storm, map).getBounds(), { padding: [20, 20], maxZoom: 8 });
  document.getElementById("legend").append(createLegend(categories));

  const chart = document.getElementById("chart");
  new ResizeObserver(() => drawChart(chart, storm.points)).observe(chart);
  fillTable(storm.points);

  const peak =
    storm.peak_wind === null ? "unknown" : `${storm.peak_wind} kt (${storm.peak_category})`;
  showStatus(`${utc(storm.start)} to ${utc(storm.end)} UTC. Peak wind: ${peak}`);
}

main().catch((error) => showStatus(`Could not show this storm: ${error.message}`, true));
