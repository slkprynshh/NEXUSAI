"""
NEXUS AI — design token system, v2 ("Quiet Confidence").

Design direction: the first pass leaned hard into an evidence-ledger
metaphor — dashed perforated tickets, a rotated ink stamp, boxed pills
everywhere. Distinctive, but busy. This pass keeps the identity (proof,
verification states, transparency) but expresses it with restraint: pure
white space, a single accent color used sparingly, hairline dividers instead
of boxes, and typography carrying the hierarchy instead of borders and
background fills. The verification-state colors still exist and still
matter — they're just no longer shouting.
"""

import reflex as rx

# ---------------------------------------------------------------------------
# Color tokens
# ---------------------------------------------------------------------------
COLOR = {
    # Surface — near-white, not stark. A hint of warmth keeps it from
    # feeling clinical.
    "bg": "#FFFFFF",
    "bg_subtle": "#FAFAF9",
    "bg_hover": "#F4F3F1",
    # Structure — hairlines, not boxes.
    "border": "#EBE9E4",
    "border_strong": "#D8D5CE",
    # Text
    "ink": "#18181B",
    "ink_soft": "#57534E",
    "ink_faint": "#A19E97",
    # Accent — one color, used only for things the user can act on.
    "accent": "#3730A3",
    "accent_soft": "#4F46E5",
    "accent_bg": "#F5F4FF",
    # Verification states — still four distinct colors, but muted. They
    # read as a small dot + label now, not a colored block, so saturation
    # is toned down to stay legible as text/dot color at small sizes.
    "verified": "#15803D",
    "verified_bg": "#F0FDF4",
    "single": "#A16207",
    "single_bg": "#FEFCE8",
    "conflict": "#B91C1C",
    "conflict_bg": "#FEF2F2",
    "unverified": "#78716C",
    "unverified_bg": "#FAFAF9",
}

# ---------------------------------------------------------------------------
# Type tokens — one primary typeface (Inter) carries almost everything now;
# a light-weight serif (Fraunces) is reserved for the handful of large
# editorial moments (page headlines, the confidence number) so the product
# keeps a point of view without a heavy "two fonts everywhere" pairing.
# ---------------------------------------------------------------------------
FONT_DISPLAY = "'Fraunces', ui-serif, Georgia, serif"
FONT_BODY = "'Inter', ui-sans-serif, system-ui, sans-serif"
FONT_MONO = "'IBM Plex Mono', ui-monospace, 'SFMono-Regular', monospace"

STYLESHEETS = [
    "https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,300;9..144,450&family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap",
    "/style.css",
]

# ---------------------------------------------------------------------------
# Shared style fragments
# ---------------------------------------------------------------------------

PAGE_SHELL = {
    "background": COLOR["bg"],
    "min_height": "100vh",
    "font_family": FONT_BODY,
    "color": COLOR["ink"],
    "-webkit-font-smoothing": "antialiased",
}

# A hairline card: no shadow, a single 1px border, generous internal
# padding. Used sparingly — most content sits directly on the page with
# dividers between items rather than being boxed.
CARD = {
    "background": COLOR["bg"],
    "border": f"1px solid {COLOR['border']}",
    "border_radius": "12px",
}

HAIRLINE = f"1px solid {COLOR['border']}"

MONO_LABEL = {
    "font_family": FONT_MONO,
    "font_size": "0.7rem",
    "letter_spacing": "0.06em",
    "text_transform": "uppercase",
    "color": COLOR["ink_faint"],
    "font_weight": "500",
}

EYEBROW = {
    "font_family": FONT_BODY,
    "font_size": "0.8rem",
    "letter_spacing": "0.02em",
    "color": COLOR["ink_faint"],
    "font_weight": "500",
}

PRIMARY_BUTTON = {
    "background": COLOR["ink"],
    "color": "white",
    "font_family": FONT_BODY,
    "font_weight": "500",
    "font_size": "0.9rem",
    "border_radius": "8px",
    "padding": "0.7rem 1.3rem",
    "border": "none",
    "_hover": {"background": COLOR["accent"]},
    "cursor": "pointer",
    "transition": "background 0.15s ease",
}

SECONDARY_BUTTON = {
    "background": "transparent",
    "color": COLOR["ink"],
    "font_family": FONT_BODY,
    "font_weight": "500",
    "font_size": "0.9rem",
    "border": f"1px solid {COLOR['border_strong']}",
    "border_radius": "8px",
    "padding": "0.7rem 1.3rem",
    "_hover": {"background": COLOR["bg_hover"]},
    "cursor": "pointer",
    "transition": "background 0.15s ease",
}

NAV_LINK = {
    "font_family": FONT_BODY,
    "font_size": "0.88rem",
    "font_weight": "500",
    "color": COLOR["ink_faint"],
    "text_decoration": "none",
    "_hover": {"color": COLOR["ink"]},
    "cursor": "pointer",
    "transition": "color 0.15s ease",
}

NAV_LINK_ACTIVE = {
    **NAV_LINK,
    "color": COLOR["ink"],
}

STATE_COLORS = {
    "verified": (COLOR["verified"], COLOR["verified_bg"]),
    "single_source": (COLOR["single"], COLOR["single_bg"]),
    "conflicting": (COLOR["conflict"], COLOR["conflict_bg"]),
    "unverified": (COLOR["unverified"], COLOR["unverified_bg"]),
}

STATE_LABELS = {
    "verified": "Verified",
    "single_source": "Single source",
    "conflicting": "Conflicting",
    "unverified": "Unverified",
}
