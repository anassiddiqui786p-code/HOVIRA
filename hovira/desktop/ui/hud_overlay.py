"""
HOVIRA Floating Desktop HUD Overlay
Translucent sub-pixel cursor and gesture indicator rendered on the Windows desktop.
"""
import tkinter as tk
from typing import Optional


class HoviraHudOverlay:
    """Floating transparent HUD indicator on the desktop."""

    def __init__(self, master: Optional[tk.Tk] = None):
        self.window = tk.Toplevel(master) if master else tk.Tk()
        self.window.title("HOVIRA HUD")
        self.window.overrideredirect(True)  # Frameless
        self.window.attributes("-topmost", True)
        self.window.attributes("-alpha", 0.75)  # Translucent
        self.window.geometry("180x48+20+20")  # Top-left corner
        self.window.configure(bg="#0B0F17")

        self.label = tk.Label(
            self.window,
            text="HOVIRA: READY",
            font=("Segoe UI", 9, "bold"),
            fg="#38BDF8",
            bg="#0B0F17",
            padx=8,
            pady=4,
        )
        self.label.pack(expand=True, fill=tk.BOTH)

    def update_status(self, gesture_name: str, is_locked: bool):
        color = "#10B981" if not is_locked else "#F59E0B"
        text = f"HOVIRA: {gesture_name}" + (" [LOCKED]" if is_locked else "")
        try:
            self.label.config(text=text, fg=color)
        except Exception:
            pass

    def close(self):
        try:
            self.window.destroy()
        except Exception:
            pass
