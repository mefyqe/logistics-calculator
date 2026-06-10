import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

# -------------------- НАСТРОЙКИ СТРАНИЦЫ --------------------
st.set_page_config(page_title="Калькулятор доставки | Китай → РФ",
                   page_icon="🚚", layout="wide")
st.title("🚚 Калькулятор стоимости доставки сборного груза из Китая в Россию")
st.markdown("*Инструмент для транспортно-экспедиторских компаний*")
st.divider()

# -------------------- КУРСЫ ВАЛЮТ --------------------
# Из вашего файла (лист "курс ЦБ")
USD_RUB = 71.7318
CNY_RUB = 10.5831

# -------------------- КОНСТАНТЫ И ТАРИФЫ --------------------
# Объемные коэффициенты
K_RAIL = 500      # кг/м³ (Ж/Д)
K_AIR = 167       # кг/м³ (Авиа)
K_SEA = 1000      # кг/м³ (Море, W/M)
K_LDM = 1850      # кг/LDM (Авто)
TRUCK_WIDTH = 2.4 # м (ширина еврофуры)

# Тарифы из ваших листов
RATES = {
    # LCL RW (Ж/Д прямая)
    "rail_kg_usd": 2.5,       # USD/кг
    "rail_m3_usd": 200,       # USD/м³
    "rail_doc_usd": 50,       # USD/отправка
    
    # AIR (Авиа)
    "air_kg_usd": 5.0,        # USD/кг
    "air_prr_rub": 6.06,      # ПРР, руб/кг
    
    # LTL по LDM (Авто)
    "road_kg_usd": 2.1,       # USD/кг
    "road_doc_usd": 70,       # USD/отправка
    
    # LCL SR (Море+Ж/Д)
    "thc_sea_usd_m3": 40,     # THC море, USD/м³
    "doc_sea_usd": 80,        # Doc fee, USD/отправка
    "multi_rail_usd_m3": 1.9, # Ж/Д плечо, USD/м³
    "multi_sea_usd_kg": 0.8,  # Море плечо, USD/кг
}

# Авиа: фиксированные рублевые сборы
AIR_FIXED = {
    "min_awb": 1481.92,       # Мин за AWB, руб
    "izv_o_prib": 724.95,     # Извещение о прибытии, руб
    "dannye_prilet": 1240.74, # Данные по прилету, руб
}

# Вывоз (довоз)
DOVOZ = {
    "base_20km": 5000,        # Подача + 20 км, руб
    "add_km": 90,             # За доп. км, руб/км
}

# -------------------- ТАМОЖНЯ (из вашего файла) --------------------
# Сетка таможенных сборов (старая, из вашего файла)
FEE_SCHEDULE = [
    (200_000, 1_231),
    (450_000, 2_462),
    (1_200_000, 4_924),
    (2_700_000, 13_541),
    (4_200_000, 18_465),
    (5_500_000, 21_344),
    (10_000_000, 49_240),
    (float('inf'), 73_860),
]

# ТН ВЭД из вашего файла: игрушки
TNVED = {
    "code": "9503 00 210 0",
    "duty": 0.075,  # 7.5%
    "vat": 0.22,    # 22% (у вас 22% для игрушек)
}

# -------------------- ФУНКЦИИ РАСЧЕТА --------------------
def calc_volume(l_m, w_m, h_m, qty):
    return round(l_m * w_m * h_m * qty, 4)

def calc_ldm(l_m, w_m, qty):
    ldm_unit = (l_m * w_m) / TRUCK_WIDTH
    if l_m <= 1.2 and w_m <= 0.8:
        ldm_unit = 0.4
    return round(ldm_unit * qty, 2)

def calc_dovoz(distance_km):
    """Расчет стоимости довоза"""
    if distance_km <= 20:
        return DOVOZ["base_20km"]
    else:
        return DOVOZ["base_20km"] + (distance_km - 20) * DOVOZ["add_km"]

def calc_customs_fee(t_val_rub):
    """Таможенный сбор по сетке из файла"""
    for limit, fee in FEE_SCHEDULE:
        if t_val_rub <= limit:
            return fee

