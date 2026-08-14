import reflex as rx

config = rx.Config(
    app_name="nexus_frontend",
    backend_port=8001,
    api_url="http://localhost:8001",
    tailwind=None,  # we ship our own token system in styles.py, not Tailwind defaults
)


