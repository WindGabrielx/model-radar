""""Cosmic" look — the second agreed CSS exception to CLAUDE.md §12 (the first is ui.radar_header).

Everything the theme in .streamlit/config.toml cannot express lives here, in one stylesheet:
- the nebula photo behind every page and the starry sky in the sidebar, both under a dark veil (dark mode only)
- two slow shooting stars behind the content (dark mode only, off for prefers-reduced-motion)
- the planet-horizon photo behind the Overview hero only (container key "cosmic-hero")
- a soft glow only on the few cards that matter (container keys starting "glow-": KPI cards, top-3 picks)
- purple-to-indigo primary buttons and the active sidebar link

Selectors: our own ``.st-key-*`` classes where possible; a few stable data-testid hooks for the app shell, the
active nav link and primary buttons (no CSS-in-JS class names). Delete the ``apply()`` call in streamlit_app.py
to return to the plain theme. Charts are untouched: vendor colours come from the theme palette.
"""
from __future__ import annotations

import streamlit as st


_BASE = """
/* Primary buttons: purple → indigo, soft shadow. Secondary keep the theme's thin border. */
[data-testid="stBaseButton-primary"] {
  background: linear-gradient(135deg, #7652F5 0%, #6366F1 100%);
  border: 1px solid rgba(167, 139, 250, .35);
  box-shadow: 0 4px 14px rgba(118, 82, 245, .28);
  transition: transform .15s ease, box-shadow .15s ease;
}
[data-testid="stBaseButton-primary"]:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 18px rgba(118, 82, 245, .38);
}
/* Active page in the sidebar: purple gradient pill. */
[data-testid="stSidebarNavLink"][aria-current="page"] {
  background: linear-gradient(90deg, rgba(118, 82, 245, .55) 0%, rgba(99, 102, 241, .22) 100%);
}
[data-testid="stSidebarNavLink"] { transition: background .15s ease; }
/* Glow only where it matters: KPI cards and the top-3 picks. */
[class*="st-key-glow-"] {
  background: linear-gradient(160deg, rgba(118, 82, 245, .10) 0%, rgba(21, 23, 45, .35) 60%);
  box-shadow: 0 0 0 1px rgba(167, 139, 250, .10), 0 8px 28px rgba(118, 82, 245, .14);
}
@media (prefers-reduced-motion: reduce) {
  [data-testid="stBaseButton-primary"], [data-testid="stSidebarNavLink"] { transition: none; }
  [data-testid="stBaseButton-primary"]:hover { transform: none; }
}
"""

_BG = "app/static/bg/"   # served by server.enableStaticServing (config.toml); photos supplied by the author

