import reflex as rx

from .. import styles as s
from ..data.mock import RUN_DEPTHS
from ..models import RunDepth, Workspace
from ..state import AppState
from .layout import eyebrow, page_shell


def depth_option(key: str, info: RunDepth) -> rx.Component:
    """One of three side-by-side segments, not a stacked list of bordered
    boxes — reads as a single control rather than three separate cards."""
    is_selected = AppState.selected_depth == key
    return rx.box(
        rx.vstack(
            rx.text(
                info.label,
                style={"font_family": s.FONT_BODY, "font_weight": "600", "font_size": "0.92rem"},
            ),
            rx.text(
                f"{info.units}u \u00b7 {info.eta}",
                style={"font_family": s.FONT_MONO, "font_size": "0.7rem", "color": s.COLOR["ink_faint"]},
            ),
            rx.text(
                info.description,
                style={
                    "font_size": "0.76rem",
                    "color": s.COLOR["ink_soft"],
                    "line_height": "1.4",
                    "margin_top": "0.3rem",
                },
            ),
            align="start",
            spacing="1",
        ),
        on_click=lambda: AppState.select_depth(key),
        style={
            "padding": "1rem 1.1rem",
            "flex": "1",
            "cursor": "pointer",
            "border_radius": "10px",
            "background": rx.cond(is_selected, s.COLOR["bg_subtle"], "transparent"),
            "border": rx.cond(is_selected, f"1px solid {s.COLOR['border_strong']}", "1px solid transparent"),
            "transition": "all 0.12s ease",
        },
    )


def workspace_chip(ws: Workspace) -> rx.Component:
    is_selected = AppState.selected_workspace == ws.id
    disagreement = AppState.disagreement_by_workspace[ws.id]
    return rx.box(
        rx.hstack(
            rx.box(
                style={
                    "width": "6px",
                    "height": "6px",
                    "border_radius": "50%",
                    "background": rx.cond(is_selected, s.COLOR["accent_soft"], s.COLOR["border_strong"]),
                    "flex_shrink": "0",
                },
            ),
            rx.vstack(
                rx.text(ws.name, style={"font_size": "0.86rem", "font_weight": "500", "color": s.COLOR["ink"]}),
                rx.text(
                    ws.facts.to_string() + " facts \u00b7 " + ws.sources.to_string() + " sources",
                    style={"font_size": "0.72rem", "color": s.COLOR["ink_faint"]},
                ),
                align="start",
                spacing="0",
            ),
            rx.spacer(),
            rx.text(
                (disagreement.rate * 100).to(int).to_string() + "% disagree",
                title="Share of all claims ever investigated here that came back conflicting.",
                style={
                    "font_family": s.FONT_MONO,
                    "font_size": "0.66rem",
                    "color": rx.cond(disagreement.rate > 0.12, s.COLOR["conflict"], s.COLOR["ink_faint"]),
                    "white_space": "nowrap",
                },
            ),
            width="100%",
            align="center",
            spacing="3",
        ),
        on_click=lambda: AppState.select_workspace(ws.id),
        style={
            "padding": "0.7rem 0.9rem",
            "border_radius": "10px",
            "cursor": "pointer",
            "background": rx.cond(is_selected, s.COLOR["bg_subtle"], "transparent"),
            "_hover": {"background": s.COLOR["bg_hover"]},
            "min_width": "260px",
        },
    )


