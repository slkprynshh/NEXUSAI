"""
NEXUS AI — frontend entry point.

Registers routes. Each route is a thin wrapper around a component in
./components/. State lives in state.py; mock data lives in data/mock.py.
See README.md for how to swap the mock data for a real backend.
"""

import reflex as rx

from . import styles
from .components.commission import commission_page
from .components.execution import execution_page
from .components.receipt import receipt_page
from .components.report import report_page

app = rx.App(
    style=styles.PAGE_SHELL,
    stylesheets=styles.STYLESHEETS,
    show_connection_error=False,
)

app.add_page(commission_page, route="/", title="NEXUS \u00b7 Commission")
app.add_page(execution_page, route="/execution", title="NEXUS \u00b7 Execution")
app.add_page(report_page, route="/report", title="NEXUS \u00b7 Report")
app.add_page(receipt_page, route="/receipt", title="NEXUS \u00b7 Receipt")
