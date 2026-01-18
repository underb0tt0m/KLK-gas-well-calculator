import tkinter as tk
from tkinter import messagebox
from pathlib import Path
from datetime import datetime
import matplotlib
matplotlib.use("TkAgg")

from models import InputData
from calculator import Calculator, CalculationError
from plotter import PlotHandle, build_qmin_figure, init_plot, update_plot

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FONT = "Arial Bold"
SIZE = 11
PY = 9


FIELD_SPECS = [
    ("delta", "Необходимая точность вычисления забойного давления, МПа", "0.000001"),
    ("res_P", "Пластовое давление, МПа", "7.2"),
    ("wh_P", "Устьевое давление, МПа", "5.4"),
    ("res_T", "Пластовая температура, К", "334"),
    ("wh_T", "Устьевая температура, К", "292.7"),
    ("L", "Длина лифтовой колонны, м", "3185"),
    ("l_ics", "Коэффициент гидравлического сопротивления МКП, д.ед.", "0.017"),
    ("l_tcp", "Коэффициент гидравлического сопротивления НКТ, д.ед.", "0.015"),
    ("l_cec", "Коэффициент гидравлического сопротивления ЦЛК, д.ед.", "0.013"),
    ("cr_T", "Критическая температура газа, К", "194.6"),
    ("cr_P", "Критическое давление газа, МПа", "4.72"),
    ("d_tcp", "Внутренний диаметр НКТ, м", "0.089"),
    ("D_cec", "Наружный диаметр ЦЛК, м", "0.0603"),
    ("d_cec", "Внутренний диаметр ЦЛК, м", "0.0521"),
    ("a", "Линейный коэффициент фильтрационного сопротивления, МПа2*сут/тыс.м3", "0.10030534"),
    ("b", "Квадратичный коэффициент фильтрационного сопротивления, МПа2*сут/тыс.м3", "0.0000999"),
    ("st_r", "Плотность газа в стандартных условиях, кг/м3", "0.755"),
    ("rel_r", "Относительная плотность газа по воздуху, д.ед.", "0.574"),
    ("liq_r", "Плотность жидкости, кг/м3", "1009"),
    ("sigma", "Коэффициент поверхностного натяжения газ-жидкость, Н/м", "0.0726"),
    ("alpha_deg", "Угол скважина-горизонт, град.", "90"),
]


