"""API tests. The storms are SYNTHETIC: made-up IDs, names, positions and winds."""

import re

import pytest
from fastapi.testclient import TestClient

from cyclone_tracker import app as app_module
from cyclone_tracker.app import app, load_storms
from cyclone_tracker.storms import CATEGORIES, category

SYNTHETIC_CSV = """\
SID,SEASON,BASIN,SUBBASIN,NAME,ISO_TIME,LAT,LON,TRACK_TYPE,USA_WIND
 ,Year, , , , ,degrees_north,degrees_east, ,kts
SYNTH-A,2000,NI,BB,ALPHA,2000-05-01 00:00:00,10.0,85.0,main,35
SYNTH-A,2000,NI,BB,ALPHA,2000-05-01 03:00:00,10.5,85.5,main,70
SYNTH-B,2005,NI,AS,ALPHABET,2005-05-01 00:00:00,15.0,65.0,main,40
SYNTH-C,2010,NI,AS,GAMMA,2010-05-01 00:00:00,15.0,65.0,main,
SYNTH-D,2015,NI,BB,DELTA,2015-05-01 00:00:00,7.5,83.0,main,
SYNTH-D,2015,NI,BB,DELTA,2015-05-02 00:00:00,7.5,79.0,main,
SYNTH-D,2015,NI,BB,DELTA,2015-05-03 00:00:00,17.0,78.0,main,
SYNTH-E,2016,NI,BB,EPSILON,2016-05-01 00:00:00,15.0,88.0,main,50
SYNTH-E,2016,NI,BB,EPSILON,2016-05-02 00:00:00,17.0,78.0,main,30
"""


@pytest.fixture
def client(tmp_path, monkeypatch):
    source = tmp_path / "synthetic.csv"
    source.write_text(SYNTHETIC_CSV)
    monkeypatch.setenv("IBTRACS_URL", source.as_uri())
    monkeypatch.setenv("CACHE_DIR", str(tmp_path / "cache"))
    load_storms.cache_clear()
    yield TestClient(app)
    load_storms.cache_clear()


def test_health():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_storm_summary_fields(client):
    assert client.get("/api/storms").json()[0] == {
        "sid": "SYNTH-A",
        "name": "ALPHA",
        "season": 2000,
        "subbasin": "BB",
        "start": "2000-05-01T00:00:00Z",
        "end": "2000-05-01T03:00:00Z",
        "peak_wind": 70,
        "peak_category": "Category 1",
        "landfalls": [],
    }


def test_landfalls_are_listed_in_track_order(client):
    assert client.get("/api/storms/SYNTH-D").json()["landfalls"] == ["Sri Lanka", "India"]


def test_countries_are_those_with_a_landfall(client):
    assert client.get("/api/countries").json() == ["India", "Sri Lanka"]


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({}, ["SYNTH-A", "SYNTH-B", "SYNTH-C", "SYNTH-D", "SYNTH-E"]),
        ({"min_year": 2005}, ["SYNTH-B", "SYNTH-C", "SYNTH-D", "SYNTH-E"]),
        ({"max_year": 2005}, ["SYNTH-A", "SYNTH-B"]),
        ({"name": "alpha"}, ["SYNTH-A", "SYNTH-B"]),
        ({"min_wind": 40}, ["SYNTH-A", "SYNTH-B", "SYNTH-E"]),
        ({"min_wind": 0}, ["SYNTH-A", "SYNTH-B", "SYNTH-E"]),
        ({"name": "alpha", "min_year": 2001, "max_year": 2009, "min_wind": 34}, ["SYNTH-B"]),
        ({"name": "gamma", "max_year": 2005}, []),
        ({"country": ""}, ["SYNTH-A", "SYNTH-B", "SYNTH-C", "SYNTH-D", "SYNTH-E"]),
        # SYNTH-D made landfall in both countries, so either one finds it.
        ({"country": "India"}, ["SYNTH-D", "SYNTH-E"]),
        ({"country": "sri lanka"}, ["SYNTH-D"]),
        ({"country": "India", "min_wind": 34}, ["SYNTH-E"]),
        ({"country": "India", "max_year": 2015}, ["SYNTH-D"]),
        ({"country": "Ind"}, []),
    ],
)
def test_filters(client, params, expected):
    response = client.get("/api/storms", params=params)
    assert response.status_code == 200
    assert [storm["sid"] for storm in response.json()] == expected


@pytest.mark.parametrize("params", [{"min_year": "soon"}, {"max_year": ""}, {"min_wind": -1}])
def test_invalid_filters_return_422(client, params):
    assert client.get("/api/storms", params=params).status_code == 422


