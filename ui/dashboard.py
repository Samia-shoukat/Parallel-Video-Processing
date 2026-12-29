"""Application shell: theme, navigation and system status (launched by app.py)."""
from html import escape

import psutil
import streamlit as st

import config
from execution import distributed
from ui import components as ui, state, theme
from ui.theme import COLORS
from ui.views import architecture, benchmark, home, process
from utils.system_monitor import remove_stale

LOGO = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="150" height="32" viewBox="0 0 150 32">'
    '<rect x="1" y="3" width="28" height="26" rx="9" fill="#7C68D9"/>'
    '<path d="M12 10l9 6-9 6z" fill="#FFFFFF"/>'
    '<text x="38" y="22" font-family="Segoe UI,Arial" font-size="18" font-weight="700" '
    'fill="#2E2A57">FrameGrid</text></svg>')


def system_status() -> None:
    """One status line, with the details folded away."""
    session = st.session_state
    busy = session.get("pending") or session.get("bench_pending")
    video = session.get("video_name", "None")
    rows = [("Logical CPUs", config.LOGICAL_CORES),
            ("Free memory", f"{psutil.virtual_memory().available / 1024 ** 3:.1f} GB"),
            ("Ray runtime", "Running" if distributed.ray.is_initialized() else "Not started"),
            ("Video", video)]
    body = "".join(f'<div class="kv"><span>{label}</span><span title="{escape(str(value))}">'
                   f'{escape(str(value))}</span></div>' for label, value in rows)
    tone = COLORS["warning" if busy else "success"]
    with st.sidebar:
        st.html(f'<div class="sys-line" style="--c:{tone}"><span class="dot"></span>Engine '
                f'<b>{"Working" if busy else "Ready"}</b></div>')
        with st.expander("System details"):
            st.html(body)


def main() -> None:
    st.set_page_config(page_title="FrameGrid · Parallel & Distributed Video Processing",
                       page_icon=":material/movie:", layout="wide")
    theme.inject()
    state.init()
    if "cleaned" not in st.session_state:
        config.TEMP_DIR.mkdir(exist_ok=True)
        remove_stale(config.TEMP_DIR)
        st.session_state["cleaned"] = True
    ui.PAGES.update(
        home=st.Page(home.render, title="Dashboard", icon=":material/home:", default=True),
        process=st.Page(process.render, title="Process video", icon=":material/movie_edit:",
                        url_path="process"),
        benchmark=st.Page(benchmark.render, title="Benchmark", icon=":material/monitoring:",
                          url_path="benchmark"),
        architecture=st.Page(architecture.render, title="Architecture",
                             icon=":material/account_tree:", url_path="architecture"))
    st.logo(LOGO, size="large")
    page = st.navigation(list(ui.PAGES.values()))
    system_status()
    page.run()
