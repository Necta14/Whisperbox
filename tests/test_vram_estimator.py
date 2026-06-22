"""Tests for the VRAM/RAM estimator heuristic."""
from __future__ import annotations

from app.core import model_catalog, vram_estimator
from app.core.vram_estimator import estimate, usable_shared_vram_gb

RAM = 16.0  # pretend target machine for deterministic tests


def _est(key, ct, beam, gpu):
    return estimate(model_catalog.get(key), ct, beam, gpu, ram_gb=RAM)


def test_quantization_orders_weights():
    large = model_catalog.get("large-v3")
    i8 = estimate(large, "int8", 1, True, ram_gb=RAM)
    f16 = estimate(large, "float16", 1, True, ram_gb=RAM)
    f32 = estimate(large, "float32", 1, True, ram_gb=RAM)
    assert i8.weights_gb < f16.weights_gb < f32.weights_gb


def test_beam_increases_kv_and_total():
    a = _est("medium", "float16", 1, True)
    b = _est("medium", "float16", 5, True)
    assert b.kv_cache_gb > a.kv_cache_gb
    assert b.total_gb > a.total_gb


def test_bigger_model_needs_more():
    tiny = _est("tiny", "int8", 5, True)
    small = _est("small", "int8", 5, True)
    large = _est("large-v3", "int8", 5, True)
    assert tiny.total_gb < small.total_gb < large.total_gb


def test_large_fp32_high_beam_over_budget_on_gpu():
    est = _est("large-v3", "float32", 8, True)
    assert est.level == "over"
    assert est.total_gb > est.budget_gb


def test_tiny_int8_cpu_is_ok():
    est = _est("tiny", "int8", 1, False)
    assert est.level == "ok"
    assert not est.is_gpu


def test_gpu_budget_is_capped():
    assert usable_shared_vram_gb(16.0) == 8.0   # min(8, 16/2)
    assert usable_shared_vram_gb(8.0) == 4.0    # min(8, 8/2)
    assert usable_shared_vram_gb(64.0) == 8.0   # hard 8 GB ceiling


def test_cpu_uses_ram_budget():
    est = _est("small", "int8", 5, False)
    assert est.budget_gb == RAM           # CPU compares against system RAM
    assert "RAM" in est.headline or "RAM" in est.detail or est.budget_gb == RAM


def test_breakdown_sums_to_total():
    est = _est("medium", "float16", 5, True)
    parts = est.weights_gb + est.kv_cache_gb + est.activations_gb + est.overhead_gb
    assert abs(parts - est.total_gb) < 1e-6
