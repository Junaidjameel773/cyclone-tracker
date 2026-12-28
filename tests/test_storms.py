"""Parser tests.

Rows written in this file are SYNTHETIC: made-up IDs, names, positions and winds. Only
`fixtures/ibtracs_excerpt.csv` is real data, see `fixtures/README.md`.
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from cyclone_tracker.storms import COLUMNS, category, parse_storms

HEADER = "SID,SEASON,BASIN,SUBBASIN,NAME,ISO_TIME,LAT,LON,TRACK_TYPE,USA_WIND\n"
UNITS = " ,Year, , , , ,degrees_north,degrees_east, ,kts\n"


@pytest.fixture
def parse(tmp_path):
    def parse(*rows):
        path = tmp_path / "synthetic.csv"
        path.write_text(HEADER + UNITS + "".join(row + "\n" for row in rows))
        return parse_storms(path)

    return parse


def test_real_excerpt():
    storms = parse_storms(Path(__file__).parent / "fixtures" / "ibtracs_excerpt.csv")
    assert [(s.sid, s.name, s.subbasin, len(s.points), s.peak_wind) for s in storms] == [
        ("2018161N22092", "UNNAMED", "BB", 5, None),
        ("2019116N02090", "FANI", "BB", 71, 150),
        ("2023292N11063", "TEJ", "AS", 43, 105),
    ]
    fani = storms[1]
    assert (fani.start, fani.end) == (
        datetime(2019, 4, 25, 18, tzinfo=UTC),
        datetime(2019, 5, 4, 12, tzinfo=UTC),
    )


def test_groups_rows_by_sid_in_time_order(parse):
    storms = parse(
        "SYNTH-A,2000,NI,BB,ALPHA,2000-01-01 03:00:00,10.5,85.0,main,40",
        "SYNTH-B,2001,NI,AS,BETA,2001-01-01 00:00:00,15.0,65.0,PROVISIONAL,30",
        "SYNTH-A,2000,NI,BB,ALPHA,2000-01-01 00:00:00,10.0,85.5,main,35",
    )
    assert [(s.sid, s.season, s.name, s.subbasin) for s in storms] == [
        ("SYNTH-A", 2000, "ALPHA", "BB"),
        ("SYNTH-B", 2001, "BETA", "AS"),
    ]
    first, second = storms[0].points
    assert first.time == datetime(2000, 1, 1, tzinfo=UTC)
    assert (first.lat, first.lon, first.wind) == (10.0, 85.5, 35)
    assert second.wind == 40


def test_units_row_is_skipped(parse):
    assert parse() == []


@pytest.mark.parametrize("column", sorted(COLUMNS))
def test_missing_column_is_named_in_the_error(tmp_path, column):
    path = tmp_path / "synthetic.csv"
    path.write_text(",".join(COLUMNS - {column}) + "\n")
    with pytest.raises(ValueError, match=f"lacks columns: {column}$"):
        parse_storms(path)


def test_empty_file_is_an_error(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("")
    with pytest.raises(ValueError, match="lacks columns"):
        parse_storms(path)


def test_blank_wind_is_none_not_zero(parse):
    [storm] = parse("SYNTH-A,2000,NI,BB,ALPHA,2000-01-01 00:00:00,10.0,85.5,main, ")
    assert storm.points[0].wind is None


@pytest.mark.parametrize(
    ("wind", "expected"),
    [
        (None, "unknown"),
        (0, "Tropical depression"),
        (33, "Tropical depression"),
        (34, "Tropical storm"),
        (63, "Tropical storm"),
        (64, "Category 1"),
        (82, "Category 1"),
        (83, "Category 2"),
        (95, "Category 2"),
        (96, "Category 3"),
        (112, "Category 3"),
        (113, "Category 4"),
        (136, "Category 4"),
        (137, "Category 5"),
    ],
)
def test_category_thresholds(wind, expected):
    assert category(wind) == expected


def test_peak_ignores_missing_wind(parse):
    known, unknown = parse(
        "SYNTH-A,2000,NI,BB,ALPHA,2000-01-01 00:00:00,10.0,85.5,main,70",
        "SYNTH-A,2000,NI,BB,ALPHA,2000-01-01 03:00:00,10.0,85.5,main, ",
        "SYNTH-A,2000,NI,BB,ALPHA,2000-01-01 06:00:00,10.0,85.5,main,50",
        "SYNTH-B,2000,NI,BB,BETA,2000-01-01 00:00:00,10.0,85.5,main, ",
    )
    assert (known.peak_wind, known.peak_category) == (70, "Category 1")
    assert known.points[1].category == "unknown"
    assert (unknown.peak_wind, unknown.peak_category) == (None, "unknown")


def test_spur_tracks_are_excluded(parse):
    [storm] = parse(
        "SYNTH-A,2000,NI,BB,ALPHA,2000-01-01 00:00:00,10.0,85.5,main,35",
        "SYNTH-A,2000,NI,BB,ALPHA,2000-01-01 00:00:00,12.0,80.0,spur-merge,35",
        "SYNTH-B,2000,NI,BB,BETA,2000-01-01 00:00:00,12.0,80.0,spur-merge,35",
    )
    assert [p.lat for p in storm.points] == [10.0]


def test_subbasin_ignores_points_outside_the_north_indian_basin(parse):
    [storm] = parse(
        "SYNTH-A,2000,WP,MM,ALPHA,2000-01-01 00:00:00,10.0,101.0,main,35",
        "SYNTH-A,2000,NI,BB,ALPHA,2000-01-01 03:00:00,10.0,99.0,main,35",
    )
    assert storm.subbasin == "BB"
    assert len(storm.points) == 2
