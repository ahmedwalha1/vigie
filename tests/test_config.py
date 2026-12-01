"""Unit tests for configuration loader and CLI show-config (T-1, FR-60, NFR-12)."""

from pathlib import Path

from click.testing import CliRunner

from cell.cli import cli
from cell.config import (
    AppConfig,
    compute_config_hash,
    load_config,
)


def test_default_config_thresholds():
    """Verify that default thresholds strictly match documented values (A-4..A-8, A-14..A-16)."""
    cfg = AppConfig()

    # A-4 Severity
    assert cfg.thresholds.severity.critical_eta_min == 60.0
    assert cfg.thresholds.severity.high_eta_min == 180.0
    assert cfg.thresholds.severity.medium_eta_min == 360.0
    assert cfg.thresholds.severity.evac_high_window_min == 30.0

    # A-6 Evacuation times
    assert cfg.thresholds.evacuation_times_min.school == 45.0
    assert cfg.thresholds.evacuation_times_min.care_home == 180.0
    assert cfg.thresholds.evacuation_times_min.hospital == 240.0
    assert cfg.thresholds.evacuation_times_min.lodging == 90.0
    assert cfg.thresholds.evacuation_times_min.other_erp == 60.0

    # A-7 WUI buffers
    assert cfg.thresholds.wui.buffer_inner_m == 50.0
    assert cfg.thresholds.wui.buffer_outer_m == 100.0

    # A-8 Weather events
    assert cfg.thresholds.weather.wind_shift_angle_deg == 45.0
    assert cfg.thresholds.weather.wind_shift_window_hours == 3.0
    assert cfg.thresholds.weather.gust_peak_kmh == 50.0

    # A-14 Grid and CRS
    assert cfg.thresholds.grid.resolution_m == 25.0
    assert cfg.thresholds.grid.working_crs == "EPSG:2154"
    assert cfg.thresholds.grid.display_crs == "EPSG:4326"

    # A-15 Spread & ROS
    assert cfg.thresholds.spread.resample_spacing_m == 100.0
    assert cfg.thresholds.spread.head_ros_percentile == 95.0
    assert cfg.thresholds.spread.active_perimeter_ratio == 0.5

    # A-16 Doctrine
    assert cfg.thresholds.doctrine.max_queries == 8
    assert cfg.thresholds.doctrine.top_k == 3


def test_load_config_yaml():
    """Verify loading from the root config.yaml."""
    cfg = load_config(Path("config.yaml"))
    assert cfg.rag.enabled is True
    assert cfg.llm.provider == "ollama"
    assert cfg.llm.model == "gemma4:e4b"
    assert "pin" in cfg.paths.vegetation
    assert cfg.paths.vegetation["pin"].kind == "forest"
    assert cfg.thresholds.severity.critical_eta_min == 60.0


def test_config_hash_deterministic():
    """Verify config hash is deterministic and sensitive to threshold modifications (NFR-4, FR-60)."""
    cfg1 = load_config(Path("config.yaml"))
    cfg2 = load_config(Path("config.yaml"))
    hash1 = compute_config_hash(cfg1)
    hash2 = compute_config_hash(cfg2)
    assert hash1 == hash2
    assert len(hash1) == 64

    # Modify a threshold
    cfg_modified = cfg1.model_copy(deep=True)
    cfg_modified.thresholds.severity.critical_eta_min = 45.0
    hash_modified = compute_config_hash(cfg_modified)
    assert hash_modified != hash1

    # Switching the LLM or RAG must not invalidate layer/situation caches
    cfg_llm = cfg1.model_copy(deep=True)
    cfg_llm.llm.model = "other-model"
    cfg_llm.rag.rerank = not cfg_llm.rag.rerank
    assert compute_config_hash(cfg_llm) == hash1


def test_cli_show_config():
    """Verify CLI show-config outputs configuration and hash."""
    runner = CliRunner()
    result = runner.invoke(cli, ["show-config"])
    assert result.exit_code == 0
    assert "Effective Configuration" in result.output
    assert "Config Hash (SHA-256):" in result.output

    # JSON mode
    result_json = runner.invoke(cli, ["show-config", "--as-json"])
    assert result_json.exit_code == 0
    assert '"config_hash"' in result_json.output
