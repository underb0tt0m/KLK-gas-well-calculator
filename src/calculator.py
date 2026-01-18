import math
from dataclasses import dataclass
from models import InputData, OutputData


# --- Константы ---
P_STD_MPA = 0.1013
T_STD_K = 293.0
G = 9.81
PI = math.pi

K_S = 0.03415
K_TETA = 0.01413e-10
K_QMIN = 86.4


class CalculationError(Exception):
    """Любая ошибка расчёта (математика/некорректные входные данные/несходимость)."""


class ConvergenceError(CalculationError):
    """Итерационный расчёт не сошёлся."""


@dataclass(frozen=True)
class QminCurve:
    d_m: float
    q_list: list[float]
    p_list: list[float]


class Calculator:
    def __init__(self, data: InputData):
        self.d = data

    # --------- БАЗОВЫЕ ФУНКЦИИ ---------

    def z_factor(self, P_mpa: float, T_k: float) -> float:
        if P_mpa <= 0 or T_k <= 0:
            raise CalculationError("P и T должны быть > 0.")

        led_T = T_k / self.d.cr_T
        led_P = P_mpa / self.d.cr_P

        base = 0.4 * math.log10(led_T) + 0.73
        if base <= 0:
            raise CalculationError(
                "Некорректные приведенные параметры для расчёта Z (основание степени <= 0)."
            )

        z = (base ** led_P) + 0.1 * led_P
        if not math.isfinite(z) or z <= 0:
            raise CalculationError("Расчёт Z дал некорректное значение.")
        return z

    def gas_density_work(self, P_mpa: float, T_k: float, Z: float) -> float:
        rho = self.d.st_r * P_mpa * T_STD_K / (P_STD_MPA * Z * T_k)
        if not math.isfinite(rho) or rho <= 0:
            raise CalculationError("Плотность газа в рабочих условиях получилась некорректной.")
        return rho

    def q_min(self, gas_r: float, d_m: float, P_mpa: float, T_k: float, Z: float) -> float:
        if d_m <= 0:
            raise CalculationError("Диаметр должен быть > 0.")
        if self.d.liq_r <= gas_r:
            raise CalculationError("liq_r должна быть больше плотности газа в рабочих условиях.")
        if self.d.alpha_deg < 0 or self.d.alpha_deg > 90:
            raise CalculationError("alpha_deg должен быть в диапазоне [0..90].")

        sin_a = math.sin(self.d.alpha_deg / 180.0 * PI)
        denom = (gas_r**2) * (self.d.liq_r - gas_r)
        if denom <= 0:
            raise CalculationError("Некорректное значение знаменателя в расчёте Vmin (плотности).")

        inside = G * self.d.sigma * (self.d.liq_r**2) * sin_a / denom
        if inside < 0:
            raise CalculationError("Подкоренное выражение в расчёте Vmin < 0.")

        v_min = 3.3 * (inside ** 0.25)

        q_min = (
            K_QMIN
            * v_min
            * PI
            * (d_m**2)
            * P_mpa
            * T_STD_K
            / (4.0 * P_STD_MPA * Z * T_k)
            * 1.1
        )

        if not math.isfinite(q_min) or q_min < 0:
            raise CalculationError("Qmin получился некорректным.")
        return q_min

    def q_from_pz(self, Pz_mpa: float) -> float:
        disc = self.d.a**2 + 4.0 * self.d.b * (self.d.res_P**2 - Pz_mpa**2)
        if disc < 0:
            raise CalculationError("Подкоренное выражение в расчёте дебита (Q_P) < 0.")
        q = (-self.d.a + math.sqrt(disc)) / (2.0 * self.d.b)
        if not math.isfinite(q) or q < 0:
            raise CalculationError("Qф получился некорректным.")
        return q

    def pz_iter(
        self,
        Pz_init_mpa: float,
        lambda_hydr: float,
        d_m: float,
        Q_thousand_m3_day: float,
        *,
        max_iter: int = 1000,
    ) -> float:

        if max_iter <= 0:
            raise CalculationError("max_iter должен быть > 0.")
        if d_m <= 0:
            raise CalculationError("Диаметр должен быть > 0.")
        if Q_thousand_m3_day < 0:
            raise CalculationError("Дебит должен быть >= 0.")

        Pz1 = Pz_init_mpa
        if Pz1 <= 0:
            Pz1 = self.d.res_P

        T_avg = (self.d.res_T + self.d.wh_T) / 2.0

        for _ in range(max_iter):
            P_avg = (Pz1 + self.d.wh_P) / 2.0
            Zi = self.z_factor(P_avg, T_avg)

            s = K_S * self.d.rel_r * self.d.L / (Zi * T_avg)
            exp2s = math.exp(2.0 * s)

            teta = K_TETA * lambda_hydr * (Zi**2) * (T_avg**2) * (exp2s - 1.0) / (d_m**5)
            if teta < 0 or not math.isfinite(teta):
                raise CalculationError("teta получилась некорректной.")

            Pz2_sq = (self.d.wh_P**2) * exp2s + teta * (Q_thousand_m3_day**2)
            if Pz2_sq < 0:
                raise CalculationError("Pз^2 получился < 0.")

            Pz2 = math.sqrt(Pz2_sq)

            if abs(Pz2 - Pz1) <= self.d.delta:
                if not math.isfinite(Pz2) or Pz2 <= 0:
                    raise CalculationError("Pз получился некорректным.")
                return Pz2

            Pz1 = Pz2

        raise ConvergenceError(f"Итерация Pз не сошлась за {max_iter} шагов.")

    # --------- ПРИКЛАДНЫЕ РАСЧЁТЫ ---------

    def equivalent_diameter_mkp(self) -> float:
        x1 = (self.d.d_tcp - self.d.D_cec)
        x2 = (self.d.d_tcp**2 - self.d.D_cec**2)
        inside = (x1**3) * x2
        if inside <= 0:
            raise CalculationError("Некорректно считается эквивалентный диаметр (inside <= 0).")
        d_eq = inside ** 0.2
        if not math.isfinite(d_eq) or d_eq <= 0:
            raise CalculationError("Эквивалентный диаметр получился некорректным.")
        return d_eq

    def choke(self, Q_ics_1: float, wh_P_ics: float) -> tuple[bool, float | None, float | None]:
        """
        Возвращает:
          (нужен_штуцер, d_мм или None, c_тыс_м3_сут или None)
        """
        if wh_P_ics <= self.d.wh_P:
            return False, None, None

        dP = wh_P_ics - self.d.wh_P
        if wh_P_ics <= 0 or dP <= 0:
            return False, None, None

        ratio = dP / wh_P_ics
        e = 1.0 - 0.46 * ratio if ratio >= 0.8 else 1.0
        if e <= 0:
            raise CalculationError("Коэффициент e получился <= 0.")

        Zwh = self.z_factor(self.d.wh_P, self.d.wh_T)

        denom = 0.140976 * (wh_P_ics * self.d.wh_P - self.d.wh_P**2)
        if denom <= 0:
            raise CalculationError("Некорректный знаменатель в расчёте диаметра штуцера (denom <= 0).")

        d_fit_m = (
            (Q_ics_1**2 * self.d.rel_r * Zwh * (self.d.wh_T - 273.0)) / denom
        ) ** 0.0238095 / 4

        if not math.isfinite(d_fit_m) or d_fit_m <= 0:
            raise CalculationError("Диаметр штуцера получился некорректным.")

        denom2 = (wh_P_ics - self.d.wh_P) * wh_P_ics
        if denom2 <= 0:
            raise CalculationError("Некорректный знаменатель в расчёте пропускной способности штуцера.")

        c = 0.081 * Q_ics_1 / e * (self.d.st_r * self.d.wh_T / denom2) ** (1.0 / 3.0)
        if not math.isfinite(c) or c <= 0:
            raise CalculationError("Пропускная способность штуцера получилась некорректной.")

        return True, d_fit_m * 1000.0, c  # мм, тыс.м3/сут

    def compute(self) -> OutputData:
        # 1) Z и плотность газа в рабочих условиях на пластовых условиях
        res_Z = self.z_factor(self.d.res_P, self.d.res_T)
        gas_r = self.gas_density_work(self.d.res_P, self.d.res_T, res_Z)

        # 2) НКТ: минимальный дебит + Pз + фактический дебит
        Q_tcp_min = self.q_min(gas_r, self.d.d_tcp, self.d.res_P, self.d.res_T, res_Z)
        Pz_tcp = self.pz_iter(self.d.res_P, self.d.l_tcp, self.d.d_tcp, Q_tcp_min)
        Q_tcp = self.q_from_pz(Pz_tcp)

        # 3) ЦЛК и МКП: минимальные дебиты
        Q_cec_min = self.q_min(gas_r, self.d.d_cec, self.d.res_P, self.d.res_T, res_Z)

        d_eq = self.equivalent_diameter_mkp()
        Q_ics_min = self.q_min(gas_r, d_eq, self.d.res_P, self.d.res_T, res_Z)

        # 4) Фактические дебиты МКП и ЦЛК (через Pз)
        Pz_ics = self.pz_iter(self.d.res_P, self.d.l_ics, d_eq, Q_ics_min)
        Q_ics = self.q_from_pz(Pz_ics)

        Pz_cec = self.pz_iter(self.d.res_P, self.d.l_cec, self.d.d_cec, Q_cec_min)
        Q_cec = self.q_from_pz(Pz_cec)

        # 5) Устьевое давление в МКП
        Q_ics_1 = Q_cec - Q_cec_min  # расход в МКП "сверх минимального" для ЦЛК
        if Q_ics_1 < 0:
            Q_ics_1 = 0.0

        P_avg = (Pz_cec + self.d.wh_P) / 2.0
        T_avg = (self.d.res_T + self.d.wh_T) / 2.0
        Zi = self.z_factor(P_avg, T_avg)
        s = K_S * self.d.rel_r * self.d.L / (Zi * T_avg)
        exp2s = math.exp(2.0 * s)
        teta = K_TETA * self.d.l_ics * (Zi**2) * (T_avg**2) * (exp2s - 1.0) / (d_eq**5)

        inside = (Pz_cec**2 - teta * (Q_ics_1**2)) / exp2s
        if inside < 0:
            # физически/математически не получается посчитать устьевое давление
            raise CalculationError("Не получается рассчитать устьевое давление в МКП (подкоренное < 0).")
        wh_P_ics = math.sqrt(inside)

        # 6) Штуцер
        choke_needed, choke_d_mm, choke_capacity = self.choke(Q_ics_1, wh_P_ics)

        return OutputData(
            Q_tcp_min=Q_tcp_min,
            Q_tcp=Q_tcp,
            Q_ics_min=Q_ics_min,
            Q_ics=Q_ics,
            Q_cec_min=Q_cec_min,
            Q_cec=Q_cec,
            wh_P_ics=wh_P_ics,
            wh_P_cec=self.d.wh_P,
            choke_needed=choke_needed,
            choke_d_mm=choke_d_mm,
            choke_capacity=choke_capacity,
        )

    # --------- ДАННЫЕ ДЛЯ ГРАФИКА ---------

    def qmin_curves(
        self,
        d_tcp_list: list[float] | None = None,
        *,
        p_start: float = 0.1,
        p_stop: float = 10.1,
        p_step: float = 0.1,
    ) -> tuple[list[QminCurve], tuple[float, float]]:
        """
        Возвращает:
          - список кривых Qmin(Pз) для разных диаметров НКТ
          - расчетную точку (Q_tcp, res_P)
        """
        if d_tcp_list is None:
            d_tcp_list = [self.d.d_tcp, 0.1003, 0.113, 0.130, 0.1503, 0.1991]

        seen = set()
        diameters: list[float] = []
        for x in d_tcp_list:
            if x not in seen:
                seen.add(x)
                diameters.append(x)

        curves: list[QminCurve] = []

        out = self.compute()
        calc_point = (out.Q_tcp, self.d.res_P)

        for d_m in diameters:
            q_list: list[float] = []
            p_list: list[float] = []

            p = p_start
            while p < p_stop - 1e-12:
                z = self.z_factor(p, self.d.res_T)
                gas_r = self.gas_density_work(p, self.d.res_T, z)
                qmin = self.q_min(gas_r, d_m, p, self.d.res_T, z)
                q_list.append(qmin)
                p_list.append(p)
                p += p_step

            curves.append(QminCurve(d_m=d_m, q_list=q_list, p_list=p_list))

        return curves, calc_point
