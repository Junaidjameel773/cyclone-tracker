"""Parser tests. Every row here is SYNTHETIC: made-up IDs, names, positions and winds."""

from datetime import UTC, datetime

import pytest

from cyclone_tracker.storms import parse_storms

HEADER = "SID,SEASON,BASIN,SUBBASIN,NAME,ISO_TIME,LAT,LON,TRACK_TYPE,USA_WIND\n"
UNITS = " ,Year, , , , ,degrees_north,degrees_east, ,kts\n"


@pytest.fixture
def parse(tmp_path):
    def parse(*rows):
        path = tmp_path / "synthetic.csv"
        path.write_text(HEADER + UNITS + "".join(row + "\n" for row in rows))
        return parse_storms(path)

    return parse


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


def test_blank_wind_is_none_not_zero(parse):
    [storm] = parse("SYNTH-A,2000,NI,BB,ALPHA,2000-01-01 00:00:00,10.0,85.5,main, ")
    assert storm.points[0].wind is None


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
