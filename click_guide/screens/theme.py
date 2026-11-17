"""Tema visual centralizado do Click Guide (customtkinter + ttk)."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Any

import customtkinter as ctk

# Cores
BG = "#0F1420"
SIDEBAR = "#141A29"
SIDEBAR_BORDER = "#232B3F"
CARD = "#181F30"
CARD_BORDER = "#232B3F"
FIELD = "#0F1420"
FIELD_BORDER = "#2D3750"
NEUTRAL = "#232B3F"
NEUTRAL_HOVER = "#2D3750"
SELECTED = "#1E2740"
TEXT = "#E6EAF2"
TEXT_SECONDARY = "#9AA4BA"
TEXT_MUTED = "#7C869C"
ACCENT = "#2DD4BF"
ACCENT_TEXT = "#06231F"
PLAY = "#22A06B"
PLAY_TEXT = "#FFFFFF"
STOP = "#C9372C"
STOP_TEXT = "#FFFFFF"
PLAY_ALT_BG = "#14312E"
PLAY_ALT_BORDER = "#2DD4BF"
PLAY_ALT_TEXT = "#2DD4BF"
ERROR = "#ff8787"
DISABLED_FG = "#5A6478"
DISABLED_BG = "#1A2030"

# Compatibilidade com imports antigos
PANEL = CARD
MUTED = TEXT_SECONDARY
PLAY_ALT = PLAY_ALT_BG

# Raios e espaçamento
RADIUS_CARD = 12
RADIUS_CONTROL = 8
SPACE = 8
PAD_SM = 16
PAD_MD = 20
PAD_LG = 24
PAD_XL = 32
CONTENT_PAD_X = 32
CONTENT_PAD_Y = 28
SIDEBAR_WIDTH = 200
BUTTON_HEIGHT = 40
TRANSPORT_HEIGHT = 56
PROGRESS_HEIGHT = 8
MIN_WIDTH = 1000
MIN_HEIGHT = 680
DEFAULT_GEOMETRY = "1100x760"

_FONT_FAMILY = "TkDefaultFont"
_FONTS: dict[str, tuple[str, int, str]] = {}


def resolve_font_family(preferred: str = "Inter") -> str:
    """Usa Inter se existir; senão a fonte padrão do sistema."""
    global _FONT_FAMILY
    try:
        families = {name.lower() for name in tkfont.families()}
        if preferred.lower() in families:
            _FONT_FAMILY = preferred
        else:
            _FONT_FAMILY = "TkDefaultFont"
    except tk.TclError:
        _FONT_FAMILY = "TkDefaultFont"
    return _FONT_FAMILY


def font(size: int = 14, weight: str = "normal") -> ctk.CTkFont:
    family = _FONT_FAMILY if _FONT_FAMILY != "TkDefaultFont" else "TkDefaultFont"
    return ctk.CTkFont(family=family, size=size, weight=weight)


def tk_font(size: int = 14, weight: str = "normal") -> tuple[str, int, str]:
    key = f"{size}:{weight}"
    if key not in _FONTS:
        family = _FONT_FAMILY if _FONT_FAMILY != "TkDefaultFont" else "TkDefaultFont"
        style = "bold" if weight == "bold" else "normal"
        _FONTS[key] = (family, size, style)
    return _FONTS[key]


def apply_theme(root: tk.Misc) -> ttk.Style:
    """Aplica aparência escura global (CTk + ttk residual)."""
    resolve_font_family("Inter")
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")

    try:
        root.configure(fg_color=BG)
    except tk.TclError:
        try:
            root.configure(bg=BG)
        except tk.TclError:
            pass

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        return style

    body = tk_font(14)
    label = tk_font(12)
    title = tk_font(30, "bold")
    song = tk_font(30, "bold")

    style.configure(".", background=BG, foreground=TEXT, fieldbackground=FIELD, bordercolor=CARD_BORDER)
    style.configure("TFrame", background=BG)
    style.configure("Panel.TFrame", background=CARD)
    style.configure("Card.TFrame", background=CARD)
    style.configure("Sidebar.TFrame", background=SIDEBAR)
    style.configure("TLabel", background=BG, foreground=TEXT, font=body)
    style.configure("Panel.TLabel", background=CARD, foreground=TEXT, font=body)
    style.configure("Muted.TLabel", background=BG, foreground=TEXT_SECONDARY, font=body)
    style.configure("Card.Muted.TLabel", background=CARD, foreground=TEXT_SECONDARY, font=body)
    style.configure("FieldLabel.TLabel", background=CARD, foreground=TEXT_SECONDARY, font=label)
    style.configure("Title.TLabel", background=BG, foreground=TEXT, font=title)
    style.configure("Song.TLabel", background=BG, foreground=TEXT, font=song)
    style.configure("Status.TLabel", background=BG, foreground=TEXT_MUTED, font=tk_font(12))
    style.configure("TLabelframe", background=CARD, foreground=TEXT, bordercolor=CARD_BORDER)
    style.configure("TLabelframe.Label", background=CARD, foreground=TEXT_SECONDARY, font=label)
    style.configure("TButton", padding=(12, 8), background=NEUTRAL, foreground=TEXT, font=body)
    style.map(
        "TButton",
        background=[("active", NEUTRAL_HOVER), ("disabled", DISABLED_BG)],
        foreground=[("disabled", DISABLED_FG)],
    )
    style.configure("Nav.TButton", padding=(14, 10), background=SIDEBAR, foreground=TEXT_SECONDARY)
    style.map("Nav.TButton", background=[("active", SELECTED)], foreground=[("active", TEXT)])
    style.configure("TCheckbutton", background=CARD, foreground=TEXT, font=body)
    style.map("TCheckbutton", background=[("active", CARD)])
    style.configure("TEntry", fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT, bordercolor=FIELD_BORDER)
    style.configure("TCombobox", fieldbackground=FIELD, foreground=TEXT, arrowcolor=TEXT, bordercolor=FIELD_BORDER)
    style.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)])
    style.configure("TSpinbox", fieldbackground=FIELD, foreground=TEXT, arrowcolor=TEXT)
    style.configure("Horizontal.TScale", background=BG, troughcolor=NEUTRAL)
    style.configure("TProgressbar", background=ACCENT, troughcolor=NEUTRAL, thickness=PROGRESS_HEIGHT)
    style.configure("TScrollbar", background=NEUTRAL, troughcolor=BG, arrowcolor=TEXT_SECONDARY)
    return style


def button_kwargs(kind: str = "neutral", height: int = BUTTON_HEIGHT) -> dict[str, Any]:
    """Argumentos comuns para CTkButton."""
    base: dict[str, Any] = {
        "corner_radius": RADIUS_CONTROL,
        "height": height,
        "font": font(14, "bold" if kind in {"primary", "play", "stop"} else "normal"),
        "border_width": 0,
    }
    if kind == "primary":
        base.update(fg_color=ACCENT, hover_color="#45E0CB", text_color=ACCENT_TEXT)
    elif kind == "play":
        base.update(fg_color=PLAY, hover_color="#2BB87A", text_color=PLAY_TEXT)
    elif kind == "stop":
        base.update(fg_color=STOP, hover_color="#E04A3E", text_color=STOP_TEXT)
    elif kind == "play_alt":
        base.update(
            fg_color=PLAY_ALT_BG,
            hover_color="#1A3F3A",
            text_color=PLAY_ALT_TEXT,
            border_width=1,
            border_color=PLAY_ALT_BORDER,
        )
    elif kind == "nav":
        base.update(
            fg_color="transparent",
            hover_color=SELECTED,
            text_color=TEXT_SECONDARY,
            anchor="w",
            height=44,
            font=font(14),
        )
    elif kind == "nav_active":
        base.update(
            fg_color=SELECTED,
            hover_color=SELECTED,
            text_color=TEXT,
            anchor="w",
            height=44,
            font=font(14, "bold"),
        )
    else:
        base.update(fg_color=NEUTRAL, hover_color=NEUTRAL_HOVER, text_color=TEXT)
    return base


def entry_kwargs() -> dict[str, Any]:
    return {
        "fg_color": FIELD,
        "border_color": FIELD_BORDER,
        "border_width": 1,
        "text_color": TEXT,
        "corner_radius": RADIUS_CONTROL,
        "height": 36,
        "font": font(14),
    }


def option_kwargs() -> dict[str, Any]:
    return {
        "fg_color": FIELD,
        "button_color": NEUTRAL,
        "button_hover_color": NEUTRAL_HOVER,
        "dropdown_fg_color": CARD,
        "dropdown_hover_color": SELECTED,
        "dropdown_text_color": TEXT,
        "text_color": TEXT,
        "corner_radius": RADIUS_CONTROL,
        "height": 36,
        "font": font(14),
    }


def slider_kwargs() -> dict[str, Any]:
    return {
        "fg_color": NEUTRAL,
        "progress_color": ACCENT,
        "button_color": ACCENT,
        "button_hover_color": "#45E0CB",
        "height": 16,
    }


def progress_kwargs() -> dict[str, Any]:
    return {
        "fg_color": NEUTRAL,
        "progress_color": ACCENT,
        "corner_radius": 4,
        "height": PROGRESS_HEIGHT,
    }
