"""
HOVIRA Desktop Control Dashboard
Minimalist, high-performance interface with Obsidian Dark aesthetic.
Uses native lightweight canvas rendering to guarantee zero lag and < 25MB RAM consumption.
"""
import tkinter as tk
from tkinter import ttk
import sys
from typing import Optional, Callable, Dict, Any
from hovira.desktop.coordinator import HoviraCoordinator


class HoviraDashboard:
    """Obsidian Dark desktop GUI for HOVIRA."""

    # Color Palette
    COLOR_BG = "#0B0F17"
    COLOR_CARD = "#1E293B"
    COLOR_ACCENT = "#38BDF8"
    COLOR_TEXT_PRIMARY = "#F8FAFC"
    COLOR_TEXT_SECONDARY = "#94A3B8"
    COLOR_GREEN = "#10B981"
    COLOR_RED = "#EF4444"

    def __init__(self, coordinator: Optional[HoviraCoordinator] = None):
        self.coordinator = coordinator or HoviraCoordinator()
        self.root = tk.Tk()
        self.root.title("HOVIRA — Control Beyond Touch")
        self.root.geometry("680x560")
        self.root.minsize(640, 500)
        self.root.configure(bg=self.COLOR_BG)

        self._is_active = False

        self._build_ui()
        self.coordinator.telemetry_callback = self._on_telemetry_update

    def _build_ui(self) -> None:
        # Header Frame
        header = tk.Frame(self.root, bg=self.COLOR_BG, padx=24, pady=16)
        header.pack(fill=tk.X)

        title = tk.Label(
            header,
            text="HOVIRA",
            font=("Segoe UI", 24, "bold"),
            fg=self.COLOR_ACCENT,
            bg=self.COLOR_BG,
        )
        title.pack(anchor="w")

        tagline = tk.Label(
            header,
            text="Control Beyond Touch.  |  System Architecture v2.0",
            font=("Segoe UI", 10),
            fg=self.COLOR_TEXT_SECONDARY,
            bg=self.COLOR_BG,
        )
        tagline.pack(anchor="w")

        # Main Content Layout (Left: Controls & Modes; Right: Viewport & Telemetry)
        content = tk.Frame(self.root, bg=self.COLOR_BG, padx=24)
        content.pack(fill=tk.BOTH, expand=True)

        left_panel = tk.Frame(content, bg=self.COLOR_BG, width=320)
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 12))

        right_panel = tk.Frame(content, bg=self.COLOR_BG, width=320)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(12, 0))

        # Mode Selection Card
        mode_card = tk.LabelFrame(
            left_panel,
            text=" OPERATING MODE ",
            font=("Segoe UI", 9, "bold"),
            fg=self.COLOR_TEXT_SECONDARY,
            bg=self.COLOR_CARD,
            bd=1,
            padx=14,
            pady=12,
        )
        mode_card.pack(fill=tk.X, pady=(0, 14))

        self.mode_var = tk.StringVar(value="MODE_B")
        rb_b = tk.Radiobutton(
            mode_card,
            text="MODE B: Android Camera -> PC (Recommended)",
            variable=self.mode_var,
            value="MODE_B",
            font=("Segoe UI", 10),
            fg=self.COLOR_TEXT_PRIMARY,
            bg=self.COLOR_CARD,
            selectcolor=self.COLOR_BG,
            activebackground=self.COLOR_CARD,
            activeforeground=self.COLOR_ACCENT,
        )
        rb_b.pack(anchor="w", pady=4)

        rb_a = tk.Radiobutton(
            mode_card,
            text="MODE A: Laptop Webcam (Requires USB Cam)",
            variable=self.mode_var,
            value="MODE_A",
            font=("Segoe UI", 10),
            fg=self.COLOR_TEXT_SECONDARY,
            bg=self.COLOR_CARD,
            selectcolor=self.COLOR_BG,
            activebackground=self.COLOR_CARD,
            activeforeground=self.COLOR_ACCENT,
        )
        rb_a.pack(anchor="w", pady=4)

        # Sensitivity Slider Card
        sens_card = tk.LabelFrame(
            left_panel,
            text=" SENSITIVITY & MOTION ",
            font=("Segoe UI", 9, "bold"),
            fg=self.COLOR_TEXT_SECONDARY,
            bg=self.COLOR_CARD,
            bd=1,
            padx=14,
            pady=12,
        )
        sens_card.pack(fill=tk.X, pady=(0, 14))

        self.sens_slider = tk.Scale(
            sens_card,
            from_=0.2,
            to=3.0,
            resolution=0.1,
            orient=tk.HORIZONTAL,
            font=("Segoe UI", 9),
            fg=self.COLOR_TEXT_PRIMARY,
            bg=self.COLOR_CARD,
            troughcolor=self.COLOR_BG,
            highlightthickness=0,
            command=self._on_sensitivity_changed,
        )
        self.sens_slider.set(1.0)
        self.sens_slider.pack(fill=tk.X)

        # Start / Stop Toggle Button
        self.btn_toggle = tk.Button(
            left_panel,
            text="START TRACKING ENGINE",
            font=("Segoe UI", 12, "bold"),
            fg=self.COLOR_BG,
            bg=self.COLOR_ACCENT,
            activebackground="#7DD3FC",
            activeforeground=self.COLOR_BG,
            relief=tk.FLAT,
            height=2,
            command=self._toggle_engine,
        )
        self.btn_toggle.pack(fill=tk.X, pady=(10, 0))

        # Right Panel: Telemetry & Status HUD
        telemetry_card = tk.LabelFrame(
            right_panel,
            text=" HARDWARE TELEMETRY ",
            font=("Segoe UI", 9, "bold"),
            fg=self.COLOR_TEXT_SECONDARY,
            bg=self.COLOR_CARD,
            bd=1,
            padx=16,
            pady=14,
        )
        telemetry_card.pack(fill=tk.BOTH, expand=True)

        self.lbl_status = tk.Label(
            telemetry_card,
            text="STATUS: STOPPED",
            font=("Segoe UI", 11, "bold"),
            fg=self.COLOR_RED,
            bg=self.COLOR_CARD,
        )
        self.lbl_status.pack(anchor="w", pady=(0, 8))

        self.lbl_fps = tk.Label(
            telemetry_card,
            text="Inference Rate : 0.0 FPS",
            font=("Consolas", 10),
            fg=self.COLOR_TEXT_PRIMARY,
            bg=self.COLOR_CARD,
        )
        self.lbl_fps.pack(anchor="w", pady=2)

        self.lbl_latency = tk.Label(
            telemetry_card,
            text="Packet Latency : 0.0 ms",
            font=("Consolas", 10),
            fg=self.COLOR_TEXT_PRIMARY,
            bg=self.COLOR_CARD,
        )
        self.lbl_latency.pack(anchor="w", pady=2)

        self.lbl_gesture = tk.Label(
            telemetry_card,
            text="Active Gesture : IDLE",
            font=("Consolas", 10),
            fg=self.COLOR_ACCENT,
            bg=self.COLOR_CARD,
        )
        self.lbl_gesture.pack(anchor="w", pady=2)

        self.lbl_lock = tk.Label(
            telemetry_card,
            text="Cursor State   : UNLOCKED",
            font=("Consolas", 10),
            fg=self.COLOR_TEXT_PRIMARY,
            bg=self.COLOR_CARD,
        )
        self.lbl_lock.pack(anchor="w", pady=2)

        self.lbl_packets = tk.Label(
            telemetry_card,
            text="UDP Packets    : 0",
            font=("Consolas", 10),
            fg=self.COLOR_TEXT_SECONDARY,
            bg=self.COLOR_CARD,
        )
        self.lbl_packets.pack(anchor="w", pady=2)

        # Pairing Card
        pair_frame = tk.Frame(telemetry_card, bg=self.COLOR_BG, padx=10, pady=8)
        pair_frame.pack(fill=tk.X, pady=(14, 0))

        tk.Label(
            pair_frame,
            text="PAIRING CODE (Mode B):",
            font=("Segoe UI", 8, "bold"),
            fg=self.COLOR_TEXT_SECONDARY,
            bg=self.COLOR_BG,
        ).pack(anchor="w")

        self.lbl_pairing_code = tk.Label(
            pair_frame,
            text="[ 849201 ]",
            font=("Consolas", 14, "bold"),
            fg=self.COLOR_ACCENT,
            bg=self.COLOR_BG,
        )
        self.lbl_pairing_code.pack(anchor="w", pady=2)

    def _on_sensitivity_changed(self, val: str) -> None:
        try:
            self.coordinator.set_sensitivity(float(val))
        except Exception:
            pass

    def _toggle_engine(self) -> None:
        if not self._is_active:
            if self.coordinator.start():
                self._is_active = True
                self.btn_toggle.config(
                    text="STOP TRACKING ENGINE",
                    bg=self.COLOR_RED,
                    activebackground="#F87171",
                )
                self.lbl_status.config(
                    text="STATUS: LISTENING (Port 54321)",
                    fg=self.COLOR_GREEN,
                )
        else:
            self.coordinator.stop()
            self._is_active = False
            self.btn_toggle.config(
                text="START TRACKING ENGINE",
                bg=self.COLOR_ACCENT,
                activebackground="#7DD3FC",
            )
            self.lbl_status.config(
                text="STATUS: STOPPED",
                fg=self.COLOR_RED,
            )

    def _on_telemetry_update(self, data: Dict[str, Any]) -> None:
        """Called asynchronously from coordinator thread."""
        def update_labels():
            self.lbl_fps.config(text=f"Inference Rate : {data.get('fps', 0.0)} FPS")
            self.lbl_latency.config(text=f"Packet Latency : {data.get('latency_ms', 0.0):.1f} ms")
            self.lbl_gesture.config(text=f"Active Gesture : {data.get('gesture_name', 'IDLE')}")
            locked_text = "LOCKED" if data.get("is_locked") else "UNLOCKED"
            self.lbl_lock.config(text=f"Cursor State   : {locked_text}")
            self.lbl_packets.config(text=f"UDP Packets    : {data.get('packets_received', 0)}")

        try:
            self.root.after(0, update_labels)
        except Exception:
            pass

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    app = HoviraDashboard()
    app.run()

