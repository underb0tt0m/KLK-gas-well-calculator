from dataclasses import dataclass
from typing import Sequence
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from calculator import QminCurve


@dataclass
class PlotHandle:
    fig: Figure
    canvas: FigureCanvasTkAgg


def build_qmin_figure(
    curves: Sequence[QminCurve],
    calc_point: tuple[float, float],
    *,
    title: str = "Зависимость минимального дебита от забойного давления",
    figsize: tuple[float, float] = (7.5, 3.8),
    dpi: int = 100,
) -> Figure:
    fig = Figure(figsize=figsize, dpi=dpi)
    ax = fig.add_subplot(111)

    # кривые по диаметрам
    for c in curves:
        ax.plot(c.q_list, c.p_list, linewidth=2, label=f"{c.d_m * 1000:.1f} мм")

    # расчетная точка
    q0, p0 = calc_point
    ax.plot([q0], [p0], marker="o", linewidth=0, label="Расчетная точка")

    ax.set_ylim(0.2, 9.0)
    ax.set_yticks([y / 10 for y in range(2, 96, 4)])
    ax.set_xticks([x for x in range(0, 550, 50)])
    ax.grid(True)

    ax.set_xlabel("Q, тыс.м3/сут")
    ax.set_ylabel("Pз, МПа")
    ax.set_title(title)

    ax.legend(loc="best", title="Внутренние диаметры НКТ", fontsize=9, title_fontsize=9)

    fig.tight_layout()
    return fig


def init_plot(parent_widget) -> PlotHandle:
    fig = Figure(figsize=(7.5, 3.8), dpi=100)
    canvas = FigureCanvasTkAgg(fig, master=parent_widget)
    widget = canvas.get_tk_widget()
    widget.pack(fill="both", expand=True)
    canvas.draw()
    return PlotHandle(fig=fig, canvas=canvas)


def update_plot(handle: PlotHandle, new_fig: Figure) -> None:
    handle.canvas.figure = new_fig
    handle.fig = new_fig
    handle.canvas.draw()
