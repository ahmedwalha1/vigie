"""Département cache: one failing source does not stop the others; missing steps are found for a retry."""

import pytest

from cell.layers import cache


def test_failing_step_does_not_stop_the_others(monkeypatch):
    done = []

    def step(dept, s, force, log):
        if s == "dem":
            raise OSError("NAS unreachable")
        done.append(s)

    monkeypatch.setattr(cache, "_build_step", step)
    with pytest.raises(RuntimeError, match="dem"):
        cache.build_dept_cache("84", log=lambda m: None)
    assert done == ["fuel", "osm", "graph", "wui"]


def test_missing_steps_lists_what_has_no_output(tmp_path):
    (tmp_path / "84" / "osm").mkdir(parents=True)
    (tmp_path / "84" / "osm" / "roads.gpkg").write_bytes(b"")
    assert cache.missing_steps("84", tmp_path) == ["dem", "fuel", "graph", "wui"]
