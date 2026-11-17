"""Peças de interface reutilizadas pelas três telas."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

import customtkinter as ctk

from click_guide.screens import theme


class ScrollFrame(ttk.Frame):
    """Scroll legado (ttk); preferir CTkScrollableFrame nas telas novas."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0, bg=theme.BG)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self.inner.bind("<Configure>", self._on_inner)
        self.window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", self._fit)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _on_inner(self, _event) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _fit(self, event) -> None:
        self.canvas.itemconfigure(self.window, width=event.width)

    def _bind_wheel(self, _event) -> None:
        self.canvas.bind_all("<Button-4>", self._wheel)
        self.canvas.bind_all("<Button-5>", self._wheel)
        self.canvas.bind_all("<MouseWheel>", self._wheel)

    def _unbind_wheel(self, _event) -> None:
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")
        self.canvas.unbind_all("<MouseWheel>")

    def _wheel(self, event) -> None:
        delta = -1 if getattr(event, "num", None) == 4 or event.delta > 0 else 1
        self.canvas.yview_scroll(delta, "units")


class Card(ctk.CTkFrame):
    """Superfície com cantos arredondados e borda discreta."""

    def __init__(self, parent: tk.Misc, title: str | None = None, **kwargs) -> None:
        kwargs.setdefault("fg_color", theme.CARD)
        kwargs.setdefault("corner_radius", theme.RADIUS_CARD)
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", theme.CARD_BORDER)
        super().__init__(parent, **kwargs)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1 if title else 0, weight=1)
        self.body = self
        if title:
            ctk.CTkLabel(
                self,
                text=title,
                font=theme.font(14, "bold"),
                text_color=theme.TEXT,
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=theme.PAD_MD, pady=(theme.PAD_MD, theme.SPACE))
            self.body = ctk.CTkFrame(self, fg_color="transparent")
            self.body.grid(row=1, column=0, sticky="nsew", padx=theme.PAD_MD, pady=(0, theme.PAD_MD))
            self.body.grid_columnconfigure(0, weight=1)
            self.body.grid_rowconfigure(0, weight=1)


def field_label(parent: tk.Misc, text: str) -> ctk.CTkLabel:
    return ctk.CTkLabel(
        parent,
        text=text.upper(),
        font=theme.font(12),
        text_color=theme.TEXT_SECONDARY,
        anchor="w",
    )


def make_button(
    parent: tk.Misc,
    text: str,
    command: Callable | None = None,
    kind: str = "neutral",
    height: int = theme.BUTTON_HEIGHT,
    **kwargs,
) -> ctk.CTkButton:
    opts = theme.button_kwargs(kind, height=height)
    opts.update(kwargs)
    return ctk.CTkButton(parent, text=text, command=command, **opts)


def make_entry(parent: tk.Misc, textvariable: tk.Variable | None = None, **kwargs) -> ctk.CTkEntry:
    opts = theme.entry_kwargs()
    opts.update(kwargs)
    return ctk.CTkEntry(parent, textvariable=textvariable, **opts)


def make_option(
    parent: tk.Misc,
    variable: tk.Variable,
    values: list[str] | tuple[str, ...],
    command: Callable | None = None,
    **kwargs,
) -> ctk.CTkOptionMenu:
    opts = theme.option_kwargs()
    opts.update(kwargs)
    menu = ctk.CTkOptionMenu(parent, variable=variable, values=list(values), command=command, **opts)
    return menu


def labeled_entry(parent, label: str, variable: tk.Variable, width: int = 24) -> ttk.Entry:
    frame = ttk.Frame(parent)
    frame.pack(fill="x", pady=3)
    ttk.Label(frame, text=label, width=28).pack(side="left")
    entry = ttk.Entry(frame, textvariable=variable, width=width)
    entry.pack(side="left", fill="x", expand=True)
    return entry


def parse_number(value: str) -> float:
    return float(str(value).strip().replace(",", "."))


def format_clock(seconds: float) -> str:
    total = max(0, int(seconds))
    return f"{total // 60}:{total % 60:02d}"
