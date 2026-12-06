"""HIF-256: the tab shows the Territoria logo from the bar (Shell.tsx), not the old H."""

from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "apps/platform/web"


def test_the_favicon_draws_the_bar_logo() -> None:
    favicon = (WEB / "public/favicon.svg").read_text()
    assert 'href="/favicon.svg"' in (WEB / "index.html").read_text()
    assert "M20 12h14M50 12h14M42 20v28" in favicon  # the nodes' links, as in Shell.tsx
    assert 'cx="42" cy="58"' in favicon  # the red dot
    assert "prefers-color-scheme:dark" in favicon