RESULT_SPECS = [
    ("Q_tcp_min", "Минимальный дебит в НКТ, тыс.м3/сут"),
    ("Q_tcp", "Фактический дебит в НКТ, тыс.м3/сут"),
    ("Q_ics_min", "Минимальный дебит в МКП, тыс.м3/сут"),
    ("Q_ics", "Фактический дебит в МКП, тыс.м3/сут"),
    ("Q_cec_min", "Минимальный дебит в ЦЛК, тыс.м3/сут"),
    ("Q_cec", "Фактический дебит в ЦЛК, тыс.м3/сут"),
    ("wh_P_ics", "Устьевое давление в МКП, МПа"),
    ("wh_P_cec", "Устьевое давление в ЦЛК, МПа"),
    ("choke_needed", "Необходимость установки штуцера / регулирующего клапана"),
    ("choke_d_mm", "Диаметр штуцера, мм"),
    ("choke_capacity", "Пропускная способность регулирующего клапана, тыс.м3/сут"),
]


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()

        self.title("Ввод данных для расчет КЛК")
        self.geometry("1200x615")
        self.attributes("-fullscreen", True)
        self.bind("<Escape>", self.toggle_fullscreen)

        self.inputs: dict[str, tk.Entry] = {}
        self.results: dict[str, tk.Label] = {}

        self._build_layout()

        self.plot_handle: PlotHandle = init_plot(self.plot_frame)

    def toggle_fullscreen(self, event=None) -> None:
        self.attributes("-fullscreen", not self.attributes("-fullscreen"))

    def _build_layout(self) -> None:
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        left_wrap = 520  # ограничение ширины текста слева

        # ----- LEFT -----
        left_container = tk.Frame(self)
        left_container.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        left_container.grid_rowconfigure(0, weight=1)
        left_container.grid_columnconfigure(0, weight=1)

        canvas = tk.Canvas(left_container, highlightthickness=0)
        canvas.grid(row=0, column=0, sticky="nsew")

        vsb = tk.Scrollbar(left_container, orient="vertical", command=canvas.yview)
        vsb.grid(row=0, column=1, sticky="ns")
        canvas.configure(yscrollcommand=vsb.set)

        left = tk.Frame(canvas)
        left_id = canvas.create_window((0, 0), window=left, anchor="nw")

        def _on_left_configure(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_canvas_configure(event):
            canvas.itemconfigure(left_id, width=event.width)

        left.bind("<Configure>", _on_left_configure)
        canvas.bind("<Configure>", _on_canvas_configure)

        header_in = tk.Label(left, text="Входные данные для расчета", font=(FONT, SIZE + 7), anchor="w")
        header_in.grid(column=0, row=0, columnspan=2, sticky="w", pady=(0, 10))

        for i, (key, label, default) in enumerate(FIELD_SPECS, start=1):
            tk.Label(
                left,
                text=label,
                font=(FONT, SIZE),
                anchor="w",
                justify="left",
                wraplength=left_wrap,
            ).grid(column=0, row=i, sticky="w", pady=PY)

            e = tk.Entry(left, width=14)
            e.grid(column=1, row=i, sticky="e", padx=(10, 0))
            e.insert(0, default)
            self.inputs[key] = e

        left.grid_columnconfigure(0, weight=1)  # текст тянется
        left.grid_columnconfigure(1, weight=0)  # инпут фиксированный

        # ----- RIGHT -----
        right = tk.Frame(self)
        right.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(3, weight=1)

        header_out = tk.Label(right, text="Результаты расчета", font=(FONT, SIZE + 7), anchor="w")
        header_out.grid(column=0, row=0, sticky="w")

        res_frame = tk.Frame(right)
        res_frame.grid(column=0, row=1, sticky="ew", pady=(10, 10))
        res_frame.grid_columnconfigure(0, weight=1)

        for j, (key, label) in enumerate(RESULT_SPECS):
            tk.Label(res_frame, text=label, font=(FONT, SIZE), anchor="w").grid(
                column=0, row=j, sticky="w", pady=2
            )
            v = tk.Label(res_frame, text="-", font=(FONT, SIZE), anchor="e")
            v.grid(column=1, row=j, sticky="e")
            self.results[key] = v

        btn_frame = tk.Frame(right)
        btn_frame.grid(column=0, row=2, sticky="e", pady=(0, 10))

        btn_calc = tk.Button(btn_frame, text="Расчет", font=(FONT, SIZE + 7), bg="white", fg="red",
                             command=self.on_calculate)
        btn_calc.pack(side="left", padx=(0, 10))

        btn_plot = tk.Button(btn_frame, text="Показать график", font=(FONT, SIZE + 7), bg="white", fg="red",
                             command=self.on_show_plot_window)
        btn_plot.pack(side="left")

        self.plot_frame = tk.Frame(right)
        self.plot_frame.grid(column=0, row=3, sticky="nsew")

    def _read_inputs(self) -> InputData:
        raw: dict[str, float] = {}
        for key, entry in self.inputs.items():
            s = entry.get().strip().replace(",", ".")
            try:
                raw[key] = float(s)
            except ValueError:
                raise CalculationError(f"Поле '{key}' содержит не число: {entry.get()!r}")

        # Pydantic валидация
        return InputData(**raw)

    def _set_result(self, key: str, value) -> None:
        if key not in self.results:
            return
        if isinstance(value, bool):
            self.results[key].configure(text=("Есть" if value else "Нет"))
            return
        if value is None:
            self.results[key].configure(text="-")
            return
        if key == "choke_d_mm":
            self.results[key].configure(text=str(round(float(value), 1)))
        else:
            self.results[key].configure(text=str(round(float(value), 3)))

    def on_calculate(self) -> None:
        try:
            data = self._read_inputs()
            calc = Calculator(data)

            out = calc.compute()

            # обновление результатов
            self._set_result("Q_tcp_min", out.Q_tcp_min)
            self._set_result("Q_tcp", out.Q_tcp)
            self._set_result("Q_ics_min", out.Q_ics_min)
            self._set_result("Q_ics", out.Q_ics)
            self._set_result("Q_cec_min", out.Q_cec_min)
            self._set_result("Q_cec", out.Q_cec)
            self._set_result("wh_P_ics", out.wh_P_ics)
            self._set_result("wh_P_cec", out.wh_P_cec)
            self._set_result("choke_needed", out.choke_needed)
            self._set_result("choke_d_mm", out.choke_d_mm)
            self._set_result("choke_capacity", out.choke_capacity)

            # график
            curves, calc_point = calc.qmin_curves()
            fig = build_qmin_figure(curves, calc_point)
            update_plot(self.plot_handle, fig)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            img_path = PROJECT_ROOT / "images" / f"qmin_pz_{ts}.png"
            print(PROJECT_ROOT)
            fig.savefig(img_path, dpi=150, bbox_inches="tight")

        except Exception as e:
            messagebox.showerror("Ошибка расчёта", str(e))

    def on_show_plot_window(self) -> None:
        try:
            win = tk.Toplevel(self)
            win.title("График Qmin–Pз")
            handle = init_plot(win)
            # копируем текущую figure (если есть)
            if self.plot_handle and self.plot_handle.fig:
                update_plot(handle, self.plot_handle.fig)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))


def main() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
