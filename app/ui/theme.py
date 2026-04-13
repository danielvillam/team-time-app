from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, cast


PALETTE = {
    "bg": "#F6F7FB",
    "surface": "#FFFFFF",
    "border": "#D8DEE9",
    "text": "#1F2937",
    "muted": "#6B7280",
    "accent": "#0F766E",
    "accent_hover": "#115E59",
    "success": "#166534",
    "warning": "#B45309",
    "critical": "#B91C1C",
    "pending": "#6B7280",
    "info": "#1D4ED8",
}

BASE_FONT = ("Segoe UI", 10)
TITLE_FONT = ("Segoe UI Semibold", 10)
MUTED_FONT = ("Segoe UI", 9)
HELP_FONT = ("Segoe UI", 8)

COLOR_WHITE = "#FFFFFF"
TREE_HEADING_BG = "#EAEFF7"
TREE_SELECTED_BG = "#E0F2FE"


def apply_theme(root: tk.Misc) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")

    base_font = BASE_FONT
    title_font = TITLE_FONT

    cast(Any, root).configure(background=PALETTE["bg"])

    style.configure(".", background=PALETTE["bg"], foreground=PALETTE["text"], font=base_font)
    style.configure("TFrame", background=PALETTE["bg"])
    style.configure("Card.TFrame", background=PALETTE["surface"], relief="solid", borderwidth=1)

    style.configure("TLabelframe", background=PALETTE["bg"], bordercolor=PALETTE["border"], relief="solid", borderwidth=1)
    style.configure("TLabelframe.Label", background=PALETTE["bg"], foreground=PALETTE["text"], font=title_font)

    style.configure("TLabel", background=PALETTE["bg"], foreground=PALETTE["text"], font=base_font)
    style.configure("SectionTitle.TLabel", background=PALETTE["bg"], foreground=PALETTE["text"], font=title_font)
    style.configure("Muted.TLabel", background=PALETTE["bg"], foreground=PALETTE["muted"], font=MUTED_FONT)

    style.configure("TButton", padding=(10, 6), font=base_font)
    style.map("TButton", background=[("active", PALETTE["accent_hover"])], foreground=[("active", COLOR_WHITE)])

    style.configure("Primary.TButton", background=PALETTE["accent"], foreground=COLOR_WHITE, padding=(12, 7), font=title_font)
    style.map(
        "Primary.TButton",
        background=[("active", PALETTE["accent_hover"]), ("pressed", PALETTE["accent_hover"])],
        foreground=[("disabled", "#D1D5DB"), ("active", COLOR_WHITE)],
    )

    style.configure("TCombobox", padding=(6, 3))
    style.configure("TEntry", padding=(4, 4), fieldbackground=PALETTE["surface"], foreground=PALETTE["text"])
    style.configure("TCheckbutton", background=PALETTE["bg"], foreground=PALETTE["text"])

    style.configure(
        "Treeview",
        background=PALETTE["surface"],
        fieldbackground=PALETTE["surface"],
        foreground=PALETTE["text"],
        rowheight=26,
        bordercolor=PALETTE["border"],
    )
    style.configure("Treeview.Heading", background=TREE_HEADING_BG, foreground=PALETTE["text"], font=title_font)
    style.map("Treeview", background=[("selected", TREE_SELECTED_BG)], foreground=[("selected", PALETTE["text"])])

    style.configure("HealthPending.TLabel", background=PALETTE["pending"], foreground=COLOR_WHITE, padding=(10, 5), font=title_font)
    style.configure("HealthStable.TLabel", background=PALETTE["success"], foreground=COLOR_WHITE, padding=(10, 5), font=title_font)
    style.configure("HealthWarning.TLabel", background=PALETTE["warning"], foreground=COLOR_WHITE, padding=(10, 5), font=title_font)
    style.configure("HealthCritical.TLabel", background=PALETTE["critical"], foreground=COLOR_WHITE, padding=(10, 5), font=title_font)

    style.configure("StatusInfo.TLabel", background=PALETTE["bg"], foreground=PALETTE["text"], padding=(8, 4))
    style.configure("StatusWarning.TLabel", background=PALETTE["bg"], foreground=PALETTE["warning"], padding=(8, 4))
    style.configure("StatusError.TLabel", background=PALETTE["bg"], foreground=PALETTE["critical"], padding=(8, 4))

    style.configure("Help.TLabel", background=PALETTE["bg"], foreground=PALETTE["muted"], font=HELP_FONT)
    style.configure("Highlight.TLabel", background=PALETTE["bg"], foreground=PALETTE["accent"], font=title_font)
