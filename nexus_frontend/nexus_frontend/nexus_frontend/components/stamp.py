import reflex as rx

from .. import styles as s


def confidence_ring(verified: rx.Var[int] | int, total: rx.Var[int] | int, size: str = "lg") -> rx.Component:
    """
    The signature element, redesigned: a clean radial progress ring built
    from a CSS conic-gradient, with the verified/total count centered
    inside. Replaces the earlier rotated ink-stamp — same underlying idea
    (visual proof of how much of a report actually checks out), rendered
    with restraint instead of as a decorative flourish.
    """
    is_large = size == "lg"
    dim = "108px" if is_large else "56px"
    verified_v = rx.Var.create(verified)
    total_v = rx.Var.create(total)
    pct = (verified_v / total_v) * 100
    ratio_ok = (verified_v / total_v) >= 0.75

    inner_content = rx.vstack(
        rx.text(
            verified_v.to_string(),
            style={
                "font_family": s.FONT_DISPLAY,
                "font_weight": "450",
                "font_size": "1.7rem" if is_large else "0.95rem",
                "color": s.COLOR["ink"],
                "line_height": "1",
            },
        ),
        rx.text(
            "of " + total_v.to_string(),
            style={
                "font_family": s.FONT_BODY,
                "font_size": "0.68rem" if is_large else "0.55rem",
                "color": s.COLOR["ink_faint"],
            },
        ),
        spacing="0",
        align="center",
        justify="center",
        height="100%",
    )

    ring = rx.box(
        rx.box(
            inner_content,
            style={
                "position": "absolute",
                "inset": "8px" if is_large else "5px",
                "border_radius": "50%",
                "background": s.COLOR["bg"],
                "display": "flex",
                "align_items": "center",
                "justify_content": "center",
            },
        ),
        style={
            "width": dim,
            "height": dim,
            "border_radius": "50%",
            "background": rx.cond(
                ratio_ok,
                "conic-gradient(from 0deg, " + s.COLOR["verified"] + " " + pct.to_string() + "%, " + s.COLOR["border"] + " 0)",
                "conic-gradient(from 0deg, " + s.COLOR["single"] + " " + pct.to_string() + "%, " + s.COLOR["border"] + " 0)",
            ),
            "position": "relative",
        },
    )

    if not is_large:
        return rx.box(ring, display="flex", flex_direction="column", align_items="center")

    return rx.box(
        ring,
        rx.text(
            "claims verified",
            style={
                "font_family": s.FONT_BODY,
                "font_size": "0.72rem",
                "color": s.COLOR["ink_faint"],
                "text_align": "center",
                "margin_top": "0.6rem",
            },
        ),
        display="flex",
        flex_direction="column",
        align_items="center",
    )
