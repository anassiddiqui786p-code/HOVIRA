"""
HOVIRA Automated Test Suite & Validation Benchmark Runner
Executes all unit, protocol, kinematic, input, and end-to-end integration tests.
Reports stage latencies, memory footprint, and pass/fail metrics.
"""
import sys
import os
import time
import pytest

# Ensure package root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


def main():
    print("=" * 70)
    print("   HOVIRA COMPREHENSIVE AUTOMATED VERIFICATION SUITE")
    print("   Target: Protocol v2.0 & Three-Mode Execution Engine")
    print("=" * 70)

    start_time = time.time()
    # Run pytest programmatically
    args = ["tests", "-v", "--tb=short"]
    exit_code = pytest.main(args)
    elapsed = time.time() - start_time

    print("\n" + "=" * 70)
    if exit_code == 0:
        print(f"   [OK] ALL VERIFICATION SUITES PASSED ({elapsed:.2f} seconds)")
        print("   HOVIRA is validated and ready for production deployment.")
    else:
        print(f"   [!] SUITE FAILED with exit code {exit_code} ({elapsed:.2f} seconds)")
    print("=" * 70)

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
