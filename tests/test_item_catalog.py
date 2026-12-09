import runpy
import sys
from pathlib import Path

import pytest
import requests

import storage.db as db
from ingest.item_catalog import format_item_catalog

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "fetch_item_catalog.py"
VERSIONS_URL = "https://ddragon.leagueoflegends.com/api/versions.json"


def item(name, total_gold, tags, maps, depth=None, into=()):
    entry = {
        "name": name,
        "gold": {"base": 300, "purchasable": True, "total": total_gold, "sell": 200},
        "tags": list(tags),
        "maps": maps,
    }
    if depth is not None:
        entry["depth"] = depth
    if into:
        entry["into"] = list(into)
    return entry


RIFT = {"11": True, "12": True, "30": False}
ARENA_ONLY = {"11": False, "12": False, "30": True}


def item_json(version, items):
    return {"type": "item", "version": version, "data": items}


NEWEST_ITEMS = item_json(
    "16.23.1",
    {
        "3031": item(
            "Infinity Edge", 3500, ["CriticalStrike", "Damage"], RIFT, depth=2
        ),
        "3006": item(
            "Berserker's Greaves",
            1100,
            ["AttackSpeed", "Boots"],
            RIFT,
            depth=2,
            into=["3172"],
        ),
        "1038": item(
            "B. F. Sword", 1300, ["Damage"], RIFT, into=["3031", "3072", "3026"]
        ),
        "443054": item("Darksteel Talons", 3000, ["Damage"], ARENA_ONLY, depth=3),
    },
)


def test_the_catalog_keeps_summoners_rift_items_with_their_build_path():
    rows = {row["item_id"]: row for row in format_item_catalog(NEWEST_ITEMS)}

    assert set(rows) == {3031, 3006, 1038}
    assert rows[3031] == {
        "item_id": 3031,
        "name": "Infinity Edge",
        "total_gold": 3500,
        "tags": '["CriticalStrike", "Damage"]',
        "builds_into_count": 0,
        "depth": 2,
        "version": "16.23.1",
    }
    assert rows[1038]["builds_into_count"] == 3
    assert rows[1038]["depth"] is None


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def serve_data_dragon(monkeypatch, versions, items_by_version):
    requested_urls = []

    def fake_get(url, timeout):
        requested_urls.append(url)
        if url == VERSIONS_URL:
            return FakeResponse(versions)
        for version, items in items_by_version.items():
            if (
                url
                == f"https://ddragon.leagueoflegends.com/cdn/{version}/data/en_US/item.json"
            ):
                return FakeResponse(items)
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(requests, "get", fake_get)
    return requested_urls


def run_script(monkeypatch, db_path):
    monkeypatch.setattr(sys, "argv", ["fetch_item_catalog.py", db_path])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT_PATH), run_name="__main__")
    return int(exit_info.value.code or 0)


def stored_catalog(db_path):
    db.open_connection(db_path)
    catalog = db.get_item_catalog()
    db.close_connection()
    return catalog


def test_the_script_stores_the_newest_versions_rift_items(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test.db")
    older_items = item_json(
        "16.22.1", {"3031": item("Infinity Edge", 3400, ["Damage"], RIFT, depth=3)}
    )
    serve_data_dragon(
        monkeypatch,
        ["16.23.1", "16.22.1"],
        {"16.23.1": NEWEST_ITEMS, "16.22.1": older_items},
    )

    exit_code = run_script(monkeypatch, db_path)
    catalog = stored_catalog(db_path)

    assert exit_code == 0
    assert set(catalog) == {3031, 3006, 1038}
    assert catalog[3031]["total_gold"] == 3500
    assert catalog[3031]["tags"] == ["CriticalStrike", "Damage"]
    assert catalog[3006]["builds_into_count"] == 1


def test_running_the_script_again_replaces_the_catalog(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test.db")
    serve_data_dragon(monkeypatch, ["16.23.1"], {"16.23.1": NEWEST_ITEMS})
    run_script(monkeypatch, db_path)
    smaller_items = item_json(
        "16.24.1", {"3031": item("Infinity Edge", 3600, ["Damage"], RIFT, depth=2)}
    )
    serve_data_dragon(monkeypatch, ["16.24.1", "16.23.1"], {"16.24.1": smaller_items})

    run_script(monkeypatch, db_path)
    catalog = stored_catalog(db_path)

    assert list(catalog) == [3031]
    assert catalog[3031]["total_gold"] == 3600
    assert catalog[3031]["version"] == "16.24.1"
