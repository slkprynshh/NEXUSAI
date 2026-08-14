import reflex as rx

from .. import styles as s
from ..models import Claim, Source
from ..state import AppState
from .layout import eyebrow, page_shell
from .stamp import confidence_ring


def filter_pill(key: str, label: str) -> rx.Component:
    is_active = AppState.state_filter == key
    return rx.box(
        label,
        on_click=lambda: AppState.set_state_filter(key),
        style={
            "font_size": "0.8rem",
            "font_weight": "500",
            "padding": "0.4rem 0.75rem",
            "border_radius": "999px",
            "cursor": "pointer",
            "background": rx.cond(is_active, s.COLOR["ink"], "transparent"),
            "color": rx.cond(is_active, "white", s.COLOR["ink_soft"]),
            "_hover": {"background": rx.cond(is_active, s.COLOR["ink"], s.COLOR["bg_hover"])},
            "transition": "all 0.12s ease",
        },
    )


def source_row(source: Source) -> rx.Component:
    return rx.vstack(
        rx.text(source.name, style={"font_size": "0.78rem", "font_weight": "500", "color": s.COLOR["ink_soft"]}),
        rx.text(
            source.span,
            style={
                "font_size": "0.82rem",
                "color": s.COLOR["ink"],
                "font_style": "italic",
                "line_height": "1.5",
            },
        ),
        align="start",
        spacing="1",
        padding="0.7rem 0",
        border_bottom=s.HAIRLINE,
        width="100%",
    )


def state_dot(state) -> rx.Component:
    return rx.box(
        style={
            "width": "7px",
            "height": "7px",
            "border_radius": "50%",
            "flex_shrink": "0",
            "margin_top": "0.45rem",
            "background": rx.match(
                state,
                ("verified", s.COLOR["verified"]),
                ("single_source", s.COLOR["single"]),
                ("conflicting", s.COLOR["conflict"]),
                s.COLOR["unverified"],
            ),
        }
    )


def claim_row(claim: Claim) -> rx.Component:
    state = claim.state
    is_expanded = AppState.expanded_claim_id == claim.id

    return rx.box(
        rx.hstack(
            state_dot(state),
            rx.vstack(
                rx.hstack(
                    rx.text(
                        rx.match(
                            state,
                            ("verified", "Verified"),
                            ("single_source", "Single source"),
                            ("conflicting", "Conflicting"),
                            "Unverified",
                        ),
                        style={
                            "font_size": "0.72rem",
                            "font_weight": "500",
                            "text_transform": "uppercase",
                            "letter_spacing": "0.03em",
                            "color": rx.match(
                                state,
                                ("verified", s.COLOR["verified"]),
                                ("single_source", s.COLOR["single"]),
                                ("conflicting", s.COLOR["conflict"]),
                                s.COLOR["unverified"],
                            ),
                        },
                    ),
                    rx.spacer(),
                    rx.text(
                        rx.cond(is_expanded, "Hide sources", "Show sources"),
                        style={"font_size": "0.76rem", "color": s.COLOR["ink_faint"], "cursor": "pointer", "_hover": {"color": s.COLOR["ink"]}},
                        on_click=lambda: AppState.toggle_claim(claim.id),
                    ),
                    width="100%",
                    align="center",
                ),
                rx.text(
                    claim.text,
                    style={"font_size": "0.95rem", "line_height": "1.6", "color": s.COLOR["ink"], "margin_top": "0.3rem"},
                ),
                rx.cond(
                    is_expanded,
                    rx.box(
                        rx.cond(
                            claim.state == "unverified",
                            rx.text(claim.note, style={"font_size": "0.82rem", "color": s.COLOR["ink_faint"], "font_style": "italic"}),
                            rx.foreach(claim.sources, source_row),
                        ),
                        margin_top="0.7rem",
                        padding_top="0.3rem",
                        width="100%",
                    ),
                ),
                align="stretch",
                spacing="0",
                width="100%",
            ),
            align="start",
            spacing="3",
            width="100%",
        ),
        on_click=lambda: AppState.toggle_claim(claim.id),
        style={"padding": "1.2rem 0", "border_bottom": s.HAIRLINE, "cursor": "pointer"},
    )


def report_page() -> rx.Component:
    summary = AppState.report_summary
    return page_shell(
        eyebrow("Report"),
        rx.hstack(
            rx.vstack(
                rx.heading(
                    AppState.report_title,
                    style={"font_family": s.FONT_DISPLAY, "font_weight": "450", "font_size": "1.7rem", "max-width": "540px", "color": s.COLOR["ink"]},
                ),
                rx.text(
                    "Every claim is checked against a retrieved source. Citations are "
                    "attached by the system \u2014 never written by the model.",
                    style={"color": s.COLOR["ink_soft"], "max-width": "520px", "margin_top": "0.4rem", "font_size": "0.92rem"},
                ),
                align="start",
                spacing="1",
            ),
            rx.spacer(),
            confidence_ring(summary.verified, summary.total, size="lg"),
            width="100%",
            align="start",
            margin_bottom="2.2rem",
        ),
        rx.hstack(
            filter_pill("all", "All \u00b7 " + AppState.claims.length().to_string()),
            filter_pill("verified", "Verified \u00b7 " + summary.verified.to_string()),
            filter_pill("single_source", "Single source \u00b7 " + summary.single_source.to_string()),
            filter_pill("conflicting", "Conflicting \u00b7 " + summary.conflicting.to_string()),
            filter_pill("unverified", "Unverified \u00b7 " + summary.unverified.to_string()),
            spacing="2",
            margin_bottom="0.5rem",
            wrap="wrap",
        ),
        rx.box(rx.foreach(AppState.filtered_claims, claim_row), width="100%", border_top=s.HAIRLINE),
        rx.hstack(
            rx.button("Export PDF", style=s.SECONDARY_BUTTON),
            rx.button("Export DOCX", style=s.SECONDARY_BUTTON),
            rx.button("Export JSON", style=s.SECONDARY_BUTTON),
            rx.spacer(),
            rx.link("View receipt \u2192", href="/receipt", style={**s.NAV_LINK, "color": s.COLOR["accent"]}),
            width="100%",
            margin_top="1.8rem",
            align="center",
        ),
        active="report",
    )
