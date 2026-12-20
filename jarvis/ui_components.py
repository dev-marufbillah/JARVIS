from __future__ import annotations

import math
import random
import tkinter as tk


class HolographicVisualizer(tk.Canvas):
    """Lightweight, state-driven neural portrait drawn with native Tk primitives."""

    PALETTE = {
        "IDLE": ("#59c9ff", "#5b72d8"),
        "LISTENING": ("#34f2de", "#36a8ff"),
        "THINKING": ("#a58cff", "#4b8aff"),
        "SPEAKING": ("#35e9ff", "#6f8dff"),
        "EXECUTING": ("#54c8ff", "#43d3ac"),
        "ERROR": ("#ff7186", "#a94e77"),
    }

    def __init__(self, master: tk.Misc, **kwargs: object) -> None:
        super().__init__(
            master,
            background="#0b1424",
            highlightthickness=0,
            borderwidth=0,
            **kwargs,
        )
        self.state = "IDLE"
        self.phase = 0.0
        self._nodes: list[tuple[float, float]] = []
        self._edges: list[tuple[int, int]] = []
        self._layout_size = (0, 0)
        self.bind("<Configure>", self._on_resize)
        self._draw()

    def set_state(self, state: str) -> None:
        normalized = state.upper()
        if normalized not in self.PALETTE:
            normalized = "ERROR"
        self.state = normalized
        self._draw()

    def animate(self) -> None:
        self.phase = (self.phase + 0.055) % (math.tau)
        self._draw()

    def _on_resize(self, _event: tk.Event) -> None:
        self._layout_size = (0, 0)
        self._draw()

    def _create_network(self, width: int, height: int) -> None:
        rng = random.Random(37)
        center_x, center_y = width * 0.51, height * 0.39
        radius_x, radius_y = width * 0.23, height * 0.28
        nodes = []
        while len(nodes) < 44:
            x = rng.uniform(-1.0, 1.0)
            y = rng.uniform(-1.0, 1.0)
            if x * x + y * y <= 1:
                nodes.append((center_x + x * radius_x, center_y + y * radius_y))
        edges = []
        for index, (x1, y1) in enumerate(nodes):
            neighbors = sorted(
                (
                    ((x1 - x2) ** 2 + (y1 - y2) ** 2, other)
                    for other, (x2, y2) in enumerate(nodes)
                    if other != index
                )
            )
            edges.extend(
                (index, other)
                for distance, other in neighbors[:3]
                if distance < (width * 0.12) ** 2 and index < other
            )
        self._nodes = nodes
        self._edges = edges
        self._layout_size = (width, height)

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        width = max(self.winfo_width(), 320)
        height = max(self.winfo_height(), 280)
        if (width, height) != self._layout_size:
            self._create_network(width, height)
        color, secondary = self.PALETTE[self.state]
        self.delete("all")
        center_x = width * 0.51
        center_y = height * 0.40
        head_h = min(height * 0.68, width * 0.76)
        head_w = head_h * 0.70
        left, top = center_x - head_w * 0.5, max(14, center_y - head_h * 0.5)
        profile = (
            (0.65, 0.04), (0.47, 0.05), (0.31, 0.12), (0.21, 0.25),
            (0.18, 0.38), (0.10, 0.44), (0.02, 0.47), (0.14, 0.51),
            (0.10, 0.56), (0.17, 0.60), (0.16, 0.70), (0.23, 0.79),
            (0.34, 0.82), (0.37, 0.97), (0.70, 0.97), (0.66, 0.83),
            (0.78, 0.75), (0.88, 0.63), (0.92, 0.47), (0.88, 0.32),
            (0.78, 0.17), (0.65, 0.04),
        )
        outline = [
            coordinate
            for x, y in profile
            for coordinate in (left + x * head_w, top + y * head_h)
        ]
        self.create_oval(
            center_x - head_w * 0.43,
            top - head_h * 0.08,
            center_x + head_w * 0.50,
            top + head_h * 0.89,
            outline="#102f4c",
            width=8,
        )
        self.create_line(*outline, fill="#123d59", width=8, smooth=True, splinesteps=18)
        self.create_line(*outline, fill=color, width=2, smooth=True, splinesteps=18)

        for first, second in self._edges:
            x1, y1 = self._nodes[first]
            x2, y2 = self._nodes[second]
            shimmer = (first * 7 + int(self.phase * 12)) % 5 == 0
            self.create_line(
                x1, y1, x2, y2,
                fill=color if shimmer else "#176482",
                width=1 if not shimmer else 2,
            )
        for index, (x, y) in enumerate(self._nodes):
            glow = (index * 3 + int(self.phase * 10)) % 7 == 0
            radius = 2.4 if glow else 1.5
            self.create_oval(
                x - radius, y - radius, x + radius, y + radius,
                fill=color if glow else "#6ca9ca",
                outline="",
            )

        for index in range(3):
            radius = head_w * (0.62 + index * 0.10)
            vertical = radius * 0.37
            start = (self.phase * 36 + index * 43) % 360
            self.create_arc(
                center_x - radius,
                center_y - vertical,
                center_x + radius,
                center_y + vertical,
                start=start,
                extent=135,
                style="arc",
                outline=secondary if index == 1 else "#164864",
                width=1 if index != 1 else 2,
            )

        baseline = height * 0.87
        self.create_line(width * 0.14, baseline, width * 0.88, baseline, fill="#15304b", width=1)
        for index in range(43):
            x = width * 0.16 + index * width * 0.016
            envelope = math.sin(index / 42 * math.pi) ** 1.5
            if self.state in {"LISTENING", "SPEAKING"}:
                amplitude = (8 + 22 * abs(math.sin(self.phase * 2 + index * 0.38))) * envelope
            elif self.state in {"THINKING", "EXECUTING"}:
                amplitude = (5 + 13 * abs(math.sin(self.phase + index * 0.44))) * envelope
            else:
                amplitude = (2 + 4 * abs(math.sin(self.phase + index * 0.4))) * envelope
            self.create_line(
                x, baseline - amplitude, x, baseline + amplitude,
                fill=color if index % 4 == 0 else "#216183",
                width=2 if index % 4 == 0 else 1,
            )
        self.create_text(
            center_x,
            height * 0.96,
            text=f"{self.state}  /  NEURAL INTERFACE",
            fill=color,
            font=("Segoe UI Semibold", 8),
        )
