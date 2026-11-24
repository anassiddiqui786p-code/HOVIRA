"""
HOVIRA Windows Standalone Binary Build Script
Builds self-contained HOVIRA executable using PyInstaller.
"""
import sys
import os
import subprocess
import shutil


def build():
    print("=" * 65)
    print("   HOVIRA Standalone Executable Packaging Tool")
    print("=" * 65)

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    main_script = os.path.join(base_dir, "hovira", "desktop", "main.py")
    dist_dir = os.path.join(base_dir, "dist")
    build_dir = os.path.join(base_dir, "build")

    # Check for PyInstaller
    try:
        import PyInstaller
        has_pyinstaller = True
    except ImportError:
        has_pyinstaller = False

    if has_pyinstaller:
        print("[*] Building standalone binary with PyInstaller...")
        cmd = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--onedir",
            "--windowed",
            "--name", "HOVIRA",
            f"--add-data={os.path.join(base_dir, 'hovira')};hovira",
            main_script,
        ]
        result = subprocess.run(cmd, cwd=base_dir)
        if result.returncode == 0:
            print(f"[OK] Standalone distribution created in: {dist_dir}")
        else:
            print("[!] PyInstaller build encountered errors.")
    else:
        print("[*] PyInstaller not installed in current environment.")
        print("[*] Generating portable Windows launcher script 'run_hovira.bat'...")

        bat_path = os.path.join(base_dir, "run_hovira.bat")
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write("@echo off\n")
            f.write("title HOVIRA - Control Beyond Touch\n")
            f.write(f'"{sys.executable}" "%~dp0hovira\\desktop\\main.py"\n')
            f.write("pause\n")

        print(f"[OK] Created portable launcher: {bat_path}")

    print("=" * 65)


if __name__ == "__main__":
    build()