def quote_panel() -> rx.Component:
    """Replaces the dashed-perforated ticket with a plain, clean card. The
    trust promise is carried by the copy and the numbers, not by a
    decorative border treatment."""
    return rx.box(
        rx.vstack(
            rx.text(
                AppState.quote.units.to_string() + " units",
                style={"font_family": s.FONT_DISPLAY, "font_weight": "450", "font_size": "1.9rem", "color": s.COLOR["ink"]},
            ),
            rx.text(
                "~$" + AppState.quote.cost_usd.to_string() + " \u00b7 " + AppState.quote.eta,
                style={"font_family": s.FONT_MONO, "font_size": "0.78rem", "color": s.COLOR["ink_faint"]},
            ),
            rx.box(height="1rem"),
            rx.hstack(
                rx.text("Your balance", style={"font_size": "0.82rem", "color": s.COLOR["ink_soft"]}),
                rx.spacer(),
                rx.text(
                    AppState.units_available.to_string() + "u",
                    style={"font_family": s.FONT_MONO, "font_size": "0.82rem"},
                ),
                width="100%",
            ),
            rx.cond(
                AppState.quote_exceeds_balance,
                rx.text(
                    "Not enough units for this depth.",
                    style={"color": s.COLOR["conflict"], "font_size": "0.78rem", "margin_top": "0.3rem"},
                ),
            ),
            rx.button(
                "Commission run",
                on_click=AppState.commission_run,
                disabled=AppState.quote_exceeds_balance | (AppState.objective_word_count < 3),
                style={**s.PRIMARY_BUTTON, "width": "100%", "margin_top": "1.1rem"},
            ),
            rx.text(
                "You'll always see this price before a run starts. If it fails, you pay nothing.",
                style={"font_size": "0.74rem", "color": s.COLOR["ink_faint"], "line_height": "1.5", "margin_top": "0.7rem"},
            ),
            align="stretch",
            spacing="0",
        ),
        style={
            **s.CARD,
            "padding": "1.6rem",
            "width": "280px",
            "flex_shrink": "0",
            "background": s.COLOR["bg_subtle"],
            "border": "none",
        },
    )


def commission_page() -> rx.Component:
    return page_shell(
        rx.vstack(
            eyebrow("New investigation"),
            rx.heading(
                "What would you like verified?",
                style={
                    "font_family": s.FONT_DISPLAY,
                    "font_weight": "450",
                    "font_size": "2.3rem",
                    "color": s.COLOR["ink"],
                    "letter_spacing": "-0.01em",
                },
            ),
            rx.text(
                "Give NEXUS an objective. It plans the investigation, checks every claim "
                "against a source, and shows you the receipt.",
                style={"color": s.COLOR["ink_soft"], "font_size": "1rem", "max-width": "520px"},
            ),
            align="start",
            spacing="2",
            margin_bottom="2.5rem",
        ),
        rx.hstack(
            rx.vstack(
                rx.text_area(
                    placeholder="e.g. Analyze the AI-agent market in India, identify 10 major "
                                "companies, compare their products and pricing, and prepare a "
                                "structured report.",
                    value=AppState.objective,
                    on_change=AppState.set_objective,
                    class_name="chatbox",
                    style={
                        "width": "100%",
                        "min_height": "128px",
                        "padding": "1rem",
                        "border": s.HAIRLINE,
                        "border_radius": "10px",
                        "background": s.COLOR["bg"],
                        "font_family": s.FONT_BODY,
                        "font_size": "0.95rem",
                        "resize": "vertical",
                        "_focus": {"outline": "none", "border_color": s.COLOR["ink_faint"]},
                        "_placeholder": {"color": s.COLOR["ink_faint"]},
                    },
                ),
                rx.box(height="2rem"),
                rx.text("Depth", style={**s.MONO_LABEL, "margin_bottom": "0.6rem"}),
                rx.hstack(
                    *[depth_option(k, v) for k, v in RUN_DEPTHS.items()],
                    spacing="2",
                    width="100%",
                    style={"border": s.HAIRLINE, "border_radius": "12px", "padding": "0.4rem"},
                ),
                rx.box(height="1.6rem"),
                rx.text("Workspace", style={**s.MONO_LABEL, "margin_bottom": "0.6rem"}),
                rx.vstack(
                    rx.foreach(AppState.workspaces, workspace_chip),
                    spacing="1",
                    width="100%",
                ),
                align="stretch",
                width="100%",
                spacing="0",
            ),
            quote_panel(),
            align="start",
            spacing="7",
            width="100%",
        ),
        active="commission",
    )