def test_storm_detail_has_summary_and_ordered_points(client):
    response = client.get("/api/storms/SYNTH-A")
    assert response.status_code == 200
    detail = response.json()
    points = detail.pop("points")
    assert detail == client.get("/api/storms").json()[0]
    assert points == [
        {
            "time": "2000-05-01T00:00:00Z",
            "lat": 10.0,
            "lon": 85.0,
            "wind": 35,
            "category": "Tropical storm",
        },
        {
            "time": "2000-05-01T03:00:00Z",
            "lat": 10.5,
            "lon": 85.5,
            "wind": 70,
            "category": "Category 1",
        },
    ]


def test_list_with_points_matches_storm_details(client):
    params = {"include_points": True, "name": "alpha"}
    assert client.get("/api/storms", params=params).json() == [
        client.get(f"/api/storms/{sid}").json() for sid in ("SYNTH-A", "SYNTH-B")
    ]


def test_category_ranges_match_the_categories_of_points(client):
    categories = client.get("/api/categories").json()
    assert categories[0] == {"name": "Tropical depression", "min_wind": 0, "max_wind": 33}
    assert categories[-2:] == [
        {"name": "Category 5", "min_wind": 137, "max_wind": None},
        {"name": "unknown", "min_wind": None, "max_wind": None},
    ]
    for item in categories:
        assert category(item["min_wind"]) == item["name"]
        if item["max_wind"] is not None:
            assert category(item["max_wind"]) == item["name"]


def test_map_has_a_color_for_every_known_category(client):
    script = client.get("/common.js").text
    colors = dict(re.findall(r'"([^"]+)": "(#[0-9a-f]{6})"', script))
    assert set(colors) == {name for _, name in CATEGORIES}
    assert len(set(colors.values())) == len(colors)


def test_filter_controls_match_api_parameters(client):
    controls = set(re.findall(r'<(?:input|select)[^>]* name="(\w+)"', client.get("/").text))
    operation = client.get("/openapi.json").json()["paths"]["/api/storms"]["get"]
    parameters = {parameter["name"] for parameter in operation["parameters"]}
    assert controls == parameters - {"include_points"}


def test_map_page_and_assets_are_served(client):
    page = client.get("/")
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    assert client.get("/app.js").status_code == 200
    assert client.get("/style.css").status_code == 200


def test_storm_page_names_its_wind_source(client):
    page = client.get("/storm.html").text
    assert "USA_WIND" in page and "1-minute" in page


@pytest.mark.parametrize(("path", "script"), [("/", "/app.js"), ("/storm.html", "/storm.js")])
def test_page_has_every_element_its_scripts_use(client, path, script):
    page = client.get(path)
    assert page.status_code == 200
    scripts = client.get("/common.js").text + client.get(script).text
    used = set(re.findall(r'getElementById\("([\w-]+)"\)', scripts)) | {"map"}
    assert len(used) > 2 and used <= set(re.findall(r'id="([\w-]+)"', page.text))


def test_every_filter_control_is_inside_a_label(client):
    page = client.get("/").text
    labels = "".join(re.findall(r"<label>\s*\w.*?</label>", page, re.DOTALL))
    controls = re.findall(r'<(?:input|select)[^>]* name="\w+"', page)
    assert controls and all(control in labels for control in controls)


@pytest.mark.parametrize("path", ["/", "/storm.html"])
def test_external_assets_are_pinned_with_integrity(client, path):
    tags = re.findall(r"<(?:script|link)[^>]*https://[^>]*>", client.get(path).text)
    assert len(tags) == 2
    for tag in tags:
        assert re.search(r"@\d+\.\d+\.\d+/", tag)
        assert 'integrity="sha256-' in tag


def test_storm_detail_missing_wind_is_null(client):
    [point] = client.get("/api/storms/SYNTH-C").json()["points"]
    assert point["wind"] is None
    assert point["category"] == "unknown"


def test_unknown_storm_returns_404(client):
    response = client.get("/api/storms/NOPE")
    assert response.status_code == 404
    assert response.json() == {"detail": "No storm with ID NOPE"}


def test_data_is_loaded_once(client, monkeypatch):
    calls = []
    fetch = app_module.fetch_ibtracs
    monkeypatch.setattr(app_module, "fetch_ibtracs", lambda: calls.append(1) or fetch())
    client.get("/api/storms")
    client.get("/api/storms")
    assert len(calls) == 1


def test_changed_file_format_returns_503(client, tmp_path):
    (tmp_path / "synthetic.csv").write_text(SYNTHETIC_CSV.replace("USA_WIND", "RENAMED"))
    assert client.get("/api/storms").status_code == 503


def test_failed_download_returns_503_then_recovers(client, tmp_path, monkeypatch):
    good_url = (tmp_path / "synthetic.csv").as_uri()
    monkeypatch.setenv("IBTRACS_URL", (tmp_path / "missing.csv").as_uri())
    response = client.get("/api/storms")
    assert response.status_code == 503
    assert "IBTrACS data is unavailable" in response.json()["detail"]
    monkeypatch.setenv("IBTRACS_URL", good_url)
    assert client.get("/api/storms").status_code == 200
