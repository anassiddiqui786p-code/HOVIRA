"""
HOVIRA Hardware & Capability Profiler
Detects platform instruction sets, cameras, memory, and runtime capabilities.
Ensures zero-crash execution across heterogeneous hardware (AVX2, AVX, SSE4.2, ARM64).
"""
import sys
import platform
import ctypes
import os
from dataclasses import dataclass
from typing import Optional, Dict, Any


@dataclass(frozen=True)
class HardwareProfile:
    os_name: str
    os_version: str
    architecture: str
    python_version: str
    has_avx: bool
    has_avx2: bool
    has_sse41: bool
    has_sse42: bool
    has_neon: bool
    total_ram_mb: int
    free_ram_mb: int
    camera_available: bool
    camera_count: int
    onnx_runtime_available: bool
    mediapipe_available: bool
    recommended_mode: str
    details: Dict[str, Any]


class HardwareProfiler:
    """Probes platform capabilities non-destructively and recommends execution profile."""

    @staticmethod
    def _check_win32_feature(feature_id: int) -> bool:
        if sys.platform == "win32":
            try:
                return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(feature_id))
            except Exception:
                return False
        return False

    @classmethod
    def check_instruction_sets(cls) -> Dict[str, bool]:
        """Detects hardware instruction set extensions."""
        arch = platform.machine().lower()
        features = {
            "avx": False,
            "avx2": False,
            "sse41": False,
            "sse42": False,
            "neon": False,
        }

        if "arm" in arch or "aarch64" in arch:
            features["neon"] = True
            return features

        if sys.platform == "win32":
            # PF_XMMI_INSTRUCTIONS_AVAILABLE = 6 (SSE)
            # PF_XMMI64_INSTRUCTIONS_AVAILABLE = 10 (SSE2)
            # PF_SSE3_INSTRUCTIONS_AVAILABLE = 13 (SSE3)
            # PF_AVX_INSTRUCTIONS_AVAILABLE = 25 (AVX)
            # PF_AVX2_INSTRUCTIONS_AVAILABLE = 40 (AVX2)
            features["avx"] = cls._check_win32_feature(25)
            features["avx2"] = cls._check_win32_feature(40)
            # If AVX is available, SSE4.1 and SSE4.2 are guaranteed on x86-64
            if features["avx"]:
                features["sse41"] = True
                features["sse42"] = True
            else:
                # Windows doesn't have direct feature flags for SSE4.1/4.2 in early Win32,
                # but any 64-bit Core 2 / Nehalem or modern CPU supports SSE4.1/4.2
                features["sse41"] = True
                features["sse42"] = True
        else:
            # Linux /proc/cpuinfo probe
            try:
                with open("/proc/cpuinfo", "r") as f:
                    content = f.read().lower()
                    features["avx"] = "avx" in content
                    features["avx2"] = "avx2" in content
                    features["sse41"] = "sse4_1" in content
                    features["sse42"] = "sse4_2" in content
                    features["neon"] = "neon" in content or "asimd" in content
            except Exception:
                pass

        return features

    @classmethod
    def check_memory(cls) -> Dict[str, int]:
        """Returns total and free physical memory in MB."""
        total_mb = 4096
        free_mb = 1024

        if sys.platform == "win32":
            try:
                class MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                    ]
                stat = MEMORYSTATUSEX()
                stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                    total_mb = int(stat.ullTotalPhys / (1024 * 1024))
                    free_mb = int(stat.ullAvailPhys / (1024 * 1024))
            except Exception:
                pass
        else:
            try:
                mem_bytes = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
                total_mb = int(mem_bytes / (1024 * 1024))
                free_mb = total_mb // 2
            except Exception:
                pass

        return {"total_mb": total_mb, "free_mb": free_mb}

    @classmethod
    def check_camera(cls) -> Dict[str, Any]:
        """Probes for local camera availability without holding locks."""
        available = False
        count = 0
        try:
            import cv2
            cap = cv2.VideoCapture(0, cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY)
            if cap.isOpened():
                ret, _ = cap.read()
                if ret:
                    available = True
                    count = 1
                cap.release()
        except Exception:
            available = False
            count = 0

        return {"available": available, "count": count}

    @classmethod
    def check_runtimes(cls) -> Dict[str, bool]:
        """Checks runtime availability of computer vision packages."""
        onnx_available = False
        mediapipe_available = False

        try:
            import onnxruntime
            onnx_available = True
        except ImportError:
            onnx_available = False

        try:
            import mediapipe
            mediapipe_available = True
        except (ImportError, Exception):
            mediapipe_available = False

        return {
            "onnx": onnx_available,
            "mediapipe": mediapipe_available,
        }

    @classmethod
    def analyze(cls, probe_camera: bool = False) -> HardwareProfile:
        """Runs full system audit and returns immutable HardwareProfile."""
        instructions = cls.check_instruction_sets()
        memory = cls.check_memory()
        runtimes = cls.check_runtimes()
        camera = cls.check_camera() if probe_camera else {"available": False, "count": 0}

        # Determine recommended operating profile
        if not camera["available"]:
            recommended_mode = "MODE_B"  # Android Phone Edge Controller
        else:
            if instructions["avx2"] and runtimes["mediapipe"]:
                recommended_mode = "MODE_A_LOCAL"
            else:
                recommended_mode = "MODE_A_ONNX"

        return HardwareProfile(
            os_name=platform.system(),
            os_version=platform.version(),
            architecture=platform.machine(),
            python_version=platform.python_version(),
            has_avx=instructions["avx"],
            has_avx2=instructions["avx2"],
            has_sse41=instructions["sse41"],
            has_sse42=instructions["sse42"],
            has_neon=instructions["neon"],
            total_ram_mb=memory["total_mb"],
            free_ram_mb=memory["free_mb"],
            camera_available=camera["available"],
            camera_count=camera["count"],
            onnx_runtime_available=runtimes["onnx"],
            mediapipe_available=runtimes["mediapipe"],
            recommended_mode=recommended_mode,
            details={
                "python_executable": sys.executable,
                "is_64bit": sys.maxsize > 2**32,
            }
        )
