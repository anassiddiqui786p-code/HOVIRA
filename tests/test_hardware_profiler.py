"""
Tests for HOVIRA Hardware Profiler (Phase 0)
"""
import pytest
from hovira.core.utils.hardware_profiler import HardwareProfiler, HardwareProfile


def test_hardware_profiler_returns_profile():
    profile = HardwareProfiler.analyze(probe_camera=False)
    assert isinstance(profile, HardwareProfile)
    assert profile.os_name != ""
    assert profile.architecture != ""
    assert profile.python_version != ""
    assert profile.total_ram_mb > 0
    assert profile.recommended_mode in ["MODE_B", "MODE_A_LOCAL", "MODE_A_ONNX"]


def test_instruction_set_detection():
    features = HardwareProfiler.check_instruction_sets()
    assert isinstance(features, dict)
    assert "avx" in features
    assert "avx2" in features
    assert "sse41" in features
    assert "sse42" in features
    assert isinstance(features["avx"], bool)


def test_memory_detection():
    mem = HardwareProfiler.check_memory()
    assert "total_mb" in mem
    assert "free_mb" in mem
    assert mem["total_mb"] >= 512
    assert mem["free_mb"] >= 0


def test_runtime_detection():
    runtimes = HardwareProfiler.check_runtimes()
    assert "onnx" in runtimes
    assert "mediapipe" in runtimes
    assert isinstance(runtimes["onnx"], bool)
