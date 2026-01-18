from pydantic import BaseModel, Field, field_validator, model_validator


class InputData(BaseModel):
    # точность
    delta: float = Field(..., gt=0, description="Точность итерационного расчёта, МПа")

    # давления и температуры
    res_P: float = Field(..., gt=0, description="Пластовое давление, МПа")
    wh_P: float = Field(..., gt=0, description="Устьевое давление, МПа")
    res_T: float = Field(..., gt=0, description="Пластовая температура, К")
    wh_T: float = Field(..., gt=0, description="Устьевая температура, К")

    # конструкция скважины
    L: float = Field(..., gt=0, description="Длина лифтовой колонны, м")
    d_tcp: float = Field(..., gt=0, description="Внутренний диаметр НКТ, м")
    D_cec: float = Field(..., gt=0, description="Наружный диаметр ЦЛК, м")
    d_cec: float = Field(..., gt=0, description="Внутренний диаметр ЦЛК, м")

    # коэффициенты гидравлического сопротивления
    l_ics: float = Field(..., ge=0, description="Коэф. сопротивления МКП")
    l_tcp: float = Field(..., ge=0, description="Коэф. сопротивления НКТ")
    l_cec: float = Field(..., ge=0, description="Коэф. сопротивления ЦЛК")

    # критические параметры газа
    cr_T: float = Field(..., gt=0, description="Критическая температура газа, К")
    cr_P: float = Field(..., gt=0, description="Критическое давление газа, МПа")

    # коэффициенты фильтрационного сопротивления
    a: float = Field(..., ge=0, description="Линейный коэффициент фильтрационного сопротивления")
    b: float = Field(..., gt=0, description="Квадратичный коэффициент фильтрационного сопротивления")

    # свойства флюидов
    st_r: float = Field(..., gt=0, description="Плотность газа в стандартных условиях, кг/м3")
    rel_r: float = Field(..., gt=0, description="Относительная плотность газа по воздуху")
    liq_r: float = Field(..., gt=0, description="Плотность жидкости, кг/м3")
    sigma: float = Field(..., gt=0, description="Поверхностное натяжение газ–жидкость, Н/м")

    # угол
    alpha_deg: float = Field(..., ge=0, le=90, description="Угол скважина–горизонт, градусы")

    @model_validator(mode="after")
    def check_geometry(self):
        if self.D_cec >= self.d_tcp:
            raise ValueError("Наружный диаметр ЦЛК должен быть меньше внутреннего диаметра НКТ")
        if self.d_cec >= self.D_cec:
            raise ValueError("Внутренний диаметр ЦЛК должен быть меньше наружного")
        return self

    @model_validator(mode="after")
    def check_pressures(self):
        if self.res_P <= self.wh_P:
            raise ValueError("Пластовое давление должно быть больше устьевого")
        return self


class OutputData(BaseModel):
    Q_tcp_min: float = Field(..., ge=0, description="Минимальный дебит НКТ, тыс.м3/сут")
    Q_tcp: float = Field(..., ge=0, description="Фактический дебит НКТ, тыс.м3/сут")

    Q_ics_min: float = Field(..., ge=0, description="Минимальный дебит МКП, тыс.м3/сут")
    Q_ics: float = Field(..., ge=0, description="Фактический дебит МКП, тыс.м3/сут")

    Q_cec_min: float = Field(..., ge=0, description="Минимальный дебит ЦЛК, тыс.м3/сут")
    Q_cec: float = Field(..., ge=0, description="Фактический дебит ЦЛК, тыс.м3/сут")

    wh_P_ics: float = Field(..., ge=0, description="Устьевое давление МКП, МПа")
    wh_P_cec: float = Field(..., ge=0, description="Устьевое давление ЦЛК, МПа")

    choke_needed: bool = Field(..., description="Необходимость установки штуцера")
    choke_d_mm: float | None = Field(None, ge=0, description="Диаметр штуцера, мм")
    choke_capacity: float | None = Field(None, ge=0, description="Пропускная способность штуцера, тыс.м3/сут")

    @model_validator(mode="after")
    def check_choke(self):
        if not self.choke_needed:
            if self.choke_d_mm is not None or self.choke_capacity is not None:
                raise ValueError("Если штуцер не нужен, его параметры должны быть None")
        return self
