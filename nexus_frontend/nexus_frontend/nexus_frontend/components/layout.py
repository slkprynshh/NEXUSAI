import reflex as rx

from .. import styles as s


def nav_link(label: str, href: str, active: bool = False) -> rx.Component:
    return rx.link(
        label,
        href=href,
        style=s.NAV_LINK_ACTIVE if active else s.NAV_LINK,
    )


def top_nav(active: str = "") -> rx.Component:
    return rx.box(
        rx.hstack(
            rx.text(
                "Nexus",
                style={
                    "font_family": s.FONT_DISPLAY,
                    "font_weight": "450",
                    "font_size": "1.15rem",
                    "color": s.COLOR["ink"],
                },
            ),
            rx.spacer(),
            rx.hstack(
                nav_link("Commission", "/", active == "commission"),
                nav_link("Execution", "/execution", active == "execution"),
                nav_link("Report", "/report", active == "report"),
                nav_link("Receipt", "/receipt", active == "receipt"),
                spacing="7",
            ),
            width="100%",
            align="center",
            max_width="920px",
            margin="0 auto",
            padding="1.4rem 2rem",
        ),
        border_bottom=s.HAIRLINE,
        background=s.COLOR["bg"],
        position="sticky",
        top="0",
        z_index="10",
    )


def page_shell(*children, active: str = "") -> rx.Component:
    return rx.box(
        top_nav(active),
        rx.box(
            *children,
            max_width="920px",
            margin="0 auto",
            padding="3.5rem 2rem 6rem 2rem",
        ),
        style=s.PAGE_SHELL,
    )


def eyebrow(text: str) -> rx.Component:
    return rx.text(text, style=s.EYEBROW)
