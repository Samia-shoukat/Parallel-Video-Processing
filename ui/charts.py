"""Plotly charts built only from measured results.

Titles live in the surrounding panel, so the figures carry only data and axes.
"""
import pandas as pd
import plotly.graph_objects as go

from ui.analytics import configuration_label
from ui.theme import COLORS, FONT, MODE_COLORS

GRID = "rgba(46,42,87,.08)"
SHORT = {"parallel": "P", "distributed": "D"}


def _style(figure: go.Figure, height: int) -> go.Figure:
    figure.update_layout(
        height=height, margin=dict(l=4, r=4, t=14, b=4), paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font=dict(family=FONT, size=12, color=COLORS["muted"]),
        hoverlabel=dict(bgcolor=COLORS["card"], bordercolor=COLORS["border"],
                        font_color=COLORS["text"]), showlegend=False)
    figure.update_xaxes(showgrid=False, zeroline=False, automargin=True)
    figure.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True)
    return figure


def _columns(table: pd.DataFrame, column: str, fmt: str, unit: str, best: str = None,
             height: int = 250) -> go.Figure:
    """One column per configuration, coloured by mode; the best one is outlined."""
    full = [configuration_label(r.mode, r.workers) for r in table.itertuples()]
    labels = ["Seq" if r.mode == "sequential" else f"{SHORT[r.mode]}{r.workers}"
              for r in table.itertuples()]
    values = table[column]
    top = None
    if best:
        top = int(values.values.argmin() if best == "min" else values.values.argmax())
    figure = go.Figure(go.Bar(
        x=labels, y=values, text=[format(v, fmt) for v in values], textposition="outside",
        cliponaxis=False, textfont=dict(color=COLORS["text"], size=11), customdata=full,
        marker=dict(color=[MODE_COLORS[m] for m in table["mode"]],
                    opacity=[1.0 if top is None or i == top else 0.62 for i in range(len(table))],
                    line=dict(color=COLORS["text"],
                              width=[1.5 if i == top else 0 for i in range(len(table))]),
                    cornerradius=10),
        hovertemplate="%{customdata}<br>%{y:.2f} " + unit + "<extra></extra>"))
    figure.update_yaxes(range=[0, max(float(values.max()), 1e-9) * 1.18], nticks=5)
    figure.update_layout(bargap=0.34)
    return _style(figure, height)


def execution_time(table) -> go.Figure:
    return _columns(table, "time_s", ".2f", "s", "min", 270)


def speedup(table) -> go.Figure:
    figure = _columns(table, "speedup", ".2f", "x", "max", 270)
    figure.add_hline(y=1.0, line_dash="dot", line_color=COLORS["peach"], line_width=1.5)
    return figure


def throughput(table) -> go.Figure:
    return _columns(table, "throughput_fps", ".1f", "frames/s", "max")


def cpu_utilisation(table) -> go.Figure:
    return _columns(table, "cpu_avg_pct", ".0f", "%")


def memory_usage(table) -> go.Figure:
    return _columns(table, "memory_mb", ".0f", "MB")


def _scaling(table, column: str) -> go.Figure:
    figure = go.Figure()
    # marker shape and dash repeat what colour says, for readers who cannot rely on it
    for mode, symbol, dash in (("parallel", "circle", "solid"),
                               ("distributed", "diamond", "dash")):
        rows = table[table["mode"] == mode].sort_values("workers")
        if len(rows):
            figure.add_trace(go.Scatter(
                x=rows["workers"], y=rows[column], name=mode.title(), mode="lines+markers",
                line=dict(color=MODE_COLORS[mode], width=2.5, dash=dash),
                marker=dict(size=10, symbol=symbol),
                hovertemplate="%{x} worker(s): %{y:.2f}<extra>" + mode.title() + "</extra>"))
    figure.update_xaxes(title="workers", tickvals=sorted(table["workers"].unique()))
    figure.update_yaxes(rangemode="tozero")
    _style(figure, 250)
    figure.update_layout(showlegend=True, margin=dict(t=34),
                         legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom"))
    return figure


def speedup_scaling(table) -> go.Figure:
    figure = _scaling(table, "speedup")
    counts = sorted(table["workers"].unique())
    figure.add_trace(go.Scatter(x=counts, y=counts, name="Ideal", mode="lines",
                                line=dict(color=COLORS["peach"], dash="dot", width=1.5),
                                hovertemplate="ideal at %{x} worker(s): %{y}<extra></extra>"))
    return figure


def efficiency_scaling(table) -> go.Figure:
    return _scaling(table, "efficiency")


def worker_utilisation(summary: pd.DataFrame) -> go.Figure:
    """Share of the processing phase each worker spent on chunks."""
    # short, unique axis names: the process id on a cluster, else the worker's name
    names = ["PID " + w.split("(PID ")[-1].rstrip(")") if " / " in w else w.split(" (")[0]
             for w in summary["worker"]]
    shares = summary["busy_share"] * 100
    figure = go.Figure(go.Bar(
        x=names, y=shares, customdata=summary["worker"], text=[f"{v:.0f}%" for v in shares],
        textposition="outside", cliponaxis=False, textfont=dict(color=COLORS["text"]),
        marker=dict(color=COLORS["primary"], cornerradius=10),
        hovertemplate="%{customdata}<br>busy %{y:.1f}% of processing time<extra></extra>"))
    figure.update_yaxes(range=[0, 118], ticksuffix="%", nticks=5)
    figure.update_layout(bargap=0.45)
    return _style(figure, 220)


def phase_breakdown(process_time: float, merge_time: float) -> go.Figure:
    """Donut of where the execution time went."""
    figure = go.Figure(go.Pie(
        labels=["Processing", "Merge and audio"], values=[process_time, merge_time], hole=0.74,
        sort=False, direction="clockwise", textinfo="none",
        marker=dict(colors=[COLORS["primary"], COLORS["mint"]],
                    line=dict(color=COLORS["card"], width=3)),
        hovertemplate="%{label}: %{value:.2f} s (%{percent})<extra></extra>"))
    _style(figure, 190)
    figure.update_layout(
        showlegend=True, legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.04),
        annotations=[dict(text=f"<b>{process_time + merge_time:.2f} s</b>", x=0.5, y=0.5,
                          showarrow=False, font=dict(size=17, color=COLORS["text"]))])
    return figure


def overview(table: pd.DataFrame) -> go.Figure:
    """One column per execution mode, for the home page."""
    names = [m.title() for m in table["mode"]]
    detail = [configuration_label(r.mode, r.workers) for r in table.itertuples()]
    figure = go.Figure(go.Bar(
        x=names, y=table["time_s"], customdata=detail,
        text=[f"{v:.1f} s" for v in table["time_s"]], textposition="outside", cliponaxis=False,
        textfont=dict(color=COLORS["text"], size=12),
        marker=dict(color=[MODE_COLORS[m] for m in table["mode"]], cornerradius=12),
        hovertemplate="%{customdata}<br>%{y:.2f} s<extra></extra>"))
    figure.update_yaxes(range=[0, float(table["time_s"].max()) * 1.18], nticks=4)
    figure.update_layout(bargap=0.4)
    return _style(figure, 240)