_DARK = """
/* Nebula photo behind every page, under a dark veil that deepens downwards (data sits lower on the page),
   fixed while scrolling. The veil keeps body text above WCAG AA on the brightest part of the photo. */
[data-testid="stApp"] {
  background:
    linear-gradient(180deg, rgba(9, 11, 28, .50) 0%, rgba(9, 11, 28, .76) 38%, rgba(9, 11, 28, .88) 100%),
    url("{bg}nebula.jpg") right top / cover no-repeat,
    #090B1C;
  background-attachment: fixed;
}
[data-testid="stHeader"] { background: transparent; }
/* Shooting stars: two thin streaks on long, staggered cycles (each visible ~2.5 s, then quiet for 10+ s).
   Pseudo-elements of the app shell, behind the content (isolation + z-index -1), never catch the pointer.
   Hidden entirely for prefers-reduced-motion. */
[data-testid="stApp"] { isolation: isolate; }
[data-testid="stApp"]::before, [data-testid="stApp"]::after {
  content: "";
  position: fixed;
  z-index: -1;
  width: 170px;
  height: 1.5px;
  border-radius: 999px;
  background: linear-gradient(90deg, rgba(248, 250, 252, .95) 0%, rgba(167, 139, 250, .45) 35%, rgba(167, 139, 250, 0) 100%);
  filter: drop-shadow(0 0 4px rgba(167, 139, 250, .7));
  transform-origin: left center;
  opacity: 0;
  pointer-events: none;
  animation: amt-meteor 14s linear infinite;
}
[data-testid="stApp"]::before { top: 9%; left: 72%; animation-delay: 3s; }
[data-testid="stApp"]::after { top: 26%; left: 48%; animation-duration: 19s; animation-delay: 10s; }
@keyframes amt-meteor {
  0%   { opacity: 0; transform: translate(0, 0) rotate(-34.7deg); }
  2%   { opacity: 1; }
  15%  { opacity: 0; transform: translate(-520px, 360px) rotate(-34.7deg); }
  100% { opacity: 0; transform: translate(-520px, 360px) rotate(-34.7deg); }
}
@media (prefers-reduced-motion: reduce) {
  [data-testid="stApp"]::before, [data-testid="stApp"]::after { animation: none; display: none; }
}
/* Sidebar: the starry sky, darker than the page so the navigation reads first. */
[data-testid="stSidebar"] {
  background:
    linear-gradient(180deg, rgba(10, 10, 26, .80) 0%, rgba(10, 10, 26, .90) 100%),
    url("{bg}milkyway.jpg") center / cover no-repeat,
    #0A0A1A;
}
/* Expanders sit on a glass panel so their text never lies directly on the stars. */
[data-testid="stExpander"] details {
  background: rgba(21, 23, 45, .62);
  backdrop-filter: blur(6px);
}
/* Overview hero only: the planet horizon, with a dark wash on the left where the title is. */
.st-key-cosmic-hero {
  position: relative;
  min-height: 260px;
  padding: 1.75rem 1.75rem 3.5rem;
  border-radius: 16px;
  overflow: hidden;
  background:
    linear-gradient(90deg, rgba(9, 11, 28, .62) 0%, rgba(9, 11, 28, .18) 50%, rgba(9, 11, 28, 0) 100%),
    url("{bg}horizon.jpg") center 82% / cover no-repeat,
    #090B1C;
  border: 1px solid rgba(167, 139, 250, .22);
  box-shadow: 0 10px 40px rgba(118, 82, 245, .18);
  isolation: isolate;
}
/* Hero sky turning slowly: a star layer (::before) rotates once every 4 min around the planet's centre,
   and ::after repaints the planet half of the photo on top so the stars set behind the planet.
   Both sit behind the hero's title and logos (z-index -1 inside the isolated hero). */
.st-key-cosmic-hero::before, .st-key-cosmic-hero::after {
  content: "";
  position: absolute;
  z-index: -1;
  pointer-events: none;
}
.st-key-cosmic-hero::before {
  left: 50%;
  top: 100%;
  width: 2800px;
  height: 2800px;
  margin: -1400px 0 0 -1400px;
  background:
    radial-gradient(circle at 40px 60px, rgba(237, 233, 254, 1) 0 2.2px, rgba(167, 139, 250, .45) 3.4px, transparent 6px) 0 0 / 211px 211px,
    radial-gradient(circle at 150px 30px, rgba(248, 250, 252, 1) 0 1.8px, rgba(56, 189, 248, .35) 3px, transparent 5px) 0 0 / 157px 157px,
    radial-gradient(circle at 90px 120px, rgba(248, 250, 252, .85) 0 1.3px, transparent 2.2px) 0 0 / 127px 127px,
    radial-gradient(circle at 20px 20px, rgba(248, 250, 252, .6) 0 .9px, transparent 1.5px) 0 0 / 71px 71px;
  opacity: 1;
  will-change: transform;
  animation: amt-sky-turn 240s linear infinite;
}
.st-key-cosmic-hero::after {
  inset: 0;
  background:
    linear-gradient(90deg, rgba(9, 11, 28, .62) 0%, rgba(9, 11, 28, .18) 50%, rgba(9, 11, 28, 0) 100%),
    url("{bg}horizon.jpg") center 82% / cover no-repeat;
  -webkit-mask-image: linear-gradient(180deg, transparent 52%, #000 70%);
  mask-image: linear-gradient(180deg, transparent 52%, #000 70%);
}
@keyframes amt-sky-turn { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) {
  .st-key-cosmic-hero::before { animation: none; }
}
"""


def apply() -> None:
    """Inject the stylesheet. The nebula and hero art only in dark mode (light mode keeps the plain theme)."""
    css = _BASE
    # theme.type can be None before the browser has reported its theme (seen on Community Cloud): treat
    # unknown as dark, the app's look, and skip the photos only when the viewer is known to be in light mode.
    if st.context.theme.type != "light":
        css += _DARK.replace("{bg}", _BG)
    st.html(f"<style>{css}</style>")