def calc_customs_total(inv_usd, freight_usd, freight_rub=0):
    """Полный расчет таможенных платежей"""
    t_val_rub = (inv_usd + freight_usd) * USD_RUB
    duty = t_val_rub * TNVED["duty"]
    vat = (t_val_rub + duty) * TNVED["vat"]
    fee = calc_customs_fee(t_val_rub)
    total = duty + vat + fee
    return {
        "t_val": round(t_val_rub, 2),
        "duty": round(duty, 2),
        "vat": round(vat, 2),
        "fee": round(fee, 2),
        "total": round(total, 2)
    }

# -------------------- БОКОВАЯ ПАНЕЛЬ --------------------
with st.sidebar:
    st.header("📦 Параметры груза")
    
    weight = st.number_input("Вес брутто (кг)", min_value=0.1, value=1000.0, step=1.0)
    length = st.number_input("Длина места (мм)", min_value=100, value=800, step=10)
    width = st.number_input("Ширина места (мм)", min_value=100, value=1200, step=10)
    height = st.number_input("Высота места (мм)", min_value=100, value=1000, step=10)
    qty = st.number_input("Количество мест", min_value=1, value=1, step=1)
    
    l_m = length / 1000
    w_m = width / 1000
    h_m = height / 1000
    volume = calc_volume(l_m, w_m, h_m, qty)
    st.metric("Объем груза", f"{volume:.3f} м³")
    
    st.divider()
    st.header("🚚 Довоз (вывоз)")
    dovoz_km = st.number_input("Расстояние довоза (км)", min_value=0, value=50, step=1)
    
    st.divider()
    st.header("💰 Стоимость товара")
    invoice_usd = st.number_input("Стоимость товара (USD)", min_value=0.0, value=5000.0, step=100.0)
    
    st.divider()
    st.header("📋 Таможня")
    calc_customs_flag = st.checkbox("Рассчитать таможенные платежи", value=False)

# -------------------- РАСЧЕТЫ --------------------
dovoz_cost = calc_dovoz(dovoz_km)
insurance_rub = invoice_usd * USD_RUB * 0.001  # 0.1% страховка
cost_tovar_rub = invoice_usd * USD_RUB

# 1. Ж/Д прямая (LCL RW)
vw_rail = volume * K_RAIL
cw_rail = max(weight, vw_rail)
cost_rail_kg = cw_rail * RATES["rail_kg_usd"]  # по кг
cost_rail_m3 = volume * RATES["rail_m3_usd"]   # по м³
cost_rail_usd = max(cost_rail_kg, cost_rail_m3) + RATES["rail_doc_usd"]
cost_rail_rub = cost_rail_usd * USD_RUB + dovoz_cost

# 2. Авиа прямая (AIR)
vw_air = volume * K_AIR
cw_air = max(weight, vw_air)
cost_air_usd_fob = cw_air * RATES["air_kg_usd"]
cost_air_usd = max(cost_air_usd_fob, 200)  # мин 200 USD
cost_air_rub = cost_air_usd * USD_RUB
# Терминальная обработка
prr_rub = weight * RATES["air_prr_rub"]
terminal_air = prr_rub + AIR_FIXED["min_awb"] + AIR_FIXED["izv_o_prib"] + AIR_FIXED["dannye_prilet"]
terminal_air = max(terminal_air, AIR_FIXED["min_awb"])  # мин AWB
cost_air_total_rub = cost_air_rub + terminal_air + dovoz_cost

# 3. Авто LTL (LDM)
ldm_total = calc_ldm(l_m, w_m, qty)
vw_road = ldm_total * K_LDM
cw_road = max(weight, vw_road)
cost_road_usd = cw_road * RATES["road_kg_usd"] + RATES["road_doc_usd"]
cost_road_rub = cost_road_usd * USD_RUB + dovoz_cost

# 4. Море+Ж/Д (LCL SR)
cw_sea_multi = max(weight, volume * K_SEA)
cw_rail_multi = max(weight, volume * K_RAIL)
thc_rub = volume * RATES["thc_sea_usd_m3"] * USD_RUB
doc_sea_rub = RATES["doc_sea_usd"] * USD_RUB
f_rail_rub = cw_rail_multi * RATES["multi_rail_usd_m3"] * USD_RUB
f_sea_rub = cw_sea_multi * RATES["multi_sea_usd_kg"] * USD_RUB
cost_multi_rub = thc_rub + doc_sea_rub + f_rail_rub + f_sea_rub + dovoz_cost

# -------------------- ТАБЛИЦА РЕЗУЛЬТАТОВ --------------------
st.header("📊 Результаты расчета (руб.)")

