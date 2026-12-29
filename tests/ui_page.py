"""Script run by the UI tests: renders one page. Guarded like app.py, because
spawned worker processes import the entry script again."""
if __name__ == "__main__":
    import importlib

    import streamlit as st

    from ui import state

    state.init()
    importlib.import_module(f"ui.views.{st.session_state['page']}").render()
