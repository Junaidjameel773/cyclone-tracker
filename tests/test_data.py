"""Cache tests served from local file:// URLs; they contain headers only, no storm data."""

import os

import pytest

from cyclone_tracker.data import fetch_ibtracs


@pytest.fixture
def source(tmp_path, monkeypatch):
    source = tmp_path / "source.csv"
    source.write_text("SID,SEASON\n")
    monkeypatch.setenv("IBTRACS_URL", source.as_uri())
    monkeypatch.setenv("CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("CACHE_MAX_AGE_DAYS", "7")
    return source


def test_downloads_then_reuses_fresh_cache(source):
    path = fetch_ibtracs()
    source.write_text("SID,SEASON,BASIN\n")
    assert fetch_ibtracs() == path
    assert path.read_text() == "SID,SEASON\n"


def test_refreshes_stale_cache(source):
    path = fetch_ibtracs()
    source.write_text("SID,SEASON,BASIN\n")
    os.utime(path, (0, 0))
    assert fetch_ibtracs().read_text() == "SID,SEASON,BASIN\n"


def test_invalid_download_keeps_old_cache(source):
    path = fetch_ibtracs()
    source.write_text("<html>error</html>")
    os.utime(path, (0, 0))
    with pytest.raises(ValueError, match="Not an IBTrACS CSV"):
        fetch_ibtracs()
    assert path.read_text() == "SID,SEASON\n"
    assert list(path.parent.iterdir()) == [path]
