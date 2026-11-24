"""
HOVIRA Desktop Application Launcher
Launches the Hovira GUI Dashboard and Receiver Engine.
"""
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from hovira.desktop.ui.dashboard import HoviraDashboard

if __name__ == "__main__":
    print("Starting HOVIRA Desktop Dashboard...")
    app = HoviraDashboard()
    app.run()