results = [
    {"Маршрут": "🚂 Ж/Д прямая (LCL RW)",
     "Стоимость": cost_rail_rub,
     "Срок (дн)": 25,
     "Оплач. база": f"{cw_rail:.0f} кг"},
    {"Маршрут": "✈️ Авиа прямая (AIR)",
     "Стоимость": cost_air_total_rub,
     "Срок (дн)": 5,
     "Оплач. база": f"{cw_air:.0f} кг"},
    {"Маршрут": "🚛 Авто LTL (LDM)",
     "Стоимость": cost_road_rub,
     "Срок (дн)": 22,
     "Оплач. база": f"{cw_road:.0f} кг (LDM {ldm_total} м)"},
    {"Маршрут": "🚢 Море+Ж/Д (LCL SR)",
     "Стоимость": cost_multi_rub,
     "Срок (дн)": 35,
     "Оплач. база": f"Море: {cw_sea_multi:.0f} кг / ЖД: {cw_rail_multi:.0f} кг"},
]

df = pd.DataFrame(results)

# Подсветка минимальной стоимости
min_cost = df["Стоимость"].min()
def highlight_min(val):
    return 'background-color: #90EE90' if val == min_cost else ''
df_style = df.style.map(highlight_min, subset=["Стоимость"])
st.dataframe(df_style, use_container_width=True, hide_index=True)

# -------------------- ГРАФИК --------------------
fig = go.Figure()
fig.add_trace(go.Bar(
    name="Стоимость (руб.)", x=df["Маршрут"], y=df["Стоимость"],
    text=[f"{x:,.0f} ₽" for x in df["Стоимость"]], textposition="outside",
    marker_color="steelblue"
))
fig.add_trace(go.Scatter(
    name="Срок (дней)", x=df["Маршрут"], y=df["Срок (дн)"],
    yaxis="y2", mode="lines+markers",
    line=dict(color="red", width=3), marker=dict(size=12)
))
fig.update_layout(
    title="Сравнение маршрутов доставки",
    yaxis_title="Стоимость (руб.)",
    yaxis2=dict(title="Срок доставки (дней)", overlaying="y", side="right"),
    template="plotly_white", height=500
)
st.plotly_chart(fig, use_container_width=True)

# Доп. информация
st.metric("Страховка (0.1%)", f"{insurance_rub:,.2f} ₽")
st.metric("Стоимость довоза", f"{dovoz_cost:,.2f} ₽")

# -------------------- ТАМОЖЕННЫЙ БЛОК --------------------
if calc_customs_flag:
    st.divider()
    st.header("🏛️ Таможенные платежи")
    st.caption(f"ТН ВЭД: {TNVED['code']} (игрушки), пошлина {TNVED['duty']*100:.1f}%, НДС {TNVED['vat']*100:.0f}%")
    
    # Таможня для Ж/Д
    customs = calc_customs_total(invoice_usd, cost_rail_usd)
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Таможенная стоимость", f"{customs['t_val']:,.2f} ₽")
    with col2:
        st.metric("Пошлина (7.5%)", f"{customs['duty']:,.2f} ₽")
    with col3:
        st.metric("НДС (22%)", f"{customs['vat']:,.2f} ₽")
    with col4:
        st.metric("Таможенный сбор", f"{customs['fee']:,.2f} ₽")
    
    st.metric("### Итого таможенных платежей", f"{customs['total']:,.2f} ₽")
    
    # Круговая диаграмма
    pie_fig = px.pie(
        names=["Пошлина", "НДС", "Сбор"],
        values=[customs["duty"], customs["vat"], customs["fee"]],
        title="Структура таможенных платежей",
        color_discrete_sequence=px.colors.qualitative.Set2
    )
    pie_fig.update_traces(textposition="inside", textinfo="percent+label+value")
    st.plotly_chart(pie_fig, use_container_width=True)
    
    # Полная себестоимость
    total_full = cost_tovar_rub + cost_rail_rub + customs["total"] + insurance_rub
    st.metric("### 💰 Полная себестоимость (товар + доставка + таможня + страховка)",
              f"{total_full:,.2f} ₽")

# -------------------- ПОДВАЛ --------------------
st.divider()
st.caption("© 2026 | Калькулятор разработан в рамках выпускной квалификационной работы")
st.caption(f"Курс ЦБ: USD = {USD_RUB} руб, CNY = {CNY_RUB} руб")