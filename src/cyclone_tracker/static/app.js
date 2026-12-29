const form = document.getElementById("filters");

const showError = (error) => showStatus(`Could not load storms: ${error.message}`, true);

const getStorms = (params = {}) => getJson(`api/storms?${new URLSearchParams(params)}`);

// Used for map popups and the storm list. Names are set as text, never parsed as HTML.
function describe(storm, tagName) {
  const wind = storm.peak_wind === null ? "unknown" : `${storm.peak_wind} kt`;
  const element = document.createElement(tagName);
  const link = document.createElement("a");
  link.href = `storm.html?${new URLSearchParams({ sid: storm.sid })}`;
  link.textContent = `${storm.name}, ${storm.season}`;
  element.append(link, `. Peak wind: ${wind}`);
  return element;
}

async function main() {
  const map = createMap();
  const tracks = L.featureGroup().addTo(map);
  const categories = await getJson("api/categories");
  document.getElementById("legend").append(createLegend(categories));
  for (const { name, min_wind } of categories) {
    if (min_wind !== null) form.min_wind.add(new Option(`${name} or stronger`, min_wind));
  }

  for (const country of await getJson("api/countries")) form.country.add(new Option(country));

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
      storms.forEach((storm) => drawStorm(storm, tracks).bindPopup(() => describe(storm, "div")));
      // Tracks are drawn on a canvas, which the keyboard cannot reach. The list can be tabbed.
      document
        .getElementById("storms")
        .replaceChildren(...storms.map((storm) => describe(storm, "li")));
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
  for (const select of [form.min_wind, form.country]) {
    if (select.selectedIndex === -1) select.value = ""; // not one of the options
  }
  return update();
}

main().catch(showError);
