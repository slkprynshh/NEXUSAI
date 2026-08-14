import reflex as rx

from .. import styles as s
from ..models import ExecutionStep
from ..state import AppState
from .layout import eyebrow, page_shell


def step_row(step: ExecutionStep, index: int) -> rx.Component:
    is_last = index == AppState.steps.length() - 1
    return rx.hstack(
        rx.vstack(
            rx.box(
                style={
                    "width": "7px",
                    "height": "7px",
                    "border_radius": "50%",
                    "background": s.COLOR["ink"],
                    "margin_top": "0.4rem",
                    "flex_shrink": "0",
                }
            ),
            rx.cond(
                ~is_last,
                rx.box(
                    style={
                        "width": "1px",
                        "flex": "1",
                        "background": s.COLOR["border"],
                        "min_height": "2.4rem",
                    }
                ),
            ),
            align="center",
            spacing="0",
            height="100%",
        ),
        rx.box(
            rx.hstack(
                rx.text(
                    step.title,
                    style={"font_weight": "600", "font_size": "0.95rem", "color": s.COLOR["ink"]},
                ),
                rx.text(
                    step.agent,
                    style={"font_size": "0.76rem", "color": s.COLOR["ink_faint"]},
                ),
                rx.spacer(),
                rx.text(step.duration, style={"font_family": s.FONT_MONO, "font_size": "0.72rem", "color": s.COLOR["ink_faint"]}),
                width="100%",
                align="center",
                spacing="3",
            ),
            rx.text(
                step.detail,
                style={"font_size": "0.85rem", "color": s.COLOR["ink_soft"], "margin_top": "0.2rem", "line_height": "1.5"},
            ),
            rx.cond(
                step.warning != "",
                rx.hstack(
                    rx.box(style={"width": "5px", "height": "5px", "border_radius": "50%", "background": s.COLOR["single"], "margin_top": "0.35rem", "flex_shrink": "0"}),
                    rx.text(step.warning, style={"font_size": "0.78rem", "color": s.COLOR["single"]}),
                    spacing="2",
                    margin_top="0.4rem",
                    align="start",
                ),
            ),
            padding_bottom="1.8rem",
            width="100%",
        ),
        align="start",
        spacing="3",
        width="100%",
    )


def resume_panel() -> rx.Component:
    return rx.box(
        rx.vstack(
            rx.text(
                "Paused \u2014 awaiting your approval",
                style={"font_weight": "600", "font-size": "0.95rem", "color": s.COLOR["single"]},
            ),
            rx.text(
                AppState.run_meta.pause_reason,
                style={"font_size": "0.85rem", "color": s.COLOR["ink_soft"], "line_height": "1.6"},
            ),
            rx.hstack(
                rx.text("Approve", style={"font_size": "0.85rem", "color": s.COLOR["ink_soft"]}),
                rx.input(
                    value=AppState.extend_units.to_string(),
                    on_change=AppState.set_extend_units,
                    style={
                        "width": "60px",
                        "font_family": s.FONT_MONO,
                        "padding": "0.4rem 0.5rem",
                        "border": s.HAIRLINE,
                        "border_radius": "6px",
                        "text_align": "center",
                        "background": s.COLOR["bg"],
                    },
                ),
                rx.text("additional units and continue", style={"font_size": "0.85rem", "color": s.COLOR["ink_soft"]}),
                spacing="2",
                align="center",
                margin_top="0.3rem",
            ),
            rx.button(
                rx.cond(AppState.is_extending, "Resuming\u2026", "Approve and resume"),
                on_click=AppState.approve_extend,
                disabled=AppState.is_extending,
                style={**s.PRIMARY_BUTTON, "align_self": "flex-start", "margin_top": "0.4rem"},
            ),
            rx.text(
                "Nothing already completed will be redone or re-charged.",
                style={"font_size": "0.72rem", "color": s.COLOR["ink_faint"], "margin_top": "0.2rem"},
            ),
            align="stretch",
            spacing="2",
        ),
        style={
            "background": s.COLOR["single_bg"],
            "border_radius": "10px",
            "padding": "1.3rem 1.5rem",
            "margin_bottom": "2rem",
        },
    )


def execution_page() -> rx.Component:
    return page_shell(
        eyebrow("Execution"),
        rx.hstack(
            rx.vstack(
                rx.heading(
                    "Live run",
                    style={"font_family": s.FONT_DISPLAY, "font_weight": "450", "font_size": "1.9rem", "color": s.COLOR["ink"]},
                ),
                rx.text(
                    AppState.run_meta.objective,
                    style={"color": s.COLOR["ink_soft"], "max-width": "540px", "font_size": "0.94rem"},
                ),
                align="start",
                spacing="1",
            ),
            rx.spacer(),
            rx.hstack(
                rx.button(
                    rx.cond(AppState.is_simulating, "Replaying\u2026", "Replay"),
                    on_click=AppState.replay_run,
                    disabled=AppState.is_simulating,
                    style=s.SECONDARY_BUTTON,
                ),
                rx.button("Simulate pause", on_click=AppState.load_paused_scenario, style=s.SECONDARY_BUTTON),
                spacing="2",
            ),
            width="100%",
            align="start",
            margin_bottom="2.2rem",
        ),
        rx.cond(AppState.is_resumable, resume_panel()),
        rx.hstack(
            rx.box(
                rx.foreach(AppState.visible_steps, lambda step, i: step_row(step, i)),
                width="100%",
            ),
            rx.box(
                rx.vstack(
                    eyebrow("Status"),
                    rx.text(
                        AppState.run_meta.status,
                        style={
                            "font_family": s.FONT_DISPLAY,
                            "font_weight": "450",
                            "font_size": "1.1rem",
                            "color": rx.cond(AppState.is_resumable, s.COLOR["single"], s.COLOR["verified"]),
                        },
                    ),
                    rx.box(height="0.4rem"),
                    rx.hstack(
                        rx.text("Units held", style={"font_size": "0.82rem", "color": s.COLOR["ink_soft"]}),
                        rx.spacer(),
                        rx.text(AppState.run_meta.units_held.to_string(), style={"font_family": s.FONT_MONO, "font_size": "0.82rem"}),
                        width="100%",
                    ),
                    rx.hstack(
                        rx.text("Units used", style={"font_size": "0.82rem", "color": s.COLOR["ink_soft"]}),
                        rx.spacer(),
                        rx.text(AppState.run_meta.units_used.to_string(), style={"font_family": s.FONT_MONO, "font_size": "0.82rem"}),
                        width="100%",
                    ),
                    rx.hstack(
                        rx.text("Total time", style={"font_size": "0.82rem", "color": s.COLOR["ink_soft"]}),
                        rx.spacer(),
                        rx.text(AppState.run_meta.total_time, style={"font_family": s.FONT_MONO, "font_size": "0.82rem"}),
                        width="100%",
                    ),
                    rx.box(height="0.6rem"),
                    rx.box(height="1px", background=s.COLOR["border"], width="100%"),
                    rx.box(height="0.6rem"),
                    rx.link("View report \u2192", href="/report", style={**s.NAV_LINK, "color": s.COLOR["accent"], "font_weight": "500"}),
                    rx.link("View receipt \u2192", href="/receipt", style={**s.NAV_LINK, "color": s.COLOR["accent"], "font_weight": "500"}),
                    align="stretch",
                    spacing="2",
                ),
                style={**s.CARD, "padding": "1.4rem", "width": "250px", "flex_shrink": "0", "background": s.COLOR["bg_subtle"], "border": "none"},
            ),
            align="start",
            spacing="6",
            width="100%",
        ),
        active="execution",
    )
