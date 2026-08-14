import reflex as rx

from .. import styles as s
from ..data.mock import RECEIPT_ROWS, RECEIPT_TOTALS
from ..models import ReceiptRow
from .layout import eyebrow, page_shell


def receipt_header_cell(text: str) -> rx.Component:
    return rx.text(text, style={**s.MONO_LABEL, "padding": "0.5rem 0.7rem"})


def receipt_row(row: ReceiptRow) -> rx.Component:
    cell = {"font_family": s.FONT_MONO, "font_size": "0.8rem", "padding": "0.75rem 0.7rem", "color": s.COLOR["ink_soft"]}
    return rx.hstack(
        rx.text(str(row.step), style={**cell, "width": "40px", "color": s.COLOR["ink_faint"]}),
        rx.text(row.agent, style={**cell, "width": "120px", "font_weight": "500", "color": s.COLOR["ink"]}),
        rx.text(row.model, style={**cell, "width": "150px"}),
        rx.text(row.tool, style={**cell, "flex": "1"}),
        rx.text(row.tokens, style={**cell, "width": "120px"}),
        rx.text(row.latency, style={**cell, "width": "70px"}),
        rx.text(f"{row.cost_units:.2f}u", style={**cell, "width": "70px", "text_align": "right", "font_weight": "500", "color": s.COLOR["ink"]}),
        width="100%",
        border_bottom=s.HAIRLINE,
        align="center",
    )


def ledger_stat(label: str, value: str, highlight: bool = False) -> rx.Component:
    return rx.vstack(
        rx.text(label, style=s.MONO_LABEL),
        rx.text(
            value,
            style={
                "font_family": s.FONT_DISPLAY,
                "font_weight": "450",
                "font_size": "1.3rem",
                "color": s.COLOR["verified"] if highlight else s.COLOR["ink"],
            },
        ),
        align="start",
        spacing="1",
    )


def receipt_page() -> rx.Component:
    totals = RECEIPT_TOTALS
    return page_shell(
        eyebrow("Receipt"),
        rx.hstack(
            rx.vstack(
                rx.heading(
                    "Run receipt",
                    style={"font_family": s.FONT_DISPLAY, "font_weight": "450", "font_size": "1.9rem", "color": s.COLOR["ink"]},
                ),
                rx.text(
                    f"{totals.receipt_id} \u00b7 shareable, permanent",
                    style={"font_family": s.FONT_MONO, "font_size": "0.76rem", "color": s.COLOR["ink_faint"]},
                ),
                align="start",
                spacing="1",
            ),
            rx.spacer(),
            rx.button("Copy share link", style=s.SECONDARY_BUTTON),
            width="100%",
            align="start",
            margin_bottom="2.2rem",
        ),
        rx.hstack(
            ledger_stat("Quoted", f"{totals.quoted_units} units"),
            ledger_stat("Used", f"{totals.used_units} units"),
            ledger_stat("Refunded", f"{totals.refunded_units} units", highlight=True),
            ledger_stat("Real cost", f"${totals.cost_usd:.3f}"),
            ledger_stat("Total time", totals.total_time),
            width="100%",
            justify="between",
            margin_bottom="1.8rem",
        ),
        rx.hstack(
            rx.box(style={"width": "5px", "height": "5px", "border_radius": "50%", "background": s.COLOR["verified"], "margin_top": "0.4rem", "flex_shrink": "0"}),
            rx.text(
                "No-Charge Guarantee \u2014 this run reached verified-complete. The held amount was captured exactly; nothing more.",
                style={"font_size": "0.85rem", "color": s.COLOR["ink_soft"]},
            ),
            spacing="2",
            align="start",
            margin_bottom="2rem",
        ),
        rx.text("Step-by-step ledger", style={**s.MONO_LABEL, "margin_bottom": "0.6rem"}),
        rx.box(
            rx.hstack(
                receipt_header_cell("STEP"),
                receipt_header_cell("AGENT"),
                receipt_header_cell("MODEL"),
                receipt_header_cell("TOOL CALLS"),
                receipt_header_cell("TOKENS"),
                receipt_header_cell("LATENCY"),
                receipt_header_cell("COST"),
                width="100%",
                border_bottom=f"1px solid {s.COLOR['border_strong']}",
            ),
            *[receipt_row(row) for row in RECEIPT_ROWS],
        ),
        rx.text(
            "Every unit movement above is an append-only ledger entry with a reason "
            "and run ID. If a charge is ever disputed, this table is the answer.",
            style={"font_size": "0.78rem", "color": s.COLOR["ink_faint"], "margin_top": "1.2rem", "max-width": "540px"},
        ),
        active="receipt",
    )
