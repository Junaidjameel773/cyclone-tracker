"""Landfall tests. The short tracks are SYNTHETIC lines over real country boundaries."""

from pathlib import Path

import pytest

from cyclone_tracker.landfall import landfall_countries
from cyclone_tracker.storms import parse_storms

# (longitude, latitude)
BAY_OF_BENGAL = (88.0, 15.0)
ARABIAN_SEA = (68.0, 15.0)
CENTRAL_INDIA = (78.0, 17.0)
WEST_OF_SRI_LANKA = (79.0, 7.5)
EAST_OF_SRI_LANKA = (83.0, 7.5)


@pytest.mark.parametrize(
    ("track", "expected"),
    [
        ([], []),
        ([BAY_OF_BENGAL], []),
        ([BAY_OF_BENGAL, (89.0, 18.0)], []),
        ([BAY_OF_BENGAL, CENTRAL_INDIA], ["India"]),
        # Leaving land is not landfall, whether or not the storm formed there.
        ([CENTRAL_INDIA, BAY_OF_BENGAL], []),
        # Sri Lanka lies between two points that are both at sea.
        ([EAST_OF_SRI_LANKA, WEST_OF_SRI_LANKA], ["Sri Lanka"]),
        ([EAST_OF_SRI_LANKA, WEST_OF_SRI_LANKA, CENTRAL_INDIA], ["Sri Lanka", "India"]),
        # A second landfall in the same country is listed once.
        ([BAY_OF_BENGAL, CENTRAL_INDIA, ARABIAN_SEA, CENTRAL_INDIA], ["India"]),
        # From India into Bangladesh, and from India into Nepal, over land borders.
        ([(88.0, 24.0), (89.5, 24.0)], []),
        ([BAY_OF_BENGAL, (84.0, 21.0), (84.0, 28.0)], ["India"]),
    ],
)
def test_landfall_countries(track, expected):
    assert landfall_countries(track) == expected


def test_real_excerpt():
    storms = parse_storms(Path(__file__).parent / "fixtures" / "ibtracs_excerpt.csv")
    landfalls = {s.name: landfall_countries((p.lon, p.lat) for p in s.points) for s in storms}
    # Fani later reached Bangladesh, but over land from India.
    assert landfalls == {"UNNAMED": ["Bangladesh"], "FANI": ["India"], "TEJ": ["Yemen"]}
