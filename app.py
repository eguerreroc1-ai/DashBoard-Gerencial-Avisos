import os
import json
import unicodedata
from contextvars import ContextVar
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import dash
from dash import Dash, dcc, html, Input, Output, State, ctx, ALL
from home import build_home
from theme import (
    NAVY, NAVY_2, BLUE, BLUE_2, CYAN, GREEN, RED, AMBER, NEUTRAL,
    TEXT, MUTED, GRID, STATUS_COLORS, TIME_COLORS, CTE_COLORS, mix, tint, themed_figure
)

# ============================================================
# DASHBOARD GERENCIAL | PROYECTO AVISOS | EQUIPO 2
# Storytelling: conclusión primero y siete argumentos, de lo general a lo específico.
# Versión 3.2.0: sin scroll en escritorio y accesible (WCAG 2.1 AA).
# Base: registros con marca = normal (2.815 avisos)
# Fecha de corte de los avisos abiertos: 06-may-2023
# ============================================================

app = Dash(__name__, title="Gestión Gerencial de Avisos | Equipo 2",
           suppress_callback_exceptions=True)
server = app.server
# Accesibilidad: idioma del documento en español (lectores de pantalla y traducción).
app.index_string = """<!DOCTYPE html>
<html lang="es">
    <head>
        {%metas%}
        <title>{%title%}</title>
        {%favicon%}
        {%css%}
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
    </body>
</html>"""

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
df = pd.read_csv(os.path.join(BASE_DIR, "data", "avisos.csv"), low_memory=False)
df.columns = [str(c).replace("﻿", "").strip() for c in df.columns]

# Tipificación y limpieza
for c in ["Fecha de aviso", "Fecha de cierre"]:
    df[c] = pd.to_datetime(df[c], errors="coerce")
for c in ["Días abierto", "Prioridad días", "Cumple prioridad días",
          "Cumple prioridad periodos", "Año", "nMes", "Año cierre",
          "Latitud", "Longitud"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
for c in ["Tipo de aviso", "Sector", "Prioridad", "Estado aviso",
          "Tiempo aviso", "Departamento", "Municipio", "CTE", "Mes",
          "Linea", "Torre", "marca"]:
    df[c] = df[c].fillna("Sin dato").astype(str).str.strip()

# Los textos originales se conservan; las columnas auxiliares solo facilitan filtros y análisis.
df["Descripción"] = df["Descripción"].fillna("").astype(str).str.strip()
df["Textocódproblem"] = df["Textocódproblem"].fillna("").astype(str).str.strip()
df["Problema análisis"] = df["Textocódproblem"].replace({"": "Sin clasificación"})

def classify_description(value):
    """Clasificación exploratoria, mutuamente excluyente y basada en palabras clave visibles."""
    t = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode("ascii").casefold().strip()
    if not t:
        return "Sin descripción"
    rules = [
        ("Gestiones y relacionamiento", ("negoci", "tramite", "propiet", "policiv", "macro", "permiso", "acuerdo", "relacionamiento")),
        ("Vegetación y arbolado", ("veget", "arbol", "eucalipto", "pino", "saman", "tala", "poda", "descop", "bosque")),
        ("Construcciones y ocupaciones", ("constru", "vivienda", "caseta", "ramada", "portada", "tanque", "invernadero", "cerca", "invasion")),
        ("Obras, terreno y mantenimiento", ("obra", "mejoramiento", "mantenimiento", "repar", "adecu", "talud", "terreno", "desliz", "instal", "interven")),
        ("Inspección y seguimiento", ("inspecc", "visita", "verific", "seguimiento", "revis", "levantamiento", "diagnost")),
    ]
    for label, terms in rules:
        if any(term in t for term in terms):
            return label
    return "Otras actividades / por revisar"

df["Grupo descripción"] = df["Descripción"].map(classify_description)


def _add_story_columns(frame):
    """Columnas auxiliares del storytelling (no modifican los campos fuente)."""
    closed = frame["Estado aviso"].eq("Cerrado")
    frame["Año cierre real"] = frame["Fecha de cierre"].dt.year.where(closed)
    frame["Origen cierre"] = np.where(~closed, "Pendiente",
                                      np.where(frame["Año cierre real"].eq(frame["Año"]),
                                               "Mismo año", "Años anteriores"))
    plazo = pd.to_numeric(frame["Prioridad días"], errors="coerce")
    # Año objetivo: año de la fecha límite (fecha de aviso + plazo de la prioridad), como en el notebook.
    frame["Fecha objetivo"] = frame["Fecha de aviso"] + pd.to_timedelta(plazo.fillna(0), unit="D")
    frame["Año objetivo"] = frame["Fecha objetivo"].dt.year
    # Veces que se consumió el plazo: 1 = se agotó exactamente; 2 = se tardó el doble.
    frame["Uso del plazo"] = frame["Días abierto"] / plazo.where(plazo > 0)
    # Condición: código problema cuando existe; si no, grupo inferido de la descripción («≈»).
    code = frame["Textocódproblem"].str.strip().str.rstrip(".").str.strip()
    frame["Condición análisis"] = np.where(code.ne(""), code, "≈ " + frame["Grupo descripción"])
    frame["Fuente condición"] = np.where(code.ne(""), "Código problema", "Descripción agrupada")
    return frame


df = _add_story_columns(df)
df["marca"] = df["marca"].str.lower()
# Copia completa (incluye extremos y escasos) para el capítulo de datos atípicos.
df_all = df.copy()

# Alcance del plan de trabajo: marca = normal
df = df[df["marca"].eq("normal")].copy()
df["Mes fecha"] = df["Fecha de aviso"].dt.to_period("M").dt.to_timestamp()
df["Mes cierre fecha"] = df["Fecha de cierre"].dt.to_period("M").dt.to_timestamp()
df["Pendiente situación"] = np.where(
    df["Estado aviso"].eq("Abierto"),
    np.where(df["Tiempo aviso"].eq("Atrasado"), "Pendiente vencido",
             np.where(df["Tiempo aviso"].eq("A tiempo"), "Pendiente dentro del plazo", "Pendiente sin clasificación")),
    "No aplica"
)
# Número de torre para ordenar el trazado de cada línea (T4, T120-V, T88A → 4, 120, 88)
df["Torre n"] = pd.to_numeric(df["Torre"].str.extract(r"(\d+)")[0], errors="coerce")

AGE_BINS = [-1, 90, 365, 730, 1460, 100000]
AGE_LABELS = ["0–90 días", "91–365 días", "1–2 años", "2–4 años", "Más de 4 años"]
df["Antigüedad"] = pd.cut(df["Días abierto"], bins=AGE_BINS, labels=AGE_LABELS).astype(str)

# Cuadrilla = sector operativo (la base no trae un campo de cuadrilla; cada sector
# es atendido por su cuadrilla). Se rotula con su municipio más frecuente.
def _mode_txt(s):
    m = s[s.ne("Sin dato")].mode()
    return m.iat[0] if not m.empty else ""

SECTOR_LABEL = {sec: (f"{sec} · {town}" if town else sec)
                for sec, town in df.groupby("Sector")["Municipio"].agg(_mode_txt).items()}

# Datos atípicos: límite de Tukey (Q3 + 1,5·IQR) de los días al cierre por prioridad.
PRIORITY_DAYS = df_all.groupby("Prioridad")["Prioridad días"].median().to_dict()
_q = (df[df["Estado aviso"].eq("Cerrado")].groupby("Prioridad")["Días abierto"]
      .quantile([.25, .75]).unstack())
OUTLIER_LIMIT = (_q[0.75] + 1.5 * (_q[0.75] - _q[0.25])).to_dict()
_ext = df_all["marca"].eq("extremo")
EXTREME_MIN_DAYS = int(df_all.loc[_ext, "Días abierto"].min()) if _ext.any() else 0
df_all["Clase dato"] = np.select(
    [_ext, df_all["marca"].eq("escaso"),
     df_all["marca"].eq("normal") & (df_all["Días abierto"] > df_all["Prioridad"].map(OUTLIER_LIMIT))],
    ["Extremo (fuera de la base)", "Escaso (fuera de la base)", "Atípico dentro de la base"],
    default="Normal")

YEARS = sorted(df["Año"].dropna().astype(int).unique().tolist())
PRIORITY_ORDER = ["Mes", "Trimestre", "Semestre", "Año", "Dos años", "Tres años", "Seis años"]
URGENT_PRIOS = ["Mes", "Trimestre"]
LONG_PRIOS = ["Dos años", "Tres años", "Seis años"]

# ------------------------------------------------------------
# Contexto y meta únicos para todo el tablero
# ------------------------------------------------------------
META_SLA = 80.0          # % mínimo de avisos cerrados dentro del plazo
BANDA_ALERTA = 20.0      # entre (meta − 20) y la meta = advertencia
FECHA_CORTE = "06-may-2023"
PERIODO = "ene-2011 – may-2023"
PARTIAL_YEAR = 2023      # año incompleto (avisos hasta mayo)
MIN_CERRADOS_LINEA = 10  # cierres mínimos para evaluar una línea

# Escalas ordinales (sin colores semánticos): más oscuro = más urgente / más antiguo
PRIORITY_COLORS = {p: mix(NAVY, tint(CYAN, 0.55), i / (len(PRIORITY_ORDER) - 1))
                   for i, p in enumerate(PRIORITY_ORDER)}
AGE_COLORS = {lbl: mix(tint(CYAN, 0.55), NAVY, i / (len(AGE_LABELS) - 1))
              for i, lbl in enumerate(AGE_LABELS)}


def sla_color(rate):
    """Color semántico único para cualquier tasa de cumplimiento."""
    if rate is None or pd.isna(rate):
        return NEUTRAL
    if rate >= META_SLA:
        return GREEN
    if rate >= META_SLA - BANDA_ALERTA:
        return AMBER
    return RED


def sla_kind(rate):
    return {GREEN: "ok", AMBER: "warning", RED: "danger"}.get(sla_color(rate), "info")


def fmt_int(v):
    try: return f"{int(round(float(v))):,}".replace(",", ".")
    except Exception: return "0"

def fmt_pct(v):
    try:
        if pd.isna(v): return "—"
        return f"{float(v):.1f}%".replace(".", ",")
    except Exception: return "—"

def fmt_pts(delta):
    try:
        if pd.isna(delta): return "—"
        return f"{float(delta):+.1f} pts".replace(".", ",")
    except Exception: return "—"

def fmt_dec(v, decimals=1, sign=False):
    try:
        if pd.isna(v): return "—"
        return (f"{float(v):+.{decimals}f}" if sign else f"{float(v):.{decimals}f}").replace(".", ",")
    except Exception: return "—"

def pct(num, den):
    return num / den * 100 if den else np.nan

def _norm(text):
    """Normaliza nombres (sin tildes ni mayúsculas) para cruzar catálogos."""
    t = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in t if not unicodedata.combining(ch)).casefold().strip()

def options(col):
    vals = sorted(df[col].dropna().astype(str).unique().tolist())
    return [{"label": x, "value": x} for x in vals if x and x.lower() not in {"sin dato", "nan", "none", ""}]

def left_margin_for(labels, font_px=12, minimum=60):
    """
    Margen izquierdo (px) suficiente para el nombre de categoría más largo de
    un eje horizontal, de modo que ninguna etiqueta salga del recuadro.
    """
    longest = max((len(str(x)) for x in labels), default=0)
    return int(max(minimum, longest * font_px * 0.62 + 24))

def base_layout(fig, height=310, legend=True):
    fig.update_layout(
        # Altura fluida: la gráfica ocupa el alto que le deja la tarjeta (CSS),
        # por eso dos gráficas caben en la pantalla sin hacer scroll.
        height=None, autosize=True,
        margin=dict(l=14, r=14, t=24, b=48),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans, Arial, sans-serif", color=TEXT, size=12),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02,
                    xanchor="left", x=0, font=dict(size=11, color=TEXT)),
        hoverlabel=dict(font=dict(family="DM Sans, Arial, sans-serif", size=13)),
        clickmode="event+select",
        transition_duration=300
    )
    fig.update_xaxes(showgrid=False, zeroline=False, automargin=True,
                     tickfont=dict(size=11, color=TEXT), title_font=dict(size=12, color=TEXT))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True,
                     tickfont=dict(size=11, color=TEXT), title_font=dict(size=12, color=TEXT))
    for trace in fig.data:
        if getattr(trace, "text", None) is not None:
            try:
                trace.textfont = dict(size=12, color=TEXT)
            except Exception:
                pass
    for ann in fig.layout.annotations or []:
        if ann.font is None or ann.font.size is None or ann.font.size < 13:
            ann.font = dict(size=14, color=NAVY)
    return fig

def labels_clear_of_meta(fig, categories, values, labels, meta, axis_max, orientation="v"):
    """
    Evita que la línea punteada de la meta atraviese las etiquetas de las barras.

    Una etiqueta exterior ocupa el tramo inmediatamente posterior al final de la
    barra. Si la barra termina justo antes de la meta, ese tramo cruza la línea.
    En esos casos:
      - la etiqueta se escribe dentro de la barra (blanca, en su extremo), o
      - si la barra es demasiado corta, se escribe justo después de la línea.
    Debe llamarse después de base_layout(), que fija el estilo de las anotaciones.
    """
    window = axis_max * (0.10 if orientation == "v" else 0.16)
    positions = []
    for cat, v, lab in zip(categories, values, labels):
        if pd.isna(v) or not (meta - window < v < meta):
            positions.append("outside")
        elif v >= window * 1.15:
            positions.append("inside")
        else:
            positions.append("none")
            if orientation == "v":
                fig.add_annotation(x=cat, y=meta, text=lab, showarrow=False,
                                   yanchor="bottom", yshift=3,
                                   font=dict(size=13, color=TEXT))
            else:
                fig.add_annotation(x=meta, y=cat, text=lab, showarrow=False,
                                   xanchor="left", xshift=5,
                                   font=dict(size=13, color=TEXT))
    fig.update_traces(
        textposition=positions, insidetextanchor="end", textangle=0,
        insidetextfont=dict(family="DM Sans, Arial, sans-serif", size=12, color="white"),
        selector=dict(type="bar")
    )
    return fig

def meta_line(fig, value, orientation="v"):
    """
    Línea punteada de la meta dibujada POR ENCIMA de las barras.
    Un trazo blanco debajo le da contraste sobre cualquier color de barra.
    """
    add = fig.add_hline if orientation == "v" else fig.add_vline
    key = "y" if orientation == "v" else "x"
    add(**{key: value}, line_color="rgba(255,255,255,0.85)", line_width=4, layer="above")
    add(**{key: value}, line_color=NAVY, line_dash="dash", line_width=2, opacity=.85, layer="above")
    return fig

def meta_label_above_line(fig, categories, values, meta):
    """
    Rótulo de la meta justo encima de la línea, sobre la última barra (o la
    primera, si la última supera la meta y su etiqueta ocuparía ese espacio).
    """
    vals = list(values)
    if vals and pd.notna(vals[-1]) and vals[-1] < meta:
        x, anchor = 1, "right"
    elif vals and pd.notna(vals[0]) and vals[0] < meta:
        x, anchor = 0, "left"
    else:
        return meta_label_outside(fig, meta, "v")
    fig.add_annotation(xref="paper", yref="y", x=x, y=meta, text=f"Meta {meta:.0f} %",
                       showarrow=False, xanchor=anchor, yanchor="bottom", yshift=4,
                       font=dict(family="DM Sans, Arial, sans-serif", size=13, color=NAVY))
    return fig

def meta_label_outside(fig, meta, orientation="v", text=None):
    """Rótulo de la meta fuera del área de datos, para que no tape barras ni puntos."""
    text = text or f"Meta<br>{meta:.0f} %"
    if orientation == "v":
        fig.add_annotation(xref="paper", yref="y", x=1, y=meta, text=text, showarrow=False,
                           xanchor="left", yanchor="middle", xshift=6, align="left",
                           font=dict(family="DM Sans, Arial, sans-serif", size=13, color=NAVY))
    else:
        fig.add_annotation(xref="x", yref="paper", x=meta, y=1, text=text, showarrow=False,
                           xanchor="center", yanchor="bottom", yshift=2,
                           font=dict(family="DM Sans, Arial, sans-serif", size=13, color=NAVY))
    return fig

def empty_fig(msg="No hay datos para los filtros seleccionados"):
    fig = go.Figure()
    fig.add_annotation(text=msg, x=.5, y=.5, xref="paper", yref="paper", showarrow=False,
                       font=dict(size=13, color=MUTED))
    fig.update_xaxes(visible=False); fig.update_yaxes(visible=False)
    return base_layout(fig, 260, False)

def kpi(label, value, detail="", kind="info", text_value=False):
    value_class = "kpi-value kpi-value-text" if text_value else "kpi-value"
    full = f"{str(label).capitalize()}: {value}" + (f". {detail}" if detail else "")
    return html.Div([
        html.Div(label, className="kpi-label", **{"aria-hidden": "true"}),
        html.Div(value, className=value_class, **{"aria-hidden": "true"}),
        html.Div(detail, className="kpi-delta", **{"aria-hidden": "true"}),
        html.Span(full, className="sr-only"),
    ], className=f"kpi-card {kind}", title=full)

# Modo de color de la petición en curso ("light" | "dark"). Lo fija render_page.
CURRENT_THEME = ContextVar("current_theme", default="light")

# Identificadores únicos por página para enlazar título y descripción de cada gráfica.
CARD_SEQ = ContextVar("card_seq", default=None)

def _next_card_id():
    seq = CARD_SEQ.get()
    if seq is None:
        seq = [0]
        CARD_SEQ.set(seq)
    seq[0] += 1
    return f"card-{seq[0]}"

# Gráficas cuyo tooltip se normaliza a fondo claro y texto oscuro.
# El alcance se limita a las 12 visualizaciones solicitadas; no altera datos,
# series, colores de las barras ni interacciones.
LIGHT_TOOLTIP_CHARTS = {
    "cap-year",       # Cerrar más no fue cerrar mejor
    "resolved",       # Ningún año resolvió en su año objetivo
    "prio-use",       # Lo urgente llega tarde
    "prio-assign",    # Mala asignación
    "prio-heat",      # Año con más cierres atrasados / prioridad
    "y-comp",         # Caída del cumplimiento
    "y-seg",          # Desglose mensual del año crítico
    "zone-heat",      # Cuadrillas durante 2014–2016
    "rank-sector",    # 28 de 28 cuadrillas bajo la meta
    "cap-sector",     # 15 de 15 cuadrillas con carga baja
    "cond-year",      # Condiciones críticas en el año
    "cond-zone",      # Condiciones críticas en la zona
}


def card(title, fig, summary="", chart_key=None):
    fig = themed_figure(fig, CURRENT_THEME.get())
    if chart_key in LIGHT_TOOLTIP_CHARTS:
        # Plotly controla el fondo y la tipografía del tooltip desde el layout.
        # Se aplica después del tema para conservar el mismo contraste en ambos modos.
        fig.update_layout(hoverlabel=dict(
            bgcolor="#FFFFFF",
            bordercolor="#DCE4F0",
            font=dict(family="DM Sans, Arial, sans-serif", color="#1A2540", size=13),
        ))
    graph_kwargs = {"figure": fig, "config": {"displayModeBar": False, "responsive": True}}
    if chart_key:
        graph_kwargs["id"] = {"type": "interactive-chart", "id": chart_key}
    card_class = "chart-card" + (f" chart-{chart_key}" if chart_key else "")
    uid = _next_card_id()
    figure_label = f"Gráfica: {title}"
    return html.Section([
        html.H2(title, className="chart-title", title=title, id=f"{uid}-t"),
        # Contenedor propio: la gráfica se ajusta a él (ver .chart-graph en el CSS).
        # role="figure" + aria-label: los lectores de pantalla anuncian qué muestra.
        html.Div(dcc.Graph(**graph_kwargs), className="chart-graph", role="figure",
                 **({"aria-label": figure_label, "aria-describedby": f"{uid}-s"} if summary
                    else {"aria-label": figure_label})),
        # Lectura de la gráfica: se recorta a dos líneas, pero al enfocarla (Tab) o pasar
        # el cursor se muestra completa.
        html.P(summary, className="chart-subtitle", title=summary, id=f"{uid}-s", tabIndex=0)
        if summary else None
    ], className=card_class, **{"aria-labelledby": f"{uid}-t"})

def charts_row(*cards):
    """Fila de gráficas que ocupa todo el alto disponible (máximo dos por vista)."""
    cards = [c for c in cards if c is not None]
    cls = "charts-2col fit" + (" single" if len(cards) == 1 else "")
    return html.Div(cards, className=cls)

def view_tabs(page_id, views):
    """
    Reparte el contenido de una página en vistas de pantalla completa (dos
    gráficas cada una). Regla de diseño: cada vista cabe en el alto del
    navegador, así que no hay scroll; para ver más, se cambia de pestaña.
    La pestaña activa se conserva al cambiar filtros (persistence).
    """
    views = [v for v in views if v is not None]
    return dcc.Tabs(
        id=f"tabs-{page_id}", value=views[0][1],
        persistence=True, persistence_type="session",
        className="view-tabs", parent_className="view-tabs-wrap",
        content_className="view-content",
        children=[
            dcc.Tab(label=label, value=value, className="view-tab",
                    selected_className="view-tab--selected",
                    children=html.Div(content, className="view-body"))
            for label, value, content in views
        ])

def active_filters_banner(years, types, depts, prios, extra):
    """Chips compactos con los filtros activos (barra superior + clics en gráficas)."""
    chips = []
    if years: chips.append(f"Años: {', '.join(map(str, years))}")
    if types: chips.append(f"Tipo: {', '.join(types)}")
    if depts: chips.append(f"Depto: {', '.join(depts)}")
    if prios: chips.append(f"Prioridad: {', '.join(prios)}")
    if extra:
        if extra.get("estado"):     chips.append(f"Estado: {extra['estado']}")
        if extra.get("tiempo"):     chips.append(f"Plazo: {extra['tiempo']}")
        if extra.get("pend_sit"):   chips.append(f"Situación: {extra['pend_sit']}")
        if extra.get("antiguedad"): chips.append(f"Antigüedad: {extra['antiguedad']}")
        if extra.get("linea"):      chips.append(f"Línea: {extra['linea']}")
        if extra.get("problema"):   chips.append(f"Condición: {extra['problema']}")
        if extra.get("desc_group"): chips.append(f"Actividad: {extra['desc_group']}")
        if extra.get("sector"):     chips.append(f"Cuadrilla: {SECTOR_LABEL.get(extra['sector'], extra['sector'])}")
        if extra.get("condicion"):  chips.append(f"Condición: {extra['condicion']}")
        if extra.get("anio_cierre"): chips.append(f"Año en foco: {extra['anio_cierre']}")

    if not chips:
        return html.Div()
    return html.Div(
        [html.Span("Filtros activos", className="chips-label",
                   title="Vuelve a hacer clic en la gráfica o usa «Restablecer» para quitarlos")]
        + [html.Span(c, className="chip", title=c) for c in chips],
        className="filter-chips", role="status", **{"aria-label": "Filtros activos: " + "; ".join(chips)})

def header(title, subtitle, years=None, types=None, depts=None, prios=None, extra=None):
    context = (f"Periodo analizado: {PERIODO} · Corte de avisos abiertos: {FECHA_CORTE} · "
               f"Base: marca = normal (se excluyen registros extremos y escasos; ver capítulo 6) · "
               f"Meta de cumplimiento: ≥ {META_SLA:.0f} % de cierres dentro del plazo · "
               f"Cuadrilla = sector operativo que atiende el aviso")
    return html.Div([
        html.Div([
            html.Div([
                html.Div([
                    html.H1(title, className="page-title"),
                    html.Span("ⓘ", className="info-dot", title=context, tabIndex=0, role="note",
                              **{"aria-label": "Contexto del análisis: " + context}),
                ], className="page-title-row"),
                html.Div(subtitle, className="page-subtitle", title=subtitle) if subtitle else None,
            ], className="page-header-text"),
            active_filters_banner(years, types, depts, prios, extra),
        ], className="page-heading-row"),
    ], className="page-header")

def filter_data(years=None, types=None, depts=None, prios=None, extra=None):
    d = df.copy()
    if years: d = d[d["Año"].isin(years)]
    if depts: d = d[d["Departamento"].isin(depts)]
    if types: d = d[d["Tipo de aviso"].isin(types)]
    if prios: d = d[d["Prioridad"].isin(prios)]
    if extra:
        if extra.get("estado"):
            d = d[d["Estado aviso"].eq(extra["estado"])]
        if extra.get("tiempo"):
            d = d[d["Tiempo aviso"].eq(extra["tiempo"])]
        if extra.get("pend_sit"):
            d = d[d["Pendiente situación"].eq(extra["pend_sit"])]
        if extra.get("antiguedad"):
            d = d[d["Antigüedad"].eq(extra["antiguedad"])]
        if extra.get("linea"):
            d = d[d["Linea"].eq(extra["linea"])]
        if extra.get("problema"):
            d = d[d["Problema análisis"].eq(extra["problema"])]
        if extra.get("desc_group"):
            d = d[d["Grupo descripción"].eq(extra["desc_group"])]
        if extra.get("sector"):
            d = d[d["Sector"].eq(extra["sector"])]
        if extra.get("condicion"):
            d = d[d["Condición análisis"].eq(extra["condicion"])]
        # «anio_cierre» no filtra: solo elige el año que se segmenta (año en foco).
    return d

def filter_all(years=None, types=None, depts=None, prios=None):
    """Filtros globales sobre la base completa (incluye extremos y escasos)."""
    a = df_all
    if years: a = a[a["Año"].isin(years)]
    if depts: a = a[a["Departamento"].isin(depts)]
    if types: a = a[a["Tipo de aviso"].isin(types)]
    if prios: a = a[a["Prioridad"].isin(prios)]
    return a


# Funciones conservadas de la versión anterior
def _year_label(y):
    return f"{int(y)}*" if int(y) == PARTIAL_YEAR else str(int(y))


def territory_kpis(d):
    """KPI de la página Territorio y red."""
    lines = build_line_stats(d)
    evaluated = lines[lines["Cerrados"] >= MIN_CERRADOS_LINEA] if not lines.empty else lines
    n_eval = len(evaluated)
    under = int((evaluated["Cumplimiento"] < META_SLA).sum()) if n_eval else 0

    closed = d[d["Estado aviso"].eq("Cerrado")]
    def cte_rate(name):
        c = closed[closed["CTE"].eq(name)]
        return pct(int(c["Tiempo aviso"].eq("A tiempo").sum()), len(c)), len(c)
    centro, n_c = cte_rate("Centro")
    suroc, n_s = cte_rate("Suroccidente")

    opened = d[d["Estado aviso"].eq("Abierto")]
    venc = opened[opened["Tiempo aviso"].eq("Atrasado") & opened["Torre"].ne("Sin dato")]
    towers_venc = venc[["Linea", "Torre"]].drop_duplicates().shape[0]

    dept_name, dept_detail = "—", "Sin pendientes suficientes"
    od = opened[opened["Departamento"].ne("Sin dato")].groupby("Departamento")["Tiempo aviso"].agg(
        n="size", late=lambda s: int(s.eq("Atrasado").sum()))
    od = od[od["n"] >= 10]
    if not od.empty:
        od["pct"] = od["late"] / od["n"] * 100
        dept_name = od["pct"].idxmax()
        dept_detail = f"{fmt_pct(od['pct'].max())} de sus {fmt_int(od.loc[dept_name, 'n'])} pendientes vencidos"

    return [
        kpi("LÍNEAS BAJO LA META", f"{under} de {n_eval}",
            f"Líneas con ≥ {MIN_CERRADOS_LINEA} cierres evaluables",
            "danger" if n_eval and under / n_eval > .5 else ("warning" if under else "ok")),
        kpi("CUMPLIMIENTO CTE CENTRO", fmt_pct(centro),
            f"{fmt_pts(centro - META_SLA)} vs meta · {fmt_int(n_c)} cierres", sla_kind(centro)),
        kpi("CUMPLIMIENTO CTE SUROCCIDENTE", fmt_pct(suroc),
            f"{fmt_pts(suroc - META_SLA)} vs meta · {fmt_int(n_s)} cierres", sla_kind(suroc)),
        kpi("TORRES CON VENCIDOS", fmt_int(towers_venc),
            f"{fmt_int(len(venc))} avisos vencidos con torre identificada", "danger" if towers_venc else "ok"),
        kpi("DEPARTAMENTO MÁS CRÍTICO", dept_name, dept_detail, "danger", text_value=True),
        kpi("MUNICIPIOS CON PENDIENTES", fmt_int(opened["Municipio"].replace("Sin dato", np.nan).nunique()),
            f"de {fmt_int(d['Municipio'].replace('Sin dato', np.nan).nunique())} municipios con avisos", "info"),
    ]


# ============================================================
# STORYTELLING — cálculos compartidos
# Cada página responde una pregunta de gestión. Los títulos y textos de
# las gráficas se calculan con los filtros vigentes, de modo que la
# historia se mantiene coherente al filtrar.
# ============================================================

CUT_TS = pd.Timestamp("2023-05-06")      # corte de los avisos abiertos
MIN_CIERRES_ANIO = 30                    # cierres mínimos para comparar años
MIN_CIERRES_ZONA = 25                    # cierres mínimos para evaluar una cuadrilla
CAIDA_RELEVANTE = 15.0                   # pts de caída interanual que se señalan
MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
            "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
RISK_TERMS = ("peligros", "riesgo", "colapso", "inminente")
EXTERNAL_TERMS = ("relacionamiento", "no permite", "propietar", "permiso", "gestiones")
SEMANTIC_SCALE = [[0.0, RED], [0.6, AMBER], [0.8, GREEN], [1.0, GREEN]]


def closed_of(d):
    return d[d["Estado aviso"].eq("Cerrado")]


def opened_of(d):
    return d[d["Estado aviso"].eq("Abierto")]


def ontime(s):
    """% a tiempo de una serie 'Tiempo aviso'."""
    return pct(int(s.eq("A tiempo").sum()), len(s))


def _cd(*cols):
    """customdata con tipos mixtos (texto y números) para Plotly."""
    return [list(row) for row in zip(*[list(c) for c in cols])]


def _short(text, limit=38):
    text = str(text)
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def _corr(x, y):
    x = pd.to_numeric(pd.Series(x), errors="coerce")
    y = pd.to_numeric(pd.Series(y), errors="coerce")
    ok = x.notna() & y.notna()
    if ok.sum() < 3 or x[ok].std() == 0 or y[ok].std() == 0:
        return np.nan
    return float(np.corrcoef(x[ok], y[ok])[0, 1])


def _corr_text(r):
    if pd.isna(r):
        return "sin datos suficientes para medirla"
    a = abs(r)
    fuerza = "nula" if a < .2 else ("débil" if a < .4 else ("moderada" if a < .7 else "fuerte"))
    return f"relación {fuerza} (r = {r:+.2f})".replace(".", ",")


def _years_axis(fig, years, title):
    years = [int(y) for y in years]
    fig.update_xaxes(title=title, tickmode="array", tickvals=years,
                     ticktext=[_year_label(y) for y in years], tickangle=0)


def yearly_stats(d):
    """
    Una fila por año calendario: ingresos (por año de aviso), cierres y
    cumplimiento (por año de cierre), origen de los cierres y pendiente
    vivo al final del año (en plazo / vencido).
    """
    if d.empty:
        return pd.DataFrame()
    c = closed_of(d)
    yrs = set(d["Año"].dropna().astype(int)) | set(c["Año cierre real"].dropna().astype(int))
    years = list(range(min(yrs), max(yrs) + 1))
    fa, fc = d["Fecha de aviso"], d["Fecha de cierre"]
    is_open = d["Estado aviso"].eq("Abierto")
    due = fa + pd.to_timedelta(d["Prioridad días"].fillna(0), unit="D")
    rows = []
    for y in years:
        end = CUT_TS if y == PARTIAL_YEAR else pd.Timestamp(year=y, month=12, day=31)
        alive = (fa <= end) & (is_open | (fc > end))
        cy = c[c["Año cierre real"].eq(y)]
        prev = cy[cy["Origen cierre"].eq("Años anteriores")]
        same = cy[cy["Origen cierre"].eq("Mismo año")]
        ok = int(cy["Tiempo aviso"].eq("A tiempo").sum())
        rows.append({
            "Año": y,
            "Recibidos": int(d["Año"].eq(y).sum()),
            "Cerrados": len(cy), "A_tiempo": ok, "Atrasados": len(cy) - ok,
            "Cumplimiento": pct(ok, len(cy)),
            "Pendientes": int(alive.sum()), "Vencidos": int((alive & (due < end)).sum()),
            "Cerrados_previos": len(prev), "Cerrados_mismo": len(same),
            "Cumpl_previos": ontime(prev["Tiempo aviso"]) if len(prev) else np.nan,
            "Cumpl_mismo": ontime(same["Tiempo aviso"]) if len(same) else np.nan,
        })
    return pd.DataFrame(rows)


def performance_story(ys):
    """Peor y mejor año, caídas interanuales relevantes y periodo de caída."""
    out = {"worst": None, "worst_rate": np.nan, "best": None, "best_rate": np.nan,
           "drops": [], "period": None, "n_valid": 0, "n_meet": 0}
    if ys is None or ys.empty:
        return out
    v = ys[ys["Cerrados"] >= MIN_CIERRES_ANIO]
    if len(v) < 2:
        v = ys[ys["Cerrados"] >= 5]
    v = v.dropna(subset=["Cumplimiento"]).sort_values("Año").reset_index(drop=True)
    if v.empty:
        return out
    out["n_valid"] = len(v)
    out["n_meet"] = int((v["Cumplimiento"] >= META_SLA).sum())
    iw, ib = v["Cumplimiento"].idxmin(), v["Cumplimiento"].idxmax()
    out.update(worst=int(v.at[iw, "Año"]), worst_rate=float(v.at[iw, "Cumplimiento"]),
               best=int(v.at[ib, "Año"]), best_rate=float(v.at[ib, "Cumplimiento"]))
    delta = v["Cumplimiento"].diff()
    drops = [(int(v.at[i, "Año"]), float(delta.iat[i])) for i in range(1, len(v))
             if delta.iat[i] <= -CAIDA_RELEVANTE]
    out["drops"] = sorted(drops, key=lambda t: t[1])
    prior = [t for t in drops if t[0] <= out["worst"]]
    start = min(prior, key=lambda t: t[1])[0] if prior else out["worst"]
    out["period"] = (start, out["worst"])
    return out


def focus_year(extra, story):
    """Año que se segmenta: el elegido con un clic o, si no hay, el peor año."""
    if extra and extra.get("anio_cierre"):
        return int(extra["anio_cierre"])
    return story.get("worst")


def zone_stats(d):
    """Desempeño por cuadrilla (sector operativo)."""
    c = closed_of(d)
    if c.empty:
        return pd.DataFrame()
    g = c.groupby("Sector").agg(
        Cerrados=("Aviso", "size"),
        A_tiempo=("Tiempo aviso", lambda s: int(s.eq("A tiempo").sum())),
        Mediana=("Días abierto", "median"),
        CTE=("CTE", _mode),
    )
    o = opened_of(d)
    g["Abiertos"] = o.groupby("Sector").size().reindex(g.index, fill_value=0)
    g["Vencidos"] = (o[o["Tiempo aviso"].eq("Atrasado")].groupby("Sector").size()
                     .reindex(g.index, fill_value=0))
    span = max(d["Año"].nunique(), 1)
    g["Avisos"] = d.groupby("Sector").size().reindex(g.index, fill_value=0)
    g["Carga anual"] = g["Avisos"] / span
    g["Cumplimiento"] = g["A_tiempo"] / g["Cerrados"] * 100
    g = g[g.index != "Sin dato"].reset_index()
    g["Cuadrilla"] = g["Sector"].map(lambda s: SECTOR_LABEL.get(s, s))
    return g


def evaluable_zones(zs):
    """Cuadrillas con cierres suficientes (umbral que se relaja si hay pocos datos)."""
    if zs is None or zs.empty:
        return zs, 0
    for m in (MIN_CIERRES_ZONA, 10, 3, 1):
        v = zs[zs["Cerrados"] >= m]
        if len(v):
            return v, m
    return zs.iloc[0:0], 0


def condition_coverage(scope):
    if scope.empty:
        return np.nan
    return scope["Fuente condición"].eq("Código problema").mean() * 100


def is_external(cond):
    t = _norm(cond)
    return any(k in t for k in EXTERNAL_TERMS)


def is_risk(cond):
    t = _norm(cond)
    return any(k in t for k in RISK_TERMS)


# ============================================================
# CAPÍTULO 1 — Evolución de la atención y caída del desempeño
# ============================================================

def fig_yearly_compliance(ys, story):
    v = ys[ys["Cerrados"] > 0] if not ys.empty else ys
    if v is None or v.empty:
        return empty_fig("No hay cierres con los filtros seleccionados")
    years = v["Año"].astype(int).tolist()
    rates = v["Cumplimiento"].tolist()
    labels = [f"{r:.0f}%" for r in rates]
    fig = go.Figure(go.Bar(
        x=years, y=rates, text=labels, cliponaxis=False,
        marker=dict(color=[sla_color(r) if n >= 5 else NEUTRAL for r, n in zip(rates, v["Cerrados"])],
                    cornerradius=6, line=dict(width=0)),
        customdata=_cd(v["Cerrados"], v["A_tiempo"], v["Cerrados_previos"]),
        hovertemplate=("<b>Cierres de %{x}</b> (clic para segmentar ese año)<br>"
                       "Cumplimiento: %{y:.1f}%<br>Cierres: %{customdata[0]:,} · a tiempo: %{customdata[1]:,}<br>"
                       "Avisos de años anteriores cerrados: %{customdata[2]:,}<extra></extra>"),
    ))
    meta_line(fig, META_SLA, "v")
    fig.update_yaxes(range=[0, 118], tickvals=[0, 20, 40, 60, 80, 100], ticksuffix="%",
                     title="% de cierres a tiempo")
    _years_axis(fig, years, "Año de cierre · clic en una barra para segmentar ese año")
    base_layout(fig, 320, False)
    fig.update_layout(margin=dict(l=14, r=58, t=30, b=48))
    meta_label_outside(fig, META_SLA, "v")
    labels_clear_of_meta(fig, years, rates, labels, META_SLA, 118, "v")
    if story.get("period") and len(years) > 1:
        s, w = story["period"]
        fig.add_vrect(x0=s - .5, x1=w + .5, fillcolor=RED, opacity=.07, line_width=0, layer="below")
        fig.add_annotation(x=(s + w) / 2, y=112, text="<b>Periodo de caída</b>", showarrow=False,
                           font=dict(size=12, color=RED))
    for y, dl in story.get("drops", []):
        if y in years:
            r = rates[years.index(y)]
            fig.add_annotation(x=y, y=r, yshift=26, text=f"▼ {abs(dl):.0f} pts", showarrow=False,
                               font=dict(size=11, color=RED))
    return fig


def fig_attention_evolution(ys):
    if ys.empty:
        return empty_fig()
    x = ys["Año"].astype(int).tolist()
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=ys["Vencidos"], name="Pendiente vencido", mode="lines", stackgroup="stock",
        line=dict(width=.5, color=RED), fillcolor="rgba(198,40,40,0.34)",
        hovertemplate="Pendiente vencido al cierre del año: %{y:,}<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=x, y=ys["Pendientes"] - ys["Vencidos"], name="Pendiente en plazo", mode="lines",
        stackgroup="stock", line=dict(width=.5, color=CYAN), fillcolor="rgba(48,120,242,0.20)",
        hovertemplate="Pendiente aún en plazo: %{y:,}<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=x, y=ys["Recibidos"], name="Avisos recibidos", mode="lines+markers",
        line=dict(color=CYAN, width=2.5), marker=dict(size=7, color=CYAN, line=dict(color="white", width=1)),
        hovertemplate="Recibidos en el año: %{y:,}<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=x, y=ys["Cerrados"], name="Avisos cerrados", mode="lines+markers",
        line=dict(color=NAVY, width=2.5), marker=dict(size=7, color=NAVY, line=dict(color="white", width=1)),
        hovertemplate="Cerrados en el año: %{y:,}<extra></extra>"))
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(title="Avisos", rangemode="tozero")
    title = "Año"
    if PARTIAL_YEAR in x:
        title += f" · *{PARTIAL_YEAR} parcial: hasta el corte del {FECHA_CORTE}"
    _years_axis(fig, x, title)
    base_layout(fig, 430, True)
    fig.update_layout(margin=dict(l=14, r=14, t=44, b=48))
    return fig


def fig_year_segment(d, year):
    if year is None:
        return empty_fig("No hay cierres suficientes para segmentar un año")
    c = closed_of(d)
    c = c[c["Año cierre real"].eq(year)]
    if c.empty:
        return empty_fig(f"No hay cierres en {year} con los filtros seleccionados")
    last = 12 if year != PARTIAL_YEAR else int(c["Fecha de cierre"].dt.month.max())
    m = (c.groupby([c["Fecha de cierre"].dt.month, "Tiempo aviso"]).size()
         .unstack(fill_value=0).reindex(range(1, last + 1), fill_value=0))
    for col in ("A tiempo", "Atrasado"):
        if col not in m.columns:
            m[col] = 0
    months = [MESES_ES[i - 1][:3].capitalize() for i in m.index]
    total = m["A tiempo"] + m["Atrasado"]
    rate = (m["A tiempo"] / total.replace(0, np.nan) * 100)
    fig = go.Figure()
    for col, color in (("A tiempo", GREEN), ("Atrasado", RED)):
        fig.add_trace(go.Bar(
            x=months, y=m[col], name=f"Cerrado {col.lower()}",
            marker=dict(color=color, line=dict(width=0)),
            hovertemplate=f"<b>%{{x}} {year}</b><br>Cerrados {col.lower()}: %{{y:,}}<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=months, y=rate, name="% a tiempo", yaxis="y2", mode="lines+markers", connectgaps=True,
        line=dict(color=NAVY, width=2), marker=dict(size=6, color=NAVY, line=dict(color="white", width=1)),
        hovertemplate="% a tiempo: %{y:.0f}%<extra></extra>"))
    fig.update_layout(barmode="stack",
                      yaxis2=dict(overlaying="y", side="right", range=[0, 105], showgrid=False,
                                  ticksuffix="%", tickfont=dict(size=11, color=TEXT)))
    fig.update_layout(yaxis_title="Cierres del mes")
    fig.update_xaxes(title=f"Mes de cierre en {year}")
    base_layout(fig, 300, True)
    fig.update_layout(margin=dict(l=14, r=40, t=40, b=48))
    return fig


# ============================================================
# CAPÍTULO 2 — Año y zona crítica: qué falló y por qué
# ============================================================

def fig_zone_heatmap(d, story, top=12):
    c = closed_of(d)
    zs = zone_stats(d)
    if c.empty or zs.empty:
        return empty_fig()
    base = zs[zs["Cerrados"] >= 10]
    sel = (base if len(base) else zs).nlargest(top, "Cerrados").sort_values("Cumplimiento", ascending=False)
    cc = c[c["Sector"].isin(sel["Sector"])].assign(_y=lambda x: x["Año cierre real"].astype(int))
    years = sorted(c["Año cierre real"].dropna().astype(int).unique().tolist())
    n = cc.pivot_table(index="Sector", columns="_y", values="Aviso", aggfunc="size", fill_value=0)
    ok = (cc[cc["Tiempo aviso"].eq("A tiempo")]
          .pivot_table(index="Sector", columns="_y", values="Aviso", aggfunc="size", fill_value=0))
    n = n.reindex(index=sel["Sector"], columns=years, fill_value=0)
    ok = ok.reindex(index=sel["Sector"], columns=years, fill_value=0)
    rate = (ok / n.replace(0, np.nan) * 100).where(n >= 3)
    text = [[("" if pd.isna(v) else f"{v:.0f}") for v in row] for row in rate.values]
    fig = go.Figure(go.Heatmap(
        z=rate.values, x=[_year_label(y) for y in years], y=sel["Cuadrilla"].tolist(),
        text=text, texttemplate="%{text}", textfont=dict(size=10, color="#FFFFFF"),
        customdata=n.values, zmin=0, zmax=100, colorscale=SEMANTIC_SCALE, xgap=2, ygap=2,
        hoverongaps=False,
        colorbar=dict(title=dict(text="% a tiempo", font=dict(size=11)), thickness=10, len=.85,
                      ticksuffix="%", tickfont=dict(size=10)),
        hovertemplate=("<b>%{y}</b> · cierres de %{x}<br>Cumplimiento: %{z:.0f}%<br>"
                       "Cierres: %{customdata:,}<extra>Clic: filtrar esta cuadrilla</extra>"),
    ))
    if story.get("period"):
        s, w = story["period"]
        if s in years and w in years:
            i0, i1 = years.index(s), years.index(w)
            fig.add_shape(type="rect", xref="x", yref="paper", x0=i0 - .5, x1=i1 + .5, y0=0, y1=1,
                          line=dict(color=NAVY, width=2), fillcolor="rgba(0,0,0,0)")
    fig.update_xaxes(title="Año de cierre (recuadro = periodo de caída)", tickangle=0,
                     tickfont=dict(size=10))
    fig.update_yaxes(title="", tickfont=dict(size=10))
    base_layout(fig, 330, False)
    fig.update_traces(textfont=dict(size=10, color="#FFFFFF"), selector=dict(type="heatmap"))
    fig.update_xaxes(showgrid=False, tickfont=dict(size=10))
    fig.update_yaxes(showgrid=False, tickfont=dict(size=10))
    fig.update_layout(margin=dict(l=14, r=10, t=14, b=48))
    return fig


def fig_condition_breakdown(scope, top=8, empty_msg="No hay avisos para este alcance"):
    """Barras apiladas con etiquetas verticales y colores institucionales ENERGY."""
    if scope is None or scope.empty:
        return empty_fig(empty_msg)

    g = scope.groupby(["Condición análisis", "Tiempo aviso"]).size().unstack(fill_value=0)
    for col in ("A tiempo", "Atrasado"):
        if col not in g.columns:
            g[col] = 0
    g["Total"] = g["A tiempo"] + g["Atrasado"]
    g = g.sort_values(["Atrasado", "Total"], ascending=False).head(top).iloc[::-1]
    labels = [_short(x) for x in g.index]

    # Se conservan exactamente las mismas categorías y recuentos.
    # A tiempo pasa al azul corporativo; Atrasado conserva el rojo semántico.
    bar_colors = {"A tiempo": BLUE, "Atrasado": RED}

    fig = go.Figure()
    for col in ("Atrasado", "A tiempo"):
        share = g[col] / g["Total"].replace(0, np.nan) * 100
        fig.add_trace(go.Bar(
            y=labels, x=g[col], name=col, orientation="h",
            marker=dict(color=bar_colors[col], line=dict(color="white", width=0.8)),
            text=None,
            customdata=_cd(g.index, share.fillna(0), g["Total"]),
            hovertemplate=(f"<b>%{{customdata[0]}}</b><br>{col}: %{{x:,}} "
                           "(%{customdata[1]:.0f}% de %{customdata[2]:,})<extra>Clic: filtrar condición</extra>"),
        ))

    # Etiquetas verticales centradas en cada segmento. Sin cajas de fondo,
    # para evitar que se conviertan en manchas oscuras sobre las barras.
    cumulative = np.zeros(len(g), dtype=float)
    for col in ("Atrasado", "A tiempo"):
        values = g[col].to_numpy(dtype=float)
        for i, (label, value) in enumerate(zip(labels, values)):
            if value <= 0:
                continue
            fig.add_annotation(
                x=float(cumulative[i] + value / 2),
                y=label,
                xref="x", yref="y",
                text=str(int(value)),
                textangle=90,
                showarrow=False,
                xanchor="center", yanchor="middle",
                font=dict(color="#FFFFFF", size=9, family="Arial"),
                bgcolor="rgba(0,0,0,0)",
                borderpad=0,
                align="center",
            )
        cumulative += values

    fig.update_layout(barmode="stack", bargap=0.20)
    fig.update_xaxes(title="Avisos")
    base_layout(fig, 350, True)
    fig.update_layout(
        margin=dict(l=left_margin_for(labels, font_px=11, minimum=120),
                    r=14, t=40, b=46),
        uniformtext_minsize=8,
        uniformtext_mode="show",
    )
    # base_layout aplica un estilo global a las anotaciones; restablecemos
    # aquí el formato solicitado para las cifras dentro de las barras.
    fig.update_annotations(font=dict(color="#FFFFFF", size=9, family="Arial"))
    return fig


def fig_condition_why(d, top=8):
    c = closed_of(d)
    if c.empty:
        return empty_fig("No hay cierres con los filtros seleccionados")
    g = c.groupby("Condición análisis").agg(
        n=("Aviso", "size"), plazo=("Prioridad días", "median"), real=("Días abierto", "median"),
        late=("Tiempo aviso", lambda s: s.eq("Atrasado").mean() * 100))
    g = g[(g["n"] >= 5) & (g["plazo"] > 0)]
    if g.empty:
        return empty_fig("No hay condiciones con al menos 5 cierres")
    g = g.nlargest(top, "n").sort_values("late")
    labels = [_short(x) for x in g.index]
    xs, ys = [], []
    for lab, r in zip(labels, g.itertuples()):
        xs += [r.plazo, r.real, None]
        ys += [lab, lab, None]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=NEUTRAL, width=3),
                             hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(
        x=g["plazo"], y=labels, mode="markers", name="Plazo asignado (mediana)",
        marker=dict(symbol="circle", size=11, color=NAVY, line=dict(color="white", width=1)),
        customdata=_cd(g.index, g["n"]),
        hovertemplate="<b>%{customdata[0]}</b><br>Plazo asignado: %{x:,.0f} días<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=g["real"], y=labels, mode="markers", name="Días reales al cierre (mediana)",
        marker=dict(symbol="diamond", size=13, color=[sla_color(100 - v) for v in g["late"]],
                    line=dict(color="white", width=1)),
        customdata=_cd(g.index, g["n"], g["late"]),
        hovertemplate=("<b>%{customdata[0]}</b><br>Días reales: %{x:,.0f}<br>"
                       "Cerrados atrasados: %{customdata[2]:.0f}% de %{customdata[1]:,}<extra>Clic: filtrar condición</extra>")))
    fig.update_xaxes(type="log", title="Días (escala logarítmica)", showgrid=True, gridcolor=GRID)
    base_layout(fig, 300, True)
    fig.update_layout(margin=dict(l=left_margin_for(labels, font_px=11, minimum=120), r=18, t=40, b=46))
    return fig


# ============================================================
# CAPÍTULO 3 — ¿Capacidad o gestión? Desempeño de las cuadrillas
# ============================================================

def fig_capacity_years(ys):
    v = ys[ys["Cerrados"] >= 5] if not ys.empty else ys
    if v is None or len(v) < 2:
        return empty_fig("Se necesitan al menos dos años con cierres para comparar")
    rec_max = max(float(v["Recibidos"].max()), 1)
    sizes = [12 + 22 * np.sqrt(r / rec_max) for r in v["Recibidos"]]
    fig = go.Figure()
    if len(v) >= 3 and v["Cerrados"].std() > 0:
        k, b = np.polyfit(v["Cerrados"], v["Cumplimiento"], 1)
        xr = np.array([v["Cerrados"].min(), v["Cerrados"].max()])
        fig.add_trace(go.Scatter(x=xr, y=k * xr + b, mode="lines", name="Tendencia",
                                 line=dict(color=NEUTRAL, dash="dot", width=2), hoverinfo="skip"))
    fig.add_trace(go.Scatter(
        x=v["Cerrados"], y=v["Cumplimiento"], mode="markers+text", name="Año",
        text=[_year_label(y) for y in v["Año"]], textposition="top center",
        textfont=dict(size=11, color=TEXT),
        marker=dict(size=sizes, color=[sla_color(r) for r in v["Cumplimiento"]], opacity=.9,
                    line=dict(color="white", width=1)),
        customdata=_cd(v["Año"], v["Recibidos"], v["Cerrados_previos"]),
        hovertemplate=("<b>%{customdata[0]}</b> (clic para segmentar)<br>Cierres: %{x:,}<br>"
                       "Cumplimiento: %{y:.1f}%<br>Recibidos: %{customdata[1]:,}<br>"
                       "Cierres de años anteriores: %{customdata[2]:,}<extra></extra>")))
    meta_line(fig, META_SLA, "v")
    fig.update_xaxes(title="Avisos cerrados en el año (capacidad ejecutada)", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(title="% de cierres a tiempo", range=[0, 105], ticksuffix="%")
    base_layout(fig, 300, False)
    fig.update_layout(margin=dict(l=14, r=58, t=20, b=48))
    meta_label_outside(fig, META_SLA, "v")
    return fig


def fig_capacity_sectors(zs):
    v, _ = evaluable_zones(zs)
    if v is None or len(v) < 2:
        return empty_fig("No hay cuadrillas suficientes para comparar con estos filtros")

    # Distribuir las etiquetas alrededor de los puntos para reducir solapamientos.
    # Se normalizan ambos ejes para que la separación sea comparable.
    x_values = v["Carga anual"].astype(float).to_numpy()
    y_values = v["Cumplimiento"].astype(float).to_numpy()
    x_span = max(float(np.ptp(x_values)), 1.0)
    y_span = max(float(np.ptp(y_values)), 1.0)
    x_min = float(np.min(x_values))
    y_min = float(np.min(y_values))
    xn = (x_values - x_min) / x_span
    yn = (y_values - y_min) / y_span

    candidates = [
        ("top center", 0.000, 0.045),
        ("bottom center", 0.000, -0.045),
        ("top left", -0.035, 0.035),
        ("top right", 0.035, 0.035),
        ("bottom left", -0.035, -0.035),
        ("bottom right", 0.035, -0.035),
        ("middle left", -0.045, 0.000),
        ("middle right", 0.045, 0.000),
    ]
    label_positions = {}
    placed_labels = []
    # Primero se ubican los puntos más congestionados.
    crowding = []
    for i in range(len(v)):
        distances = [
            ((xn[i] - xn[j]) ** 2 + (yn[i] - yn[j]) ** 2) ** 0.5
            for j in range(len(v)) if j != i
        ]
        crowding.append((min(distances) if distances else 1.0, i))
    for _, i in sorted(crowding):
        label = str(v.iloc[i]["Sector"])
        label_width = min(0.12, max(0.045, len(label) * 0.0038))
        best = None
        best_score = float("inf")
        for position, dx, dy in candidates:
            ax, ay = xn[i] + dx, yn[i] + dy
            score = 0.0
            # Penalizar etiquetas cercanas a otros marcadores.
            for j in range(len(v)):
                if i == j:
                    continue
                d = ((ax - xn[j]) ** 2 + (ay - yn[j]) ** 2) ** 0.5
                score += max(0.0, 0.075 - d) * 8
            # Penalizar la superposición con etiquetas ya ubicadas.
            for px, py, pw in placed_labels:
                dx_box = max(0.0, abs(ax - px) - (label_width + pw) / 2)
                dy_box = max(0.0, abs(ay - py) - 0.035)
                if dx_box == 0 and dy_box == 0:
                    score += 2.0
                else:
                    score += max(0.0, 0.055 - (dx_box ** 2 + dy_box ** 2) ** 0.5) * 5
            if score < best_score:
                best_score = score
                best = (position, ax, ay, label_width)
        label_positions[i] = best[0]
        placed_labels.append((best[1], best[2], best[3]))

    fig = go.Figure()
    for cte in sorted(v["CTE"].unique()):
        s = v[v["CTE"].eq(cte)]
        positions = [label_positions[v.index.get_loc(idx)] for idx in s.index]
        fig.add_trace(go.Scatter(
            x=s["Carga anual"], y=s["Cumplimiento"], mode="markers+text", name=f"CTE {cte}",
            text=s["Sector"], textposition=positions,
            textfont=dict(size=10, color=TEXT, family="Arial"),
            marker=dict(size=[16 + 5.5 * np.sqrt(x) for x in s["Vencidos"]],
                        color=CTE_COLORS.get(cte, NEUTRAL), opacity=.92,
                        line=dict(color="white", width=1.3)),
            cliponaxis=False,
            customdata=_cd(s["Sector"], s["Cuadrilla"], s["Cerrados"], s["Vencidos"], s["Mediana"]),
            hovertemplate=("<b>%{customdata[1]}</b> (clic para filtrar)<br>Carga: %{x:.1f} avisos/año<br>"
                           "Cumplimiento: %{y:.1f}% de %{customdata[2]:,} cierres<br>"
                           "Pendientes vencidos: %{customdata[3]:,}<br>Mediana al cierre: %{customdata[4]:,.0f} días"
                           "<extra></extra>")))
    med = float(v["Carga anual"].median())
    fig.add_vline(x=med, line=dict(color=MUTED, dash="dot", width=1.5))
    meta_line(fig, META_SLA, "v")
    fig.update_xaxes(title="Carga: avisos por año (línea punteada = mediana)",
                     showgrid=True, gridcolor=GRID, rangemode="tozero")
    fig.update_yaxes(title="% de cierres a tiempo", range=[0, 105], ticksuffix="%")
    base_layout(fig, 330, True)
    fig.update_layout(margin=dict(l=14, r=18, t=48, b=52))
    fig.add_annotation(xref="paper", yref="y", x=.01, y=3, xanchor="left", yanchor="bottom",
                       showarrow=False, text="Poca carga y bajo cumplimiento → no es capacidad",
                       font=dict(size=10, color=RED))
    return fig


def fig_sector_ranking(zs, top=12):
    v, m = evaluable_zones(zs)
    if v is None or v.empty:
        return empty_fig("No hay cuadrillas con cierres suficientes")
    s = v.sort_values(["Cumplimiento", "Vencidos"], ascending=[True, False]).head(top)
    order = s["Cuadrilla"].tolist()
    labels = [f"{x:.0f}%" for x in s["Cumplimiento"]]
    fig = go.Figure(go.Bar(
        y=s["Cuadrilla"], x=s["Cumplimiento"], orientation="h", text=labels, cliponaxis=False,
        marker=dict(color=[sla_color(x) for x in s["Cumplimiento"]], cornerradius=6, line=dict(width=0)),
        customdata=_cd(s["Sector"], s["Cerrados"], s["Vencidos"], s["Carga anual"], s["Mediana"], s["CTE"]),
        hovertemplate=("<b>%{y}</b> · CTE %{customdata[5]} (clic para filtrar)<br>Cumplimiento: %{x:.1f}%<br>"
                       "Cierres: %{customdata[1]:,} · pendientes vencidos: %{customdata[2]:,}<br>"
                       "Carga: %{customdata[3]:.1f} avisos/año · mediana: %{customdata[4]:,.0f} días<extra></extra>")))
    meta_line(fig, META_SLA, "h")
    fig.update_layout(yaxis=dict(categoryorder="array", categoryarray=order, autorange="reversed"))
    fig.update_xaxes(range=[0, 108], ticksuffix="%", title=f"% de cierres a tiempo (cuadrillas con ≥ {m} cierres)",
                     showgrid=True, gridcolor=GRID)
    base_layout(fig, 430, False)
    fig.update_layout(margin=dict(l=left_margin_for(order, font_px=11), r=30, t=30, b=48))
    meta_label_outside(fig, META_SLA, "h", f"Meta {META_SLA:.0f} %")
    labels_clear_of_meta(fig, s["Cuadrilla"], s["Cumplimiento"], labels, META_SLA, 108, "h")
    return fig


# ============================================================
# CAPÍTULO 4 — Organización: prioridades, foco y momentos de retraso
# ============================================================

def priority_use_stats(d):
    c = closed_of(d)
    c = c[c["Prioridad"].isin(PRIORITY_ORDER) & c["Uso del plazo"].notna()]
    if c.empty:
        return pd.DataFrame()
    g = c.groupby("Prioridad").agg(
        n=("Aviso", "size"), uso=("Uso del plazo", "median"),
        ok=("Tiempo aviso", lambda s: s.eq("A tiempo").mean() * 100),
        anticip=("Uso del plazo", lambda s: (s < .5).mean() * 100))
    return g.reindex([p for p in PRIORITY_ORDER if p in g.index])


def fig_priority_use(d):
    c = closed_of(d)
    c = c[c["Prioridad"].isin(PRIORITY_ORDER) & c["Uso del plazo"].notna()]
    if c.empty:
        return empty_fig("No hay cierres con prioridad válida")
    fig = go.Figure()
    for p in [p for p in PRIORITY_ORDER if p in c["Prioridad"].unique()]:
        s = c.loc[c["Prioridad"].eq(p), "Uso del plazo"].clip(lower=.02)
        col = PRIORITY_COLORS.get(p, BLUE)
        fig.add_trace(go.Box(
            x=[p] * len(s), y=s, name=p, boxpoints="outliers", width=.6,
            marker=dict(color=col, size=4, opacity=.6), line=dict(color=col, width=1.6),
            fillcolor=tint(col, .45),
            hovertemplate=f"<b>{p}</b> (clic para filtrar)<br>Usó %{{y:.2f}} veces su plazo<extra></extra>"))
    fig.add_hline(y=1, line=dict(color=RED, dash="dash", width=2))
    fig.update_yaxes(type="log", title="Días al cierre ÷ plazo (log)", tickvals=[.05, .1, .25, .5, 1, 2, 5, 10, 20],
                     ticktext=["0,05×", "0,1×", "0,25×", "0,5×", "1×", "2×", "5×", "10×", "20×"])
    fig.update_xaxes(title="Prioridad · de la más urgente a la de mayor plazo")
    base_layout(fig, 300, False)
    fig.update_layout(margin=dict(l=14, r=14, t=20, b=48))
    # y=0 en ejes logarítmicos equivale a 10^0 = 1×
    fig.add_annotation(
        xref="paper", yref="y", x=1, y=1.28,
        yanchor="bottom", xanchor="right",
        text="1× = se agotó el plazo", showarrow=False,
        font=dict(size=10, color=RED),
        bgcolor="rgba(255,255,255,0.92)",
        bordercolor=tint(RED, .65), borderwidth=1, borderpad=3
    )
    return fig


def fig_closure_origin(ys):
    v = ys[ys["Cerrados"] > 0] if not ys.empty else ys
    if v is None or v.empty:
        return empty_fig("No hay cierres con los filtros seleccionados")
    x = v["Año"].astype(int).tolist()
    fig = go.Figure()
    fig.add_trace(go.Bar(x=x, y=v["Cerrados_mismo"], name="Cierres de avisos del mismo año",
                         marker=dict(color=tint(CYAN, .45), line=dict(width=0)),
                         hovertemplate="Del mismo año: %{y:,}<extra></extra>"))
    fig.add_trace(go.Bar(x=x, y=v["Cerrados_previos"], name="Cierres de años anteriores (rezago)",
                         marker=dict(color=tint(NAVY, .35), line=dict(width=0)),
                         hovertemplate="De años anteriores: %{y:,}<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=v["Cumpl_mismo"], name="% a tiempo · mismo año", yaxis="y2",
                             mode="lines+markers", line=dict(color=CYAN, width=2.5),
                             marker=dict(size=7, color=CYAN, line=dict(color="white", width=1)),
                             hovertemplate="A tiempo (mismo año): %{y:.0f}%<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=v["Cumpl_previos"], name="% a tiempo · años anteriores", yaxis="y2",
                             mode="lines+markers", line=dict(color=NAVY, width=2.5),
                             marker=dict(size=7, color=NAVY, line=dict(color="white", width=1)),
                             hovertemplate="A tiempo (años anteriores): %{y:.0f}%<extra></extra>"))
    fig.update_layout(barmode="stack", hovermode="x unified",
                      yaxis2=dict(overlaying="y", side="right", range=[0, 105], showgrid=False,
                                  ticksuffix="%", tickfont=dict(size=11, color=TEXT)))
    fig.update_layout(yaxis_title="Cierres")
    _years_axis(fig, x, "Año de cierre · clic para segmentar")
    base_layout(fig, 300, True)
    fig.update_layout(margin=dict(l=14, r=40, t=56, b=48))
    return fig


def fig_priority_heat(d):
    c = closed_of(d)
    c = c[c["Prioridad"].isin(PRIORITY_ORDER)]
    if c.empty:
        return empty_fig()
    c = c.assign(_y=c["Año cierre real"].astype(int))
    years = sorted(c["_y"].unique().tolist())
    prios = [p for p in PRIORITY_ORDER if p in c["Prioridad"].unique()][::-1]
    n = c.pivot_table(index="Prioridad", columns="_y", values="Aviso", aggfunc="size", fill_value=0)
    ok = (c[c["Tiempo aviso"].eq("A tiempo")]
          .pivot_table(index="Prioridad", columns="_y", values="Aviso", aggfunc="size", fill_value=0))
    n = n.reindex(index=prios, columns=years, fill_value=0)
    ok = ok.reindex(index=prios, columns=years, fill_value=0)
    late = n - ok
    rate = (ok / n.replace(0, np.nan) * 100).where(n >= 3)
    text = [[("" if pd.isna(v) else f"{v:.0f}") for v in row] for row in rate.values]
    cd = [[[int(a), int(b)] for a, b in zip(r1, r2)] for r1, r2 in zip(n.values, late.values)]
    fig = go.Figure(go.Heatmap(
        z=rate.values, x=[_year_label(y) for y in years], y=prios, text=text, texttemplate="%{text}",
        textfont=dict(size=10, color="#FFFFFF"), customdata=cd, zmin=0, zmax=100,
        colorscale=SEMANTIC_SCALE, xgap=2, ygap=2, hoverongaps=False,
        colorbar=dict(title=dict(text="% a tiempo", font=dict(size=11)), thickness=10, len=.85,
                      ticksuffix="%", tickfont=dict(size=10)),
        hovertemplate=("<b>%{y}</b> · cierres de %{x}<br>Cumplimiento: %{z:.0f}%<br>"
                       "Cierres: %{customdata[0]:,} · atrasados: %{customdata[1]:,}"
                       "<extra>Clic: segmentar ese año</extra>")))
    fig.update_xaxes(title="Año de cierre (celdas vacías: menos de 3 cierres)", tickangle=0)
    fig.update_yaxes(title="")
    base_layout(fig, 300, False)
    fig.update_traces(textfont=dict(size=10, color="#FFFFFF"), selector=dict(type="heatmap"))
    fig.update_xaxes(showgrid=False, tickfont=dict(size=10))
    fig.update_yaxes(showgrid=False, tickfont=dict(size=11))
    fig.update_layout(margin=dict(l=14, r=10, t=14, b=48))
    return fig


def priority_assignment_table(d, min_n=8, top=8):
    coded = d[d["Fuente condición"].eq("Código problema") & d["Prioridad"].isin(PRIORITY_ORDER)]
    if coded.empty:
        return pd.DataFrame()
    counts = coded["Condición análisis"].value_counts()
    keep = counts[counts >= min_n].head(top).index
    if not len(keep):
        return pd.DataFrame()
    t = pd.crosstab(coded["Condición análisis"], coded["Prioridad"]).reindex(index=keep).fillna(0)
    t = t.reindex(columns=[p for p in PRIORITY_ORDER if p in t.columns], fill_value=0)
    share = t.div(t.sum(axis=1), axis=0) * 100
    share["_largo"] = share[[p for p in LONG_PRIOS if p in share.columns]].sum(axis=1)
    share["_n"] = t.sum(axis=1)
    share["_riesgo"] = [is_risk(x) for x in share.index]
    late = coded.groupby("Condición análisis")["Tiempo aviso"].apply(lambda s: s.eq("Atrasado").mean() * 100)
    share["_late"] = late.reindex(share.index)
    return share


def fig_priority_assignment(d):
    t = priority_assignment_table(d)
    if t.empty:
        return empty_fig("El código problema solo se diligencia de forma sistemática desde 2020")
    t = t.sort_values(["_riesgo", "_largo"], ascending=[True, True])
    # Una sola línea por condición: evita que las etiquetas del eje Y se
    # monten unas sobre otras en la tarjeta estrecha. El nombre completo
    # permanece disponible en el tooltip de cada barra.
    labels = [("⚠ " if r else "") + _short(str(x), 24)
              for x, r in zip(t.index, t["_riesgo"])]
    fig = go.Figure()
    for p in [p for p in PRIORITY_ORDER if p in t.columns]:
        fig.add_trace(go.Bar(
            y=labels, x=t[p], name=p, orientation="h",
            marker=dict(color=PRIORITY_COLORS.get(p, BLUE), line=dict(color="white", width=.5)),
            customdata=_cd(t.index, t["_n"], t["_late"].fillna(0)),
            hovertemplate=(f"<b>%{{customdata[0]}}</b><br>Prioridad {p}: %{{x:.0f}}% de %{{customdata[1]:,.0f}} avisos"
                           "<br>Atrasados: %{customdata[2]:.0f}%<extra>Clic: filtrar condición</extra>")))
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title="% de los avisos de cada condición según la prioridad asignada", range=[0, 100],
                     ticksuffix="%")
    base_layout(fig, 320, True)
    # La leyenda se configura DESPUÉS de base_layout para conservar una sola
    # fila, su posición elevada y el tamaño de 9 pt acordado.
    fig.update_layout(
        margin=dict(l=142, r=12, t=26, b=46),
        legend=dict(
            orientation="h", traceorder="normal", yanchor="bottom", y=1.16,
            xanchor="center", x=0.5, font=dict(size=9, color=TEXT),
            entrywidth=52, entrywidthmode="pixels"
        )
    )
    fig.update_yaxes(tickfont=dict(size=10, color=TEXT), automargin=False)
    return fig


def outlier_reasons(a):
    """Motivos (no excluyentes) por los que un aviso resulta extraño."""
    prio_ok = a["Prioridad"].isin(PRIORITY_ORDER)
    return {
        f"Duración extrema (marca «extremo», ≥ {fmt_int(EXTREME_MIN_DAYS)} días)": a["marca"].eq("extremo"),
        "Supera 3 veces su plazo": a["Uso del plazo"].gt(3),
        "Atípico estadístico en su prioridad (IQR)": a["Clase dato"].eq("Atípico dentro de la base"),
        "Prioridad no estándar (No asignada o Semana)": ~prio_ok,
        "Cerrado en 0–1 días": a["Estado aviso"].eq("Cerrado") & a["Días abierto"].le(1),
        "Registrado antes de 2011": a["Año"].lt(2011),
    }


def fig_outlier_reasons(a):
    if a.empty:
        return empty_fig()
    r = {k: int(v.sum()) for k, v in outlier_reasons(a).items()}
    s = pd.Series(r).sort_values()
    s = s[s > 0]
    if s.empty:
        return empty_fig("No hay avisos extraños con los filtros seleccionados")
    fig = go.Figure(go.Bar(
        y=s.index, x=s.values, orientation="h", text=[fmt_int(v) for v in s.values], textposition="outside",
        cliponaxis=False, marker=dict(color=[RED if "extrema" in k else (AMBER if "plazo" in k or "IQR" in k else CYAN)
                                             for k in s.index], cornerradius=6, line=dict(width=0)),
        hovertemplate="<b>%{y}</b><br>Avisos: %{x:,}<extra></extra>"))
    fig.update_xaxes(title="Avisos (un aviso puede tener varios motivos)", range=[0, s.max() * 1.2])
    base_layout(fig, 300, False)
    fig.update_layout(margin=dict(l=left_margin_for(s.index, font_px=11, minimum=120), r=24, t=14, b=46))
    return fig


def fig_outliers_by_year(a):
    x = a[a["marca"].isin(["extremo", "escaso"])]
    if x.empty:
        return empty_fig("No hay registros extremos o escasos con estos filtros")
    x = x.assign(Grupo=np.where(x["marca"].eq("escaso"), "Escaso",
                                np.where(x["Estado aviso"].eq("Abierto"), "Extremo · sigue abierto",
                                         "Extremo · cerrado")))
    g = x.groupby(["Año", "Grupo"]).size().unstack(fill_value=0)
    years = g.index.astype(int).tolist()
    fig = go.Figure()
    for grp, color in (("Extremo · sigue abierto", RED), ("Extremo · cerrado", tint(RED, .5)), ("Escaso", CYAN)):
        if grp in g.columns:
            fig.add_trace(go.Bar(x=years, y=g[grp], name=grp, marker=dict(color=color, line=dict(width=0)),
                                 hovertemplate=f"<b>%{{x}}</b><br>{grp}: %{{y:,}}<extra></extra>"))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(title="Avisos fuera de la base")
    _years_axis(fig, years, "Año de aviso")
    base_layout(fig, 300, True)
    fig.update_layout(margin=dict(l=14, r=14, t=40, b=48))
    return fig


def fig_outlier_scatter(a):
    if a.empty:
        return empty_fig()
    cats = [p for p in ["No asignada", "Semana"] + PRIORITY_ORDER if p in a["Prioridad"].unique()]
    pos = {p: i for i, p in enumerate(cats)}
    rng = np.random.default_rng(7)
    a = a[a["Prioridad"].isin(cats)].copy()
    a["_x"] = a["Prioridad"].map(pos) + rng.uniform(-.32, .32, len(a))
    a["_y"] = a["Días abierto"].clip(lower=.5)
    fig = go.Figure()
    styles = [("Normal", tint(NEUTRAL, .2), 5, .35), ("Atípico dentro de la base", AMBER, 7, .9),
              ("Escaso (fuera de la base)", CYAN, 8, .95), ("Extremo (fuera de la base)", RED, 7, .85)]
    for cls, color, size, op in styles:
        s = a[a["Clase dato"].eq(cls)]
        if s.empty:
            continue
        fig.add_trace(go.Scatter(
            x=s["_x"], y=s["_y"], mode="markers", name=cls,
            marker=dict(color=color, size=size, opacity=op, line=dict(width=0)),
            customdata=_cd(s["Aviso"], s["Prioridad"], s["Días abierto"], s["Estado aviso"], s["Año"], s["Tipo de aviso"]),
            hovertemplate=("<b>Aviso %{customdata[0]}</b> · %{customdata[5]}<br>Prioridad: %{customdata[1]}<br>"
                           "Días abierto: %{customdata[2]:,}<br>%{customdata[3]} · aviso de %{customdata[4]}"
                           f"<extra>{cls}</extra>")))
    plazo = [(pos[p], PRIORITY_DAYS[p]) for p in cats if PRIORITY_DAYS.get(p, 0) > 0]
    if plazo:
        fig.add_trace(go.Scatter(
            x=[p for p, _ in plazo], y=[v for _, v in plazo], mode="markers", name="Plazo de la prioridad",
            marker=dict(symbol="line-ew-open", size=34, line=dict(width=3, color=NAVY)),
            hovertemplate="Plazo: %{y:,} días<extra></extra>"))
    fig.update_xaxes(tickmode="array", tickvals=list(range(len(cats))), ticktext=cats,
                     title="Prioridad asignada", range=[-.6, len(cats) - .4])
    fig.update_yaxes(type="log", title="Días abierto (escala logarítmica)",
                     tickvals=[1, 7, 30, 90, 365, 730, 1460, 2920],
                     ticktext=["1", "7", "30", "90", "1 año", "2 años", "4 años", "8 años"])
    base_layout(fig, 430, True)
    fig.update_layout(margin=dict(l=14, r=14, t=56, b=48), hovermode="closest")
    return fig


def outlier_table(a, limit=20):
    x = a[a["Clase dato"].ne("Normal")].copy()
    if x.empty:
        return html.Div("No hay avisos atípicos con los filtros seleccionados.", className="empty-note")
    reasons = outlier_reasons(x)
    x["Motivo"] = ""
    for k, m in reasons.items():
        x.loc[m & x["Motivo"].eq(""), "Motivo"] = k
    x = x.sort_values(["Días abierto"], ascending=False).head(limit)
    cols = ["Aviso", "Clase dato", "Motivo", "Tipo de aviso", "Prioridad", "Días abierto", "Estado aviso", "Año",
            "Sector", "Descripción"]
    labels = ["Aviso", "Clasificación", "Motivo principal", "Tipo", "Prioridad", "Días abierto", "Estado",
              "Año aviso", "Cuadrilla", "Descripción original"]
    head = html.Thead(html.Tr([html.Th(v, scope="col") for v in labels]))
    body = html.Tbody([html.Tr([html.Td(fmt_int(r[c]) if c == "Días abierto" else str(r[c])) for c in cols])
                       for _, r in x[cols].iterrows()])
    return html.Div(html.Table([html.Caption("Los 20 avisos más extraños, ordenados por días abierto",
                                             className="sr-only"), head, body], className="story-data-table"),
                    className="story-table-wrap", tabIndex=0, role="region",
                    **{"aria-label": "Tabla de avisos extraños"})


# ============================================================
# CAPACIDAD vs DESEMPEÑO — tabla «Resultados anuales de gestión de avisos»
# Réplica exacta del cálculo del notebook baseViz_avisos.ipynb:
#   Año objetivo = año de (Fecha de aviso + Prioridad días)
#   Objetivo     = avisos que vencen en el año
#   Abren        = avisos registrados en el año
#   Anticipos    = avisos del año objetivo cerrados en un año anterior
#   Del año      = avisos cerrados dentro de su año objetivo
#   Pendientes   = avisos del año objetivo cerrados en un año posterior (tarde)
#   Cierran      = avisos cerrados en el año (capacidad ejecutada)
#   Adelantos    = cierres del año de avisos que vencían en años posteriores
#   Atrasos      = cierres del año de avisos que vencían en años anteriores
#   Atender      = carga exigible: lo que vence hasta el año menos lo cerrado antes
#   Atendidos    = lo exigible que se atendió en el año
# Los avisos abiertos no tienen fecha real de cierre (no cuentan como cierres).
# ============================================================

LAST_FULL_YEAR = PARTIAL_YEAR - 1        # último año completo (2022)
CAPACITY_WINDOW = 5                      # capacidad operativa = promedio móvil de 5 años


def annual_management(d):
    if d.empty:
        return pd.DataFrame()
    yo = d["Año objetivo"]
    yc = d["Año cierre real"]               # NaN en avisos abiertos
    lo = int(min(yo.min(), yc.min() if yc.notna().any() else yo.min()))
    hi = int(max(yo.max(), yc.max() if yc.notna().any() else yo.max()))
    rows = []
    for f in range(lo, hi + 1):
        rows.append({
            "Año": f,
            "Objetivo": int((yo == f).sum()),
            "Abren": int((d["Año"] == f).sum()),
            "Anticipos": int(((yo == f) & (yc < f)).sum()),
            "Del año": int(((yo == f) & (yc == f)).sum()),
            "Pendientes": int(((yo == f) & (yc > f)).sum()),
            "Cierran": int((yc == f).sum()),
            "Adelantos": int(((yc == f) & (yc < yo)).sum()),
            "Atrasos": int(((yc == f) & (yc > yo)).sum()),
            "Atender": int((yo <= f).sum() - ((yo < f) & (yc < f)).sum()),
            "Atendidos": int((((yo <= f) & (yc == f)) | ((yo == f) & (yc <= f))).sum()),
        })
    g = pd.DataFrame(rows)
    g["Resueltos del año"] = g["Del año"] + g["Anticipos"]
    g["% resuelto"] = np.where(g["Objetivo"] > 0, g["Resueltos del año"] / g["Objetivo"].clip(lower=1) * 100, np.nan)
    g["No atendidos"] = g["Atender"] - g["Atendidos"]
    full = g["Año"] <= LAST_FULL_YEAR
    g["Capacidad operativa"] = (g["Cierran"].where(full)
                                .rolling(window=CAPACITY_WINDOW, min_periods=CAPACITY_WINDOW).mean())
    return g


def capacity_story(g):
    """Indicadores para decidir si falta personal o si el atraso es de desempeño."""
    out = {"valid": False}
    if g is None or g.empty:
        return out
    full = g[(g["Año"] <= LAST_FULL_YEAR) & ((g["Objetivo"] > 0) | (g["Cierran"] > 0))]
    if full.empty or full["Cierran"].sum() == 0 or full["Objetivo"].sum() == 0:
        return out
    due, closed = int(full["Objetivo"].sum()), int(full["Cierran"].sum())
    recent = full.tail(CAPACITY_WINDOW)
    now = g[g["Año"].eq(PARTIAL_YEAR)]
    exig = int(now["Atender"].iat[0]) if len(now) else int(full["Atender"].iat[-1])
    cap = float(recent["Cierran"].mean())
    deficit = full[full["Cierran"] < full["Objetivo"]]
    gap = (deficit["Objetivo"] - deficit["Cierran"])
    res = full[full["Objetivo"] >= 10]
    out.update(
        valid=True,
        y0=int(full["Año"].min()), y1=int(full["Año"].max()),
        r0=int(recent["Año"].min()), r1=int(recent["Año"].max()),
        due=due, closed=closed, coverage=pct(closed, due),
        cap=cap, dem=float(recent["Objetivo"].mean()), cap_cov=pct(cap, recent["Objetivo"].mean()),
        del_ano=int(full["Del año"].sum()), adel=int(full["Adelantos"].sum()), atr=int(full["Atrasos"].sum()),
        late=int(full["Pendientes"].sum()),
        adel_share=pct(full["Adelantos"].sum(), closed), atr_share=pct(full["Atrasos"].sum(), closed),
        del_share=pct(full["Del año"].sum(), closed),
        n_years=len(full), n_deficit=len(deficit),
        worst_def_year=int(deficit.loc[gap.idxmax(), "Año"]) if len(deficit) else None,
        worst_def=int(gap.max()) if len(deficit) else 0,
        exig=exig, exig_year=PARTIAL_YEAR if len(now) else int(full["Año"].iat[-1]),
        years_to_clear=(exig / cap) if cap else np.nan,
        exig_first=int(full["Atender"].iat[0]),
        res_best_year=int(res.loc[res["% resuelto"].idxmax(), "Año"]) if len(res) else None,
        res_best=float(res["% resuelto"].max()) if len(res) else np.nan,
        res_meet=int((res["% resuelto"] >= META_SLA).sum()) if len(res) else 0,
        res_n=len(res),
        future_due={int(r.Año): int(r.Objetivo) for r in g[g["Año"] > LAST_FULL_YEAR].itertuples()},
    )
    return out


def capacity_verdict(cs):
    """Titular de la conclusión según lo que muestren los datos."""
    if not cs.get("valid"):
        return ("No hay datos suficientes para concluir", "Quita algún filtro para ver la historia completa.")
    cov, adel = cs["coverage"], cs["adel_share"]
    if cov >= 90 and adel >= 15:
        head = "No nos falta personal: nos falta foco."
    elif cov >= 90:
        head = "La capacidad alcanza: el atraso está en la ejecución."
    elif adel >= 15:
        head = "Falta capacidad, y además la usamos en lo que no vence."
    else:
        head = "Nos falta capacidad para lo que vence cada año."
    body = (f"Entre {cs['y0']} y {cs['y1']} vencían {fmt_int(cs['due'])} avisos y cerramos {fmt_int(cs['closed'])} "
            f"({fmt_pct(cs['coverage'])}). Pero el {fmt_pct(cs['adel_share'])} de esos cierres fueron avisos que "
            f"todavía no vencían, mientras {fmt_int(cs['late'])} avisos se dejaron vencer y se cerraron tarde.")
    return head, body


# ---------------- Gráficas ----------------

def _actual(g):
    return g[(g["Año"] <= PARTIAL_YEAR) & ((g["Objetivo"] > 0) | (g["Cierran"] > 0))]


def fig_closure_destination(g):
    """¿A qué se dedicó cada cierre? frente a lo que vencía en el año."""
    v = _actual(g) if g is not None and not g.empty else g
    if v is None or v.empty:
        return empty_fig()
    x = v["Año"].astype(int).tolist()
    fig = go.Figure()
    for col, name, color in (("Del año", "Cierres de lo que vencía en el año", BLUE),
                             ("Atrasos", "Cierres de lo vencido en años anteriores", AMBER),
                             ("Adelantos", "Cierres de avisos que aún no vencían", RED)):
        fig.add_trace(go.Bar(
            x=x, y=v[col], name=name, marker=dict(color=color, line=dict(width=0)),
            customdata=_cd(v["Cierran"]),
            hovertemplate=f"<b>%{{x}}</b><br>{name}: %{{y:,}} de %{{customdata[0]:,}} cierres<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=x, y=v["Objetivo"], name="Lo que vencía en el año", mode="lines+markers",
        line=dict(color=NAVY, width=2.5, dash="dot"), marker=dict(size=7, color=NAVY, line=dict(color="white", width=1)),
        hovertemplate="Vencían en el año: %{y:,}<extra></extra>"))
    fig.update_layout(barmode="stack", hovermode="x unified")
    fig.update_yaxes(title="Avisos")
    _years_axis(fig, x, f"Año · *{PARTIAL_YEAR} parcial (hasta el corte)" if PARTIAL_YEAR in x else "Año")
    base_layout(fig, 360, True)
    fig.update_layout(margin=dict(l=14, r=14, t=62, b=48))
    return fig


def fig_capacity_vs_due(g, cs):
    if g is None or g.empty:
        return empty_fig()
    v = g[(g["Objetivo"] > 0) | (g["Cierran"] > 0)]
    x = v["Año"].astype(int).tolist()
    future = [y > PARTIAL_YEAR for y in x]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=x, y=v["Objetivo"], name="Avisos que vencen (objetivo)",
        marker=dict(color=[tint(NEUTRAL, .45) if f else NEUTRAL for f in future], line=dict(width=0)),
        hovertemplate="<b>%{x}</b><br>Vencen en el año: %{y:,}<extra></extra>"))
    act = v[v["Año"] <= PARTIAL_YEAR]
    fig.add_trace(go.Scatter(
        x=act["Año"], y=act["Cierran"], name="Cierres del año (capacidad ejecutada)", mode="lines+markers",
        line=dict(color=NAVY, width=2.5),
        marker=dict(size=7, color=NAVY, symbol=["circle-open" if y == PARTIAL_YEAR else "circle" for y in act["Año"]],
                    line=dict(color=NAVY, width=1.5)),
        hovertemplate="Cerrados: %{y:,}<extra></extra>"))
    cap = v.dropna(subset=["Capacidad operativa"])
    if len(cap):
        fig.add_trace(go.Scatter(
            x=cap["Año"], y=cap["Capacidad operativa"], name=f"Capacidad operativa (promedio {CAPACITY_WINDOW} años)",
            mode="lines", line=dict(color=CYAN, width=3),
            hovertemplate="Capacidad (5 años): %{y:,.0f}<extra></extra>"))
        last = cap.iloc[-1]
        proj = [y for y in x if y > int(last["Año"])]
        if proj:
            fig.add_trace(go.Scatter(
                x=[int(last["Año"])] + proj, y=[last["Capacidad operativa"]] * (len(proj) + 1),
                name="Capacidad actual proyectada", mode="lines", line=dict(color=CYAN, width=2, dash="dash"),
                hovertemplate="Capacidad actual: %{y:,.0f}<extra></extra>"))
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(title="Avisos", rangemode="tozero")
    _years_axis(fig, x, "Año objetivo · barras claras: vencen después del corte (avisos ya registrados)")
    base_layout(fig, 300, True)
    fig.update_layout(margin=dict(l=14, r=14, t=62, b=48))
    return fig


def fig_cumulative_capacity(g, cs):
    if not cs.get("valid"):
        return empty_fig()
    v = g[(g["Año"] >= cs["y0"]) & (g["Año"] <= cs["y1"])]
    x = v["Año"].astype(int).tolist()
    due, clo = v["Objetivo"].cumsum(), v["Cierran"].cumsum()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=due, name="Vencido acumulado", mode="lines+markers",
                             line=dict(color=NEUTRAL, width=3), marker=dict(size=6, color=NEUTRAL),
                             hovertemplate="Vencido acumulado: %{y:,}<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=clo, name="Cerrado acumulado", mode="lines+markers",
                             line=dict(color=NAVY, width=3), marker=dict(size=6, color=NAVY),
                             fill="tonexty", fillcolor="rgba(198,40,40,0.12)",
                             hovertemplate="Cerrado acumulado: %{y:,}<extra></extra>"))
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(title="Avisos acumulados", rangemode="tozero")
    _years_axis(fig, x, "Año")
    base_layout(fig, 300, True)
    fig.update_layout(margin=dict(l=14, r=14, t=40, b=48))
    return fig


def fig_early_vs_late(g, cs):
    if not cs.get("valid"):
        return empty_fig()
    v = g[(g["Año"] >= cs["y0"]) & (g["Año"] <= cs["y1"])]
    x = v["Año"].astype(int).tolist()
    fig = go.Figure()
    fig.add_trace(go.Bar(x=x, y=v["Adelantos"], name="Capacidad usada en avisos que aún no vencían",
                         marker=dict(color=RED, line=dict(width=0)),
                         hovertemplate="<b>%{x}</b><br>Cierres adelantados: %{y:,}<extra></extra>"))
    fig.add_trace(go.Bar(x=x, y=v["Pendientes"], name="Avisos que vencían en el año y se cerraron tarde",
                         marker=dict(color=AMBER, line=dict(width=0)),
                         hovertemplate="<b>%{x}</b><br>Vencían ese año y se cerraron tarde: %{y:,}<extra></extra>"))
    fig.update_layout(barmode="group", bargap=.2, hovermode="x unified")
    fig.update_yaxes(title="Avisos")
    _years_axis(fig, x, "Año")
    base_layout(fig, 300, True)
    fig.update_layout(margin=dict(l=14, r=14, t=62, b=48))
    return fig


def fig_resolved_share(g, cs):
    if not cs.get("valid"):
        return empty_fig()
    v = g[(g["Año"] >= cs["y0"]) & (g["Año"] <= cs["y1"]) & (g["Objetivo"] > 0)]
    x = v["Año"].astype(int).tolist()
    rates = v["% resuelto"].tolist()
    labels = [f"{r:.0f}%" for r in rates]
    fig = go.Figure(go.Bar(
        x=x, y=rates, text=labels, cliponaxis=False,
        marker=dict(color=[sla_color(r) for r in rates], cornerradius=6, line=dict(width=0)),
        customdata=_cd(v["Objetivo"], v["Del año"], v["Anticipos"]),
        hovertemplate=("<b>%{x}</b><br>Resuelto en su año: %{y:.1f}% de %{customdata[0]:,} que vencían<br>"
                       "En su año: %{customdata[1]:,} · anticipados: %{customdata[2]:,}<extra></extra>")))
    meta_line(fig, META_SLA, "v")
    fig.update_yaxes(range=[0, 118], tickvals=[0, 20, 40, 60, 80, 100], ticksuffix="%",
                     title="% resuelto en su año objetivo")
    _years_axis(fig, x, "Año objetivo")
    base_layout(fig, 300, False)
    fig.update_layout(margin=dict(l=14, r=58, t=24, b=48))
    meta_label_outside(fig, META_SLA, "v")
    labels_clear_of_meta(fig, x, rates, labels, META_SLA, 118, "v")
    return fig


def fig_exigible(g, cs):
    if not cs.get("valid"):
        return empty_fig()
    v = g[(g["Año"] >= cs["y0"]) & (g["Año"] <= PARTIAL_YEAR)]
    x = v["Año"].astype(int).tolist()
    fig = go.Figure()
    fig.add_trace(go.Bar(x=x, y=v["Atender"], name="Carga exigible (vence en el año + vencido pendiente)",
                         marker=dict(color=tint(BLUE, .52), line=dict(width=0)),
                         hovertemplate="<b>%{x}</b><br>Exigible: %{y:,}<extra></extra>"))
    fig.add_trace(go.Bar(x=x, y=v["No atendidos"], name="No atendido en el año", text=v["No atendidos"],
                         textposition="inside", marker=dict(color=RED, line=dict(width=0)),
                         hovertemplate="No atendido: %{y:,}<extra></extra>"))
    cap = v.dropna(subset=["Capacidad operativa"])
    if len(cap):
        fig.add_trace(go.Scatter(x=cap["Año"], y=cap["Capacidad operativa"], mode="lines",
                                 name=f"Capacidad operativa ({CAPACITY_WINDOW} años)",
                                 line=dict(color=CYAN, width=3),
                                 hovertemplate="Capacidad: %{y:,.0f}<extra></extra>"))
        last = cap.iloc[-1]
        if PARTIAL_YEAR in x and int(last["Año"]) < PARTIAL_YEAR:
            fig.add_trace(go.Scatter(x=[int(last["Año"]), PARTIAL_YEAR], y=[last["Capacidad operativa"]] * 2,
                                     mode="lines", name="Capacidad actual", showlegend=False,
                                     line=dict(color=CYAN, width=2, dash="dash"), hoverinfo="skip"))
    fig.update_layout(barmode="overlay", hovermode="x unified")
    fig.update_yaxes(title="Avisos", rangemode="tozero")
    _years_axis(fig, x, f"Año · *{PARTIAL_YEAR}: exigible al corte" if PARTIAL_YEAR in x else "Año")
    base_layout(fig, 430, True)
    fig.update_traces(textfont=dict(color="white", size=11), selector=dict(type="bar"))
    fig.update_layout(margin=dict(l=14, r=14, t=62, b=48))
    return fig


# ============================================================
# RED DE TRANSMISIÓN: indicadores por línea y por torre
# ============================================================

def _flags(d):
    """Columnas auxiliares 0/1 para agregar por línea, torre o municipio."""
    closed = d["Estado aviso"].eq("Cerrado")
    opened = d["Estado aviso"].eq("Abierto")
    late = d["Tiempo aviso"].eq("Atrasado")
    return d.assign(
        _cerr=closed.astype(int),
        _cerr_ok=(closed & d["Tiempo aviso"].eq("A tiempo")).astype(int),
        _cerr_late=(closed & late).astype(int),
        _abierto=opened.astype(int),
        _venc=(opened & late).astype(int),
        _abierto_ok=(opened & d["Tiempo aviso"].eq("A tiempo")).astype(int),
        _dias_cierre=d["Días abierto"].where(closed),
        _dias_abierto=d["Días abierto"].where(opened),
    )

def _mode(s):
    m = s[s.ne("Sin dato")].mode()
    return m.iat[0] if not m.empty else "Sin dato"

def build_line_stats(d):
    g = d[d["Linea"].ne("Sin dato")]
    cols = ["Linea", "Avisos", "Cerrados", "A_tiempo", "Abiertos", "Vencidos",
            "Mediana_dias", "Torres", "CTE", "Tipo", "Departamentos", "Cumplimiento"]
    if g.empty:
        return pd.DataFrame(columns=cols)
    s = _flags(g).groupby("Linea").agg(
        Avisos=("Aviso", "size"), Cerrados=("_cerr", "sum"), A_tiempo=("_cerr_ok", "sum"),
        Abiertos=("_abierto", "sum"), Vencidos=("_venc", "sum"),
        Mediana_dias=("_dias_cierre", "median"), Torres=("Torre", "nunique"),
        CTE=("CTE", _mode), Tipo=("Tipo de aviso", _mode),
        Departamentos=("Departamento", lambda x: ", ".join(sorted({v for v in x if v != "Sin dato"}))),
    ).reset_index()
    s["Cumplimiento"] = np.where(s["Cerrados"] > 0, s["A_tiempo"] / s["Cerrados"].clip(lower=1) * 100, np.nan)
    return s[cols]

def build_tower_stats(d):
    g = d[d["Linea"].ne("Sin dato") & d["Torre"].ne("Sin dato")].dropna(subset=["Latitud", "Longitud"])
    if g.empty:
        return pd.DataFrame()
    t = _flags(g).groupby(["Linea", "Torre"]).agg(
        Lat=("Latitud", "median"), Lon=("Longitud", "median"), Torre_n=("Torre n", "first"),
        Municipio=("Municipio", _mode), Departamento=("Departamento", _mode),
        Avisos=("Aviso", "nunique"), Cerrados=("_cerr", "sum"),
        Cerrados_a_tiempo=("_cerr_ok", "sum"), Cerrados_atrasados=("_cerr_late", "sum"),
        Abiertos=("_abierto", "sum"), Pendientes_en_plazo=("_abierto_ok", "sum"),
        Vencidos=("_venc", "sum"), Mediana_dias_abierto=("_dias_abierto", "median"),
        Max_dias_abierto=("_dias_abierto", "max"), Mediana_dias_cierre=("_dias_cierre", "median"),
        Tipo=("Tipo de aviso", _mode), Prioridad=("Prioridad", _mode), CTE=("CTE", _mode),
    ).reset_index()
    t["Cumplimiento"] = np.where(
        t["Cerrados"] > 0,
        t["Cerrados_a_tiempo"] / t["Cerrados"] * 100,
        np.nan
    )
    return t.sort_values(["Linea", "Torre_n", "Torre"])

# ============================================================
# MAPAS (Folium / Leaflet)
# ============================================================

COLOMBIA_DEPARTMENTS_GEOJSON_URL = (
    "https://raw.githubusercontent.com/ytolosa/mapas-colombia/main/"
    "output/geojson/col_departamentos_inset_nacional.geojson"
)
_COLOMBIA_GEOJSON_CACHE = None

COLOMBIA_GEOJSON_FILE = os.path.join(BASE_DIR, "data", "colombia_departamentos.geojson")
GEOJSON_TOLERANCE = 0.005   # grados (~550 m): invisible a la escala del mapa, mucho más liviano
COLOMBIA_BOUNDS = [[-4.5, -82.5], [13.7, -66.5]]   # [sur-oeste, norte-este], incluye San Andrés

def _rdp(points, tol2):
    """Ramer–Douglas–Peucker iterativo: quita vértices que no cambian la forma."""
    n = len(points)
    if n < 3:
        return points
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        x1, y1 = points[i]
        x2, y2 = points[j]
        dx, dy = x2 - x1, y2 - y1
        seg2 = dx * dx + dy * dy
        dmax, idx = -1.0, -1
        for k in range(i + 1, j):
            px, py = points[k]
            if seg2 == 0:
                d = (px - x1) ** 2 + (py - y1) ** 2
            else:
                t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg2))
                d = (px - (x1 + t * dx)) ** 2 + (py - (y1 + t * dy)) ** 2
            if d > dmax:
                dmax, idx = d, k
        if idx != -1 and dmax > tol2:
            keep[idx] = True
            stack.append((i, idx))
            stack.append((idx, j))
    return [p for p, k in zip(points, keep) if k]

def _simplify_ring(ring, tol):
    pts = [(round(float(c[0]), 3), round(float(c[1]), 3)) for c in ring]
    simple = _rdp(pts, tol * tol)
    # Islas muy pequeñas (p. ej. Providencia): si se colapsan, se conserva el anillo redondeado.
    out = simple if len(simple) >= 4 else pts
    return [list(p) for p in out]

def _simplify_geometry(geom, tol):
    t = geom.get("type")
    if t == "Polygon":
        geom["coordinates"] = [_simplify_ring(r, tol) for r in geom["coordinates"]]
    elif t == "MultiPolygon":
        geom["coordinates"] = [[_simplify_ring(r, tol) for r in poly] for poly in geom["coordinates"]]
    return geom

def simplify_geojson(gj, tol=GEOJSON_TOLERANCE):
    for feat in gj.get("features", []):
        if feat.get("geometry"):
            _simplify_geometry(feat["geometry"], tol)
    return gj

def load_colombia_departments_geojson():
    """
    Límites departamentales de Colombia. Orden de búsqueda:
    1) data/colombia_departamentos.geojson (local, instantáneo y sin internet);
    2) descarga única desde GitHub, se simplifica y se guarda en (1) para las siguientes veces.
    """
    global _COLOMBIA_GEOJSON_CACHE
    if _COLOMBIA_GEOJSON_CACHE is not None:
        return _COLOMBIA_GEOJSON_CACHE
    try:
        if os.path.exists(COLOMBIA_GEOJSON_FILE):
            with open(COLOMBIA_GEOJSON_FILE, encoding="utf-8") as f:
                local = json.load(f)
            if local.get("features"):
                _COLOMBIA_GEOJSON_CACHE = local
                return local
    except Exception:
        pass
    try:
        import urllib.request
        req = urllib.request.Request(
            COLOMBIA_DEPARTMENTS_GEOJSON_URL,
            headers={"User-Agent": "Dashboard-Avisos-Equipo2/2.0"}
        )
        with urllib.request.urlopen(req, timeout=8) as response:
            raw = json.loads(response.read().decode("utf-8"))
        _COLOMBIA_GEOJSON_CACHE = simplify_geojson(raw)
        try:
            with open(COLOMBIA_GEOJSON_FILE, "w", encoding="utf-8") as f:
                json.dump(_COLOMBIA_GEOJSON_CACHE, f, ensure_ascii=False, separators=(",", ":"))
        except Exception:
            pass
    except Exception:
        _COLOMBIA_GEOJSON_CACHE = {}
    return _COLOMBIA_GEOJSON_CACHE

DEPARTMENT_CAPITALS = [
    ("Amazonas","Leticia",-4.2153,-69.9406),("Antioquia","Medellín",6.2442,-75.5812),
    ("Arauca","Arauca",7.0847,-70.7591),("Atlántico","Barranquilla",10.9685,-74.7813),
    ("Bogotá, D.C.","Bogotá",4.7110,-74.0721),("Bolívar","Cartagena",10.3910,-75.4794),
    ("Boyacá","Tunja",5.5353,-73.3678),("Caldas","Manizales",5.0703,-75.5138),
    ("Caquetá","Florencia",1.6144,-75.6062),("Casanare","Yopal",5.3378,-72.3959),
    ("Cauca","Popayán",2.4448,-76.6147),("Cesar","Valledupar",10.4631,-73.2532),
    ("Chocó","Quibdó",5.6947,-76.6611),("Córdoba","Montería",8.7480,-75.8814),
    ("Cundinamarca","Bogotá",4.7110,-74.0721),("Guainía","Inírida",3.8653,-67.9239),
    ("Guaviare","San José del Guaviare",2.5729,-72.6459),("Huila","Neiva",2.9273,-75.2819),
    ("La Guajira","Riohacha",11.5444,-72.9072),("Magdalena","Santa Marta",11.2408,-74.1990),
    ("Meta","Villavicencio",4.1420,-73.6266),("Nariño","Pasto",1.2136,-77.2811),
    ("Norte de Santander","Cúcuta",7.8891,-72.4967),("Putumayo","Mocoa",1.1493,-76.6470),
    ("Quindío","Armenia",4.5339,-75.6811),("Risaralda","Pereira",4.8087,-75.6906),
    ("San Andrés y Providencia","San Andrés",12.5847,-81.7006),("Santander","Bucaramanga",7.1193,-73.1227),
    ("Sucre","Sincelejo",9.3047,-75.3978),("Tolima","Ibagué",4.4389,-75.2322),
    ("Valle del Cauca","Cali",3.4516,-76.5320),("Vaupés","Mitú",1.2530,-70.2340),
    ("Vichada","Puerto Carreño",6.1890,-67.4859),
]

def _map_unavailable(msg):
    return html.Div(msg, className="chart-subtitle", style={"padding": "40px 10px", "textAlign": "center"})

def _base_map(lats, lons, height, default_base="topo", pad=0.25):
    """Mapa base común: encuadre ajustado a los datos (no a todo el país)."""
    import folium
    lat_min, lat_max = float(min(lats)), float(max(lats))
    lon_min, lon_max = float(min(lons)), float(max(lons))
    m = folium.Map(location=[(lat_min + lat_max) / 2, (lon_min + lon_max) / 2], zoom_start=7,
                   tiles=None, control_scale=True, prefer_canvas=True, zoom_control=True,
                   width="100%", height="100%",
                   # Solo Colombia: no se puede arrastrar fuera del país ni alejar hasta el mundo
                   min_zoom=4, max_bounds=True,
                   min_lat=COLOMBIA_BOUNDS[0][0], min_lon=COLOMBIA_BOUNDS[0][1],
                   max_lat=COLOMBIA_BOUNDS[1][0], max_lon=COLOMBIA_BOUNDS[1][1])
    bases = {
        "claro": dict(tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
                      attr="Tiles © Esri", name="Fondo claro"),
        "topo": dict(tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
                     attr="Tiles © Esri", name="Relieve y vías"),
        "osm": dict(tiles="OpenStreetMap", name="Calles y caminos"),
    }
    order = [default_base] + [k for k in bases if k != default_base]
    for k in order:
        # no_wrap + bounds: Leaflet solo pide las teselas que caen sobre Colombia
        folium.TileLayer(overlay=False, control=True, show=(k == default_base),
                         no_wrap=True, bounds=COLOMBIA_BOUNDS, **bases[k]).add_to(m)

    geojson = load_colombia_departments_geojson()
    m._limits_layer = None
    if isinstance(geojson, dict) and geojson.get("features"):
        # control=False: se activa/desactiva desde el panel «Filtrar la lectura del mapa».
        m._limits_layer = folium.GeoJson(
            geojson, name="Límites departamentales",
            style_function=lambda feature: {"color": "#8FA6C5", "weight": 1.0, "opacity": .85,
                                            "fillColor": "#EAF0F8", "fillOpacity": .06},
            show=True, control=False
        )
        m._limits_layer.add_to(m)
    m._data_bounds = [[lat_min - pad, lon_min - pad], [lat_max + pad, lon_max + pad]]
    m.fit_bounds(m._data_bounds, padding=(10, 10))

    # Fichas homogéneas: a la derecha del elemento y siempre dentro del mapa.
    from branca.element import Element
    m.get_root().html.add_child(Element("""
    <style>
      .leaflet-tooltip.gestion-tooltip {
        white-space: normal !important;
        max-width: 390px !important;
        min-width: 260px;
        max-height: 62vh;
        overflow-y: auto;
        overflow-wrap: anywhere;
        box-sizing: border-box;
        padding: 9px 11px;
        border: 1px solid #C8D5E8;
        border-radius: 8px;
        box-shadow: 0 3px 14px rgba(15, 39, 78, .22);
        color: #1A2540;
        background: rgba(255,255,255,.98);
        font: 12px/1.5 Arial, sans-serif;
        z-index: 10000;
      }
      .leaflet-tooltip.gestion-tooltip:before {
        display: none;
      }
    </style>
    """))
    map_name = m.get_name()
    # Importante: Folium registra primero este bloque en el HTML y crea el
    # objeto Leaflet después. Diferimos la suscripción para evitar ejecutar
    # map.on() antes de que exista el mapa (lo que dejaba el iframe en blanco).
    m.get_root().script.add_child(Element(f"""
    window.setTimeout(function() {{
      const map = {map_name};
      if (!map || !map.on) return;
      map.on('tooltipopen', function(event) {{
        const tooltip = event.tooltip;
        requestAnimationFrame(function() {{
          const el = tooltip.getElement();
          if (!el) return;
          const mapRect = map.getContainer().getBoundingClientRect();
          const tipRect = el.getBoundingClientRect();
          const pad = 18;
          let dx = 0, dy = 0;
          if (tipRect.left < mapRect.left + pad) dx = mapRect.left + pad - tipRect.left;
          if (tipRect.right > mapRect.right - pad) dx = mapRect.right - pad - tipRect.right;
          if (tipRect.top < mapRect.top + pad) dy = mapRect.top + pad - tipRect.top;
          if (tipRect.bottom > mapRect.bottom - pad) dy = mapRect.bottom - pad - tipRect.bottom;
          if (dx !== 0 || dy !== 0) map.panBy([-dx, -dy], {{animate: false}});
        }});
      }});
    }}, 0);
    """))
    return m

def _add_capitals(m, departments):
    """Punto azul + nombre de la capital, solo para los departamentos presentes en los datos."""
    import folium
    present = {_norm(x) for x in departments if x != "Sin dato"}
    group = folium.FeatureGroup(name="Capitales departamentales", show=True, control=False)
    seen = set()
    for dept, cap, lat, lon in DEPARTMENT_CAPITALS:
        if _norm(dept) not in present or cap in seen:
            continue
        seen.add(cap)
        folium.CircleMarker([lat, lon], radius=3, color=NAVY, weight=1, fill=True,
                            fill_color=NAVY, fill_opacity=1, tooltip=f"{cap} (capital de {dept})").add_to(group)
        folium.Marker([lat, lon], icon=folium.DivIcon(
            icon_size=(140, 16), icon_anchor=(-6, 8),
            html=(f"<div style='font:600 11px Arial,sans-serif;color:{NAVY};white-space:nowrap;"
                  f"text-shadow:0 0 3px #fff,0 0 3px #fff,0 0 3px #fff'>{cap}</div>"))).add_to(group)
    group.add_to(m)
    return group, len(seen)

MAP_HEIGHT = 560          # alto del mapa integrado (px)
MAP_PANEL_WIDTH = 278     # ancho del panel de filtros dentro del mapa (px)

def _map_filter_panel(m, sections, draw_order, height):
    """
    Leyenda interactiva: cada categoría de la leyenda es una casilla que muestra
    u oculta sus elementos en el mapa. Incluye vistas rápidas («Ver todo»,
    «Solo lo crítico», «Ocultar todo») y una casilla por familia de capas.
    Todo ocurre dentro del mapa (sin recargar el tablero).

    sections: [{"title", "unit", "hint", "items": [(key, label, color, shape,
               folium_layer, count, is_critical)], "reference": bool}]
    """
    from branca.element import Element

    layers_js, cfg_sections = [], []
    for sec in sections:
        items = []
        for key, label, color, shape, layer, count, critical in sec["items"]:
            if layer is None:
                continue
            layers_js.append(f"{json.dumps(key)}: {layer.get_name()}")
            items.append({"key": key, "label": label, "color": color, "shape": shape,
                          "count": None if count is None else int(count), "critical": bool(critical)})
        if items:
            cfg_sections.append({"title": sec["title"], "unit": sec.get("unit", ""),
                                 "hint": sec.get("hint", ""), "reference": bool(sec.get("reference")),
                                 "items": items})
    present = {it["key"] for s in cfg_sections for it in s["items"]}
    cfg = {
        "sections": cfg_sections,
        "order": [k for k in draw_order if k in present],
        "bounds": getattr(m, "_data_bounds", None),
        "panelWidth": MAP_PANEL_WIDTH,
    }

    m.get_root().html.add_child(Element(f"""
    <style>
      .mf-panel {{ width:{MAP_PANEL_WIDTH}px; background:rgba(255,255,255,.97); border:1px solid #C8D5E8;
        border-radius:10px; box-shadow:0 3px 14px rgba(15,39,78,.20); font:12px/1.35 Arial,sans-serif;
        color:#1A2540; overflow:hidden; }}
      .mf-head {{ display:flex; align-items:center; justify-content:space-between; gap:8px;
        background:{NAVY}; color:#fff; padding:8px 10px; cursor:pointer; user-select:none; }}
      .mf-head b {{ font-size:12.5px; letter-spacing:.02em; }}
      .mf-head span {{ font-size:11px; opacity:.85; white-space:nowrap; }}
      .mf-body {{ max-height:calc(100vh - 90px); overflow-y:auto; padding:8px 10px 6px; }}
      .mf-panel.collapsed .mf-body {{ display:none; }}
      .mf-presets {{ display:flex; gap:5px; margin-bottom:8px; }}
      .mf-presets button {{ flex:1; border:1px solid #C8D5E8; background:#F4F7FB; color:{NAVY};
        border-radius:6px; padding:5px 3px; font:600 11px Arial,sans-serif; cursor:pointer; }}
      .mf-presets button:hover {{ background:#E3ECFA; border-color:{BLUE}; }}
      .mf-presets button.active {{ background:{BLUE}; border-color:{BLUE}; color:#fff; }}
      .mf-sec {{ border-top:1px solid #E3E9F2; padding:6px 0 4px; }}
      .mf-sec-title {{ display:flex; align-items:center; gap:6px; font-weight:700; color:{NAVY};
        font-size:12px; cursor:pointer; }}
      .mf-hint {{ color:#53627A; font-size:10.5px; margin:1px 0 3px 21px; }}
      .mf-item {{ display:flex; align-items:center; gap:7px; padding:2px 0 2px 21px; cursor:pointer; }}
      .mf-item:hover {{ background:#F4F7FB; border-radius:5px; }}
      .mf-item.off .mf-lbl, .mf-item.off .mf-sym {{ opacity:.35; }}
      .mf-item.empty {{ cursor:default; }}
      .mf-item.empty .mf-lbl, .mf-item.empty .mf-sym, .mf-item.empty .mf-n {{ opacity:.35; }}
      .mf-item input, .mf-sec-title input {{ margin:0; cursor:pointer; accent-color:{BLUE}; }}
      .mf-lbl {{ flex:1; }}
      .mf-n {{ color:#53627A; font-size:11px; font-variant-numeric:tabular-nums; }}
      .mf-sym {{ display:inline-block; flex:0 0 auto; }}
      .mf-sym.line {{ width:20px; height:5px; border-radius:3px; }}
      .mf-sym.dot {{ width:13px; height:13px; border-radius:50%; border:1px solid #fff; box-shadow:0 0 0 1px rgba(0,0,0,.08); }}
      .mf-sym.tower {{ width:9px; height:9px; border-radius:50%; border:1.5px solid #fff; box-shadow:0 0 0 1px rgba(0,0,0,.25); margin:0 2px; }}
      .mf-sym.cap {{ width:6px; height:6px; border-radius:50%; margin:0 4px; }}
      .mf-sym.outline {{ width:14px; height:10px; border:1.5px solid; border-radius:2px; background:transparent !important; }}
      .mf-foot {{ border-top:1px solid #E3E9F2; color:#53627A; font-size:10.5px; padding:6px 0 2px; }}
    </style>
    """))

    m.get_root().script.add_child(Element(f"""
    (function() {{
      var CFG = {json.dumps(cfg, ensure_ascii=False)};
      function init(tries) {{
        var map, layers;
        try {{
          map = {m.get_name()};
          layers = {{{", ".join(layers_js)}}};
        }} catch (e) {{ map = null; }}
        if (!map || !map.addLayer || typeof L === 'undefined') {{
          if (tries < 40) window.setTimeout(function() {{ init(tries + 1); }}, 50);
          return;
        }}
        var state = {{}};
        CFG.order.forEach(function(k) {{ state[k] = true; }});
        var keysBySection = CFG.sections.map(function(s) {{
          return s.items.map(function(it) {{ return it.key; }});
        }});
        var criticalKeys = {{}};
        CFG.sections.forEach(function(s) {{
          s.items.forEach(function(it) {{ if (it.critical || s.reference) criticalKeys[it.key] = true; }});
        }});
        var referenceKeys = {{}};
        CFG.sections.forEach(function(s) {{
          if (s.reference) s.items.forEach(function(it) {{ referenceKeys[it.key] = true; }});
        }});

        function esc(t) {{
          return String(t).replace(/[&<>"]/g, function(c) {{
            return {{'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}}[c];
          }});
        }}
        function symbol(it) {{
          var st = it.shape === 'outline' ? 'border-color:' + it.color : 'background:' + it.color;
          return '<span class="mf-sym ' + it.shape + '" style="' + st + '"></span>';
        }}

        var html = '<div class="mf-head" data-act="toggle"><b>Filtrar la lectura del mapa</b>'
                 + '<span class="mf-caret">ocultar</span></div><div class="mf-body">'
                 + '<div class="mf-presets">'
                 + '<button type="button" data-preset="all">Ver todo</button>'
                 + '<button type="button" data-preset="critical">Solo lo crítico</button>'
                 + '<button type="button" data-preset="none">Ocultar todo</button></div>';
        CFG.sections.forEach(function(s, i) {{
          html += '<div class="mf-sec"><label class="mf-sec-title"><input type="checkbox" data-sec="' + i + '">'
                + esc(s.title) + '</label>';
          if (s.hint) html += '<div class="mf-hint">' + esc(s.hint) + '</div>';
          s.items.forEach(function(it) {{
            var empty = it.count === 0;
            var n = it.count === null ? '' : it.count.toLocaleString('es-CO');
            html += '<label class="mf-item' + (empty ? ' empty' : '') + '" data-key="' + it.key + '"'
                  + (s.unit && !empty ? ' title="' + n + ' ' + esc(s.unit) + '"' : '') + '>'
                  + '<input type="checkbox" data-key="' + it.key + '"' + (empty ? ' disabled' : '') + '>'
                  + symbol(it) + '<span class="mf-lbl">' + esc(it.label) + '</span>'
                  + '<span class="mf-n">' + n + '</span></label>';
          }});
          html += '</div>';
        }});
        html += '<div class="mf-foot">Marca o desmarca una categoría para mostrarla u ocultarla. '
              + 'Pasa el cursor sobre una línea, torre o municipio para ver su ficha.</div></div>';

        var panel;
        var Ctl = L.Control.extend({{
          options: {{ position: 'topleft' }},
          onAdd: function() {{
            panel = L.DomUtil.create('div', 'mf-panel');
            panel.innerHTML = html;
            L.DomEvent.disableClickPropagation(panel);
            L.DomEvent.disableScrollPropagation(panel);
            return panel;
          }}
        }});
        map.addControl(new Ctl());

        function redraw() {{
          CFG.order.forEach(function(k) {{
            var l = layers[k];
            if (l && map.hasLayer(l)) map.removeLayer(l);
          }});
          CFG.order.forEach(function(k) {{
            var l = layers[k];
            if (l && state[k]) map.addLayer(l);
          }});
          sync();
        }}
        function sync() {{
          panel.querySelectorAll('input[data-key]').forEach(function(cb) {{
            var k = cb.getAttribute('data-key');
            cb.checked = !!state[k];
            cb.closest('.mf-item').classList.toggle('off', !state[k]);
          }});
          panel.querySelectorAll('input[data-sec]').forEach(function(cb) {{
            var keys = keysBySection[+cb.getAttribute('data-sec')];
            var on = keys.filter(function(k) {{ return state[k]; }}).length;
            cb.checked = on === keys.length;
            cb.indeterminate = on > 0 && on < keys.length;
          }});
          var all = CFG.order.every(function(k) {{ return state[k]; }});
          var crit = CFG.order.every(function(k) {{ return !!state[k] === !!criticalKeys[k]; }});
          var none = CFG.order.every(function(k) {{ return !!state[k] === !!referenceKeys[k]; }});
          panel.querySelectorAll('button[data-preset]').forEach(function(b) {{
            var p = b.getAttribute('data-preset');
            b.classList.toggle('active', (p === 'all' && all) || (p === 'critical' && crit && !all) || (p === 'none' && none && !all));
          }});
        }}

        panel.addEventListener('change', function(ev) {{
          var t = ev.target;
          if (t.hasAttribute('data-key')) {{
            state[t.getAttribute('data-key')] = t.checked;
          }} else if (t.hasAttribute('data-sec')) {{
            keysBySection[+t.getAttribute('data-sec')].forEach(function(k) {{ state[k] = t.checked; }});
          }}
          redraw();
        }});
        panel.addEventListener('click', function(ev) {{
          var b = ev.target.closest('button[data-preset]');
          if (b) {{
            var p = b.getAttribute('data-preset');
            CFG.order.forEach(function(k) {{
              state[k] = p === 'all' ? true : (p === 'critical' ? !!criticalKeys[k] : !!referenceKeys[k]);
            }});
            redraw();
            return;
          }}
          if (ev.target.closest('[data-act="toggle"]')) {{
            var collapsed = panel.classList.toggle('collapsed');
            panel.querySelector('.mf-caret').textContent = collapsed ? 'mostrar' : 'ocultar';
          }}
        }});

        // En pantallas angostas el panel inicia plegado; en escritorio se deja
        // libre la franja que ocupa el panel al encuadrar los datos.
        var w = map.getContainer().clientWidth;
        if (w < 700) {{
          panel.classList.add('collapsed');
          panel.querySelector('.mf-caret').textContent = 'mostrar';
        }} else if (CFG.bounds) {{
          map.fitBounds(CFG.bounds, {{ paddingTopLeft: [CFG.panelWidth + 24, 12], paddingBottomRight: [12, 12] }});
        }}
        redraw();
      }}
      window.setTimeout(function() {{ init(0); }}, 0);
    }})();
    """))

def _iframe(m, title, height):
    return html.Iframe(
        srcDoc=m.get_root().render(), title=title,
        className="map-frame",
        style={"width": "100%", "border": "0", "borderRadius": "8px", "display": "block"}
    )

def _build_integrated_map(d):
    """
    Mapa integrado de red y riesgo municipal.
    Reúne en una sola vista las capas que antes estaban separadas:
    líneas de transmisión, torres, torres con vencidos y municipios.
    """
    try:
        import folium
    except ImportError:
        return _map_unavailable("Para visualizar el mapa integrado instala folium (pip install folium).")

    # Capa municipal: volumen total y estado del backlog por municipio.
    municipal = d.dropna(subset=["Latitud", "Longitud"]).copy()
    if not municipal.empty:
        municipal["Ubicación"] = municipal["Municipio"].astype(str) + ", " + municipal["Departamento"].astype(str)
        municipal = _flags(municipal).groupby(
            ["Ubicación", "Municipio", "Departamento"]
        ).agg(
            Latitud=("Latitud", "median"),
            Longitud=("Longitud", "median"),
            Avisos=("Aviso", "nunique"),
            Cerrados=("_cerr", "sum"),
            Cerrados_a_tiempo=("_cerr_ok", "sum"),
            Cerrados_atrasados=("_cerr_late", "sum"),
            Pendientes=("_abierto", "sum"),
            Pendientes_en_plazo=("_abierto_ok", "sum"),
            Vencidos=("_venc", "sum"),
            Mediana_dias_abierto=("_dias_abierto", "median"),
            Max_dias_abierto=("_dias_abierto", "max"),
            Mediana_dias_cierre=("_dias_cierre", "median"),
            Torres=("Torre", "nunique"),
            Lineas=("Linea", "nunique"),
            Tipo_predominante=("Tipo de aviso", _mode),
            Prioridad_predominante=("Prioridad", _mode),
            CTE=("CTE", _mode),
        ).reset_index()
        municipal["% pendientes"] = np.where(
            municipal["Avisos"] > 0,
            municipal["Pendientes"] / municipal["Avisos"] * 100,
            0
        )
        municipal["% cierres a tiempo"] = np.where(
            municipal["Cerrados"] > 0,
            municipal["Cerrados_a_tiempo"] / municipal["Cerrados"] * 100,
            np.nan
        )

    # Capas de red: estadísticas agregadas por línea y torre.
    towers = build_tower_stats(d)
    lines = build_line_stats(d)
    if not towers.empty and not lines.empty:
        lines = lines.set_index("Linea")
    else:
        lines = pd.DataFrame()

    # Un único encuadre que incluye todas las coordenadas de ambas vistas.
    lat_parts, lon_parts, departments = [], [], []
    if not municipal.empty:
        lat_parts.append(municipal["Latitud"].astype(float))
        lon_parts.append(municipal["Longitud"].astype(float))
        departments.extend(municipal["Departamento"].dropna().astype(str).tolist())
    if not towers.empty:
        lat_parts.append(towers["Lat"].astype(float))
        lon_parts.append(towers["Lon"].astype(float))
        departments.extend(towers["Departamento"].dropna().astype(str).tolist())

    if not lat_parts:
        return _map_unavailable("No hay coordenadas de municipios o torres para los filtros seleccionados.")

    all_lats = pd.concat(lat_parts, ignore_index=True)
    all_lons = pd.concat(lon_parts, ignore_index=True)
    height = MAP_HEIGHT
    m = _base_map(all_lats, all_lons, height, default_base="topo", pad=0.18)
    capitals_group, n_capitals = _add_capitals(m, departments)

    def _pending_color(value):
        if value < 33.333:
            return GREEN
        if value < 66.667:
            return AMBER
        return RED

    # Cada categoría de la leyenda es un grupo propio, para poder mostrarla u
    # ocultarla desde el panel «Filtrar la lectura del mapa».
    def _group(name):
        return folium.FeatureGroup(name=name, show=True, control=False)

    muni_groups = {c: _group(f"Municipios {c}") for c in (GREEN, AMBER, RED)}
    line_groups = {c: _group(f"Líneas {c}") for c in (NEUTRAL, GREEN, AMBER, RED)}
    tower_groups = {c: _group(f"Torres {c}") for c in (GREEN, AMBER, RED)}
    n_muni = {c: 0 for c in muni_groups}
    n_line = {c: 0 for c in line_groups}
    n_tower = {c: 0 for c in tower_groups}

    # 1. Municipios: tamaño por volumen total y color por proporción pendiente.
    if not municipal.empty:
        for _, r in municipal.sort_values("Avisos", ascending=False).iterrows():
            radius = float(np.clip(4 + np.sqrt(max(float(r["Avisos"]) - 1, 0)) * 4.1, 4, 18))
            med_open = f"{fmt_int(r['Mediana_dias_abierto'])} días" if not pd.isna(r["Mediana_dias_abierto"]) else "—"
            max_open = f"{fmt_int(r['Max_dias_abierto'])} días" if not pd.isna(r["Max_dias_abierto"]) else "—"
            med_close = f"{fmt_int(r['Mediana_dias_cierre'])} días" if not pd.isna(r["Mediana_dias_cierre"]) else "—"
            close_rate = fmt_pct(r["% cierres a tiempo"]) if not pd.isna(r["% cierres a tiempo"]) else "Sin cierres"
            color = _pending_color(float(r["% pendientes"]))
            popup = (
                f"<div style='font:12px/1.5 Arial,sans-serif;min-width:250px;color:#1A2540'>"
                f"<b style='font-size:14px;color:{NAVY}'>Municipio: {r['Ubicación']}</b><hr style='margin:5px 0;border:0;border-top:1px solid #D8E0EC'>"
                f"<b>Inventario de avisos</b><br>"
                f"Total registrados: <b>{fmt_int(r['Avisos'])}</b><br>"
                f"Cerrados: {fmt_int(r['Cerrados'])} · Pendientes: {fmt_int(r['Pendientes'])}<br>"
                f"Pendientes vencidos: <b style='color:{RED}'>{fmt_int(r['Vencidos'])}</b><br>"
                f"Pendientes dentro del plazo: {fmt_int(r['Pendientes_en_plazo'])}<br>"
                f"Cerrados a tiempo: {fmt_int(r['Cerrados_a_tiempo'])} · Cerrados atrasados: {fmt_int(r['Cerrados_atrasados'])}<br>"
                f"<b>Indicadores de gestión</b><br>"
                f"% de avisos pendientes: <b style='color:{color}'>{fmt_pct(r['% pendientes'])}</b><br>"
                f"% de cierres a tiempo: <b>{close_rate}</b><br>"
                f"Antigüedad mediana de pendientes: {med_open}<br>"
                f"Pendiente más antiguo: {max_open}<br>"
                f"Tiempo mediano de cierre: {med_close}</div>"
            )
            folium.CircleMarker(
                location=[float(r["Latitud"]), float(r["Longitud"])],
                radius=radius, color="#FFFFFF", weight=1,
                fill=True, fill_color=color, fill_opacity=.80,
                tooltip=folium.Tooltip(popup, sticky=True, direction="right", offset=(14, 0), class_name="gestion-tooltip"),
            ).add_to(muni_groups[color])
            n_muni[color] += 1

    # 2. Líneas de transmisión: color por cumplimiento y grosor por pendientes.
    if not lines.empty:
        for line_code in lines.sort_values("Abiertos").index:
            tw = towers[towers["Linea"].eq(line_code)]
            if tw.empty:
                continue
            r = lines.loc[line_code]
            rate = r["Cumplimiento"]
            evaluable = r["Cerrados"] >= MIN_CERRADOS_LINEA
            color = sla_color(rate) if evaluable else NEUTRAL
            group = line_groups[color]
            weight = float(np.clip(2.5 + np.sqrt(float(r["Abiertos"])) * 0.65, 2.5, 10))
            rate_txt = fmt_pct(rate) if not pd.isna(rate) else "sin cierres"
            if not evaluable and not pd.isna(rate):
                rate_txt += f" (menos de {MIN_CERRADOS_LINEA} cierres: no evaluable)"
            med_txt = f"{fmt_int(r['Mediana_dias'])} días" if not pd.isna(r["Mediana_dias"]) else "—"
            tip = (
                f"<b style='font-size:14px;color:{NAVY}'>Línea {line_code}</b><br>"
                f"Cumplimiento de cierres: <b style='color:{color}'>{rate_txt}</b> (meta {META_SLA:.0f} %)<br>"
                f"Avisos: {fmt_int(r['Avisos'])} · Cerrados: {fmt_int(r['Cerrados'])}<br>"
                f"Pendientes: {fmt_int(r['Abiertos'])} · Vencidos: <b>{fmt_int(r['Vencidos'])}</b><br>"
                f"Mediana al cierre: {med_txt}<br>"
                f"Torres con avisos: {fmt_int(r['Torres'])} · Tipo predominante: {r['Tipo']}<br>"
                f"CTE: {r['CTE']} · {r['Departamentos']}"
            )
            coords = tw[["Lat", "Lon"]].astype(float).values.tolist()
            if len(coords) >= 2:
                folium.PolyLine(coords, color="#FFFFFF", weight=weight + 3, opacity=.88).add_to(group)
                folium.PolyLine(
                    coords, color=color, weight=weight, opacity=.9,
                    tooltip=folium.Tooltip(tip, sticky=True, direction="right", offset=(14, 0), class_name="gestion-tooltip")
                ).add_to(group)
            elif len(coords) == 1:
                folium.CircleMarker(
                    coords[0], radius=weight, color="#FFFFFF", weight=1, fill=True,
                    fill_color=color, fill_opacity=.95, tooltip=folium.Tooltip(tip, sticky=True, direction="right", offset=(14, 0), class_name="gestion-tooltip")
                ).add_to(group)
            n_line[color] += 1

    # 3. Torres: un marcador y una ficha de gestión por torre.
    if not towers.empty:
        for _, t in towers.iterrows():
            radius = float(np.clip(3.5 + np.sqrt(max(float(t["Avisos"]), 1)) * 0.8, 3.5, 10))
            med_open = (
                f"{fmt_int(t['Mediana_dias_abierto'])} días"
                if not pd.isna(t["Mediana_dias_abierto"]) else "—"
            )
            max_open = (
                f"{fmt_int(t['Max_dias_abierto'])} días"
                if not pd.isna(t["Max_dias_abierto"]) else "—"
            )
            med_close = (
                f"{fmt_int(t['Mediana_dias_cierre'])} días"
                if not pd.isna(t["Mediana_dias_cierre"]) else "—"
            )
            compliance = (
                fmt_pct(t["Cumplimiento"])
                if not pd.isna(t["Cumplimiento"]) else "Sin cierres"
            )
            overdue_color = RED if int(t["Vencidos"]) > 0 else (
                GREEN if int(t["Abiertos"]) == 0 else AMBER
            )
            tower_tip = (
                f"<div style='font:12px/1.5 Arial,sans-serif;min-width:255px;color:#1A2540'>"
                f"<b style='font-size:14px;color:{NAVY}'>Torre {t['Torre']} · Línea {t['Linea']}</b><br>"
                f"{t['Municipio']}, {t['Departamento']}"
                f"<hr style='margin:5px 0;border:0;border-top:1px solid #D8E0EC'>"
                f"<b>Inventario de avisos</b><br>"
                f"Total registrados: <b>{fmt_int(t['Avisos'])}</b><br>"
                f"Cerrados: {fmt_int(t['Cerrados'])} · Pendientes: {fmt_int(t['Abiertos'])}<br>"
                f"Pendientes dentro del plazo: {fmt_int(t['Pendientes_en_plazo'])}<br>"
                f"Pendientes vencidos: <b style='color:{overdue_color}'>{fmt_int(t['Vencidos'])}</b><br>"
                f"Cerrados a tiempo: {fmt_int(t['Cerrados_a_tiempo'])} · Cerrados atrasados: "
                f"{fmt_int(t['Cerrados_atrasados'])}<br>"
                f"<b>Indicadores de gestión</b><br>"
                f"Cumplimiento de cierres: <b>{compliance}</b> (meta {META_SLA:.0f} %)<br>"
                f"Antigüedad mediana de pendientes: {med_open}<br>"
                f"Pendiente más antiguo: {max_open}<br>"
                f"Tiempo mediano de cierre: {med_close}</div>"
            )
            folium.CircleMarker(
                [float(t["Lat"]), float(t["Lon"])],
                radius=radius, color="#FFFFFF", weight=1.5, fill=True,
                fill_color=overdue_color, fill_opacity=.96,
                tooltip=folium.Tooltip(tower_tip, sticky=True, direction="right", offset=(14, 0), class_name="gestion-tooltip"),
            ).add_to(tower_groups[overdue_color])
            n_tower[overdue_color] += 1

    # Orden de dibujo: municipios (al fondo) → líneas → torres → capitales (encima).
    # Dentro de cada familia, la categoría crítica queda encima.
    for c in (GREEN, AMBER, RED):
        muni_groups[c].add_to(m)
    for c in (NEUTRAL, GREEN, AMBER, RED):
        line_groups[c].add_to(m)
    for c in (GREEN, AMBER, RED):
        tower_groups[c].add_to(m)

    # El control de Leaflet queda solo para elegir el fondo cartográfico.
    folium.LayerControl(collapsed=True, position="topright").add_to(m)

    meta = f"{META_SLA:.0f} %"
    warn = f"{META_SLA - BANDA_ALERTA:.0f}"
    sections = [
        {"title": "Líneas de transmisión", "unit": "líneas",
         "hint": "Color = cumplimiento de cierres a tiempo · grosor = avisos pendientes",
         "items": [
             ("line_crit", f"Crítica (menos de {warn} %)", RED, "line", line_groups[RED], n_line[RED], True),
             ("line_risk", f"En riesgo ({warn} a {META_SLA - 0.1:.1f} %)".replace(".", ","), AMBER, "line", line_groups[AMBER], n_line[AMBER], False),
             ("line_ok", f"Cumple la meta ({meta} o más)", GREEN, "line", line_groups[GREEN], n_line[GREEN], False),
             ("line_ne", f"No evaluable (< {MIN_CERRADOS_LINEA} cierres)", NEUTRAL, "line", line_groups[NEUTRAL], n_line[NEUTRAL], False),
         ]},
        {"title": "Torres", "unit": "torres",
         "hint": "Color = situación de sus avisos abiertos · tamaño = avisos registrados",
         "items": [
             ("tower_red", "Con pendientes vencidos", RED, "tower", tower_groups[RED], n_tower[RED], True),
             ("tower_amber", "Con pendientes no vencidos", AMBER, "tower", tower_groups[AMBER], n_tower[AMBER], False),
             ("tower_green", "Sin pendientes", GREEN, "tower", tower_groups[GREEN], n_tower[GREEN], False),
         ]},
        {"title": "Municipios", "unit": "municipios",
         "hint": "Color = % de sus avisos que sigue abierto · tamaño = avisos registrados",
         "items": [
             ("muni_red", "Alto: 67 % a 100 % pendiente", RED, "dot", muni_groups[RED], n_muni[RED], True),
             ("muni_amber", "Medio: 34 % a 66 % pendiente", AMBER, "dot", muni_groups[AMBER], n_muni[AMBER], False),
             ("muni_green", "Bajo: 0 % a 33 % pendiente", GREEN, "dot", muni_groups[GREEN], n_muni[GREEN], False),
         ]},
    ]
    refs = [("cap", "Capitales departamentales", NAVY, "cap", capitals_group, n_capitals, False)]
    if getattr(m, "_limits_layer", None) is not None:
        refs.append(("limits", "Límites departamentales", "#8FA6C5", "outline", m._limits_layer, None, False))
    sections.append({"title": "Referencias", "unit": "", "hint": "", "items": refs, "reference": True})

    # Orden en que se vuelven a dibujar las capas al filtrar (igual al inicial).
    draw_order = ["limits", "muni_green", "muni_amber", "muni_red",
                  "line_ne", "line_ok", "line_risk", "line_crit",
                  "tower_green", "tower_amber", "tower_red", "cap"]
    _map_filter_panel(m, sections, draw_order, height)
    return _iframe(m, "Mapa integrado de red y riesgo municipal", height)

_MAP_CACHE = {}
_MAP_CACHE_MAX = 6

def integrated_map(d):
    """
    Construir el mapa es lo más lento del tablero. El resultado depende solo de los
    avisos filtrados, así que se guarda por conjunto de filas: cambiar de pestaña, de
    modo claro/oscuro o repetir un filtro ya no lo reconstruye.
    """
    key = (len(d), int(pd.util.hash_pandas_object(d.index, index=False).sum()) if len(d) else 0)
    if key in _MAP_CACHE:
        return _MAP_CACHE[key]
    result = _build_integrated_map(d)
    if len(_MAP_CACHE) >= _MAP_CACHE_MAX:
        _MAP_CACHE.pop(next(iter(_MAP_CACHE)))   # descarta el más antiguo
    _MAP_CACHE[key] = result
    return result

# ============================================================
# PÁGINAS — un capítulo de la historia por página
# ============================================================

# Orden de la historia: conclusión primero; luego los argumentos, de lo general a lo específico.
STORY_STEPS = [
    # (clave, ruta, pregunta que responde, etiqueta corta del menú)
    ("capacidad", "/capacidad", "¿Nos falta personal?", "¿Falta personal?"),
    ("foco", "/foco", "¿En qué usamos la capacidad?", "Uso de la capacidad"),
    ("priorizacion", "/priorizacion", "¿Atendemos primero lo urgente?", "Lo urgente"),
    ("evolucion", "/evolucion", "¿Cuándo se rompió el desempeño?", "Cuándo se rompió"),
    ("cuadrillas", "/cuadrillas", "¿Es un problema de unas pocas cuadrillas?", "Cuadrillas"),
    ("critico", "/critico", "¿Qué condiciones fallan y por qué?", "Condiciones críticas"),
    ("territorio", "/territorio", "¿Dónde actuar en la red?", "Territorio y red"),
]
ANNEX_STEP = ("atipicos", "/atipicos", "¿Qué avisos son extraños y por qué se excluyen?", "Datos atípicos")
CONCLUSION_STEP = ("conclusion", "/conclusion", "Conclusión", "Conclusión")


def step_title(key):
    for i, (k, _, q, _s) in enumerate(STORY_STEPS):
        if k == key:
            return f"Argumento {i + 1} · {q}"
    return f"Anexo · {ANNEX_STEP[2]}" if key == ANNEX_STEP[0] else key


def arg_banner(key, finding):
    """Franja de cada argumento: qué pregunta responde, qué demuestra y navegación de la historia."""
    keys = [k for k, *_ in STORY_STEPS]
    if key in keys:
        i = keys.index(key)
        tag = f"ARGUMENTO {i + 1} DE {len(keys)}"
        question = STORY_STEPS[i][2]
        prev = CONCLUSION_STEP if i == 0 else STORY_STEPS[i - 1]
        nxt = STORY_STEPS[i + 1] if i + 1 < len(keys) else CONCLUSION_STEP
        prev_txt = "Conclusión" if prev is CONCLUSION_STEP else f"Argumento {i}: {prev[3]}"
        next_txt = ("Volver a la conclusión" if nxt is CONCLUSION_STEP
                    else f"Argumento {i + 2}: {nxt[2]}")
    else:
        tag, question = "ANEXO", ANNEX_STEP[2]
        prev, nxt = STORY_STEPS[-1], CONCLUSION_STEP
        prev_txt, next_txt = f"Argumento {len(keys)}: {prev[3]}", "Volver a la conclusión"
    # Una sola franja compacta: etiqueta · lo que demuestra · anterior / siguiente.
    return html.Div([
        html.Div([html.Span(tag, className="sb-tag"), html.Span("DEMUESTRA", className="sb-tag sb-tag-a")],
                 className="sb-tags", **{"aria-hidden": "true"}),
        html.P([html.Span(f"{tag.capitalize()}. Lo que demuestra: ", className="sr-only"), finding],
               className="sb-a", title=finding, tabIndex=0),
        html.Nav([dcc.Link("← " + prev_txt, href=prev[1], className="sb-nav", title="Anterior: " + prev_txt),
                  dcc.Link(next_txt + " →", href=nxt[1], className="sb-nav sb-nav-next",
                           title="Siguiente: " + next_txt)],
                 className="sb-navrow", **{"aria-label": "Recorrido de la historia"}),
    ], className="story-banner story-banner-compact", role="region",
        **{"aria-label": f"Hallazgo del {tag.lower()}"})


def _y(y):
    return _year_label(y) if y is not None and not pd.isna(y) else "—"


def _plural(n, one, many):
    return one if int(n) == 1 else many


NO_DATA = "No hay avisos con los filtros seleccionados; quita algún filtro para ver la historia."


# ---------------- Capítulo 1 ----------------
def page_evolucion(d, years, types, depts, prios, extra):
    ys = yearly_stats(d)
    st = performance_story(ys)
    fy = focus_year(extra, st)
    c = closed_of(d)
    o = opened_of(d)
    rate = ontime(c["Tiempo aviso"]) if len(c) else np.nan
    venc = int(o["Tiempo aviso"].eq("Atrasado").sum())

    # Título 1: caída
    if st["worst"] is not None and st["period"]:
        s, w = st["period"]
        big = next((dl for y, dl in st["drops"] if y == s), None)
        t1 = (f"El cumplimiento cayó {abs(big):.0f} pts en {s} y tocó fondo en {_y(w)} "
              f"({fmt_pct(st['worst_rate'])})" if big is not None and s != w else
              f"El peor año de cierres fue {_y(w)}, con {fmt_pct(st['worst_rate'])} a tiempo")
        later = [(y, dl) for y, dl in st["drops"] if y > w]
        if st["n_meet"] == 0:
            s1 = f"Ningún año alcanzó la meta; el mejor fue {_y(st['best'])} ({fmt_pct(st['best_rate'])}). "
        elif st["n_meet"] == 1:
            s1 = f"Solo {_y(st['best'])} alcanzó la meta ({fmt_pct(st['best_rate'])}). "
        else:
            s1 = (f"{st['n_meet']} de {st['n_valid']} años alcanzaron la meta; el mejor fue {_y(st['best'])} "
                  f"({fmt_pct(st['best_rate'])}). ")
        if later:
            y2, d2 = later[0]
            s1 += f"Tras la recuperación hubo una nueva caída en {_y(y2)} ({abs(d2):.0f} pts). "
        s1 += "Rojo: < 60 % · ámbar: 60–79 % · verde: ≥ 80 %. Clic en un año para segmentarlo."
    else:
        t1, s1 = "Cumplimiento anual de los cierres frente a la meta", "Sin años comparables con estos filtros."

    # Título 2: evolución del pendiente
    if not ys.empty:
        first, last = ys.iloc[0], ys.iloc[-1]
        deficit = int((ys["Recibidos"] > ys["Cerrados"]).sum())
        t3 = (f"El pendiente pasó de {fmt_int(first['Pendientes'])} ({_y(first['Año'])}) a "
              f"{fmt_int(last['Pendientes'])} ({_y(last['Año'])}), con {fmt_int(last['Vencidos'])} ya vencidos")
        s3 = (f"Ingresaron más avisos de los que se cerraron en {deficit} de {len(ys)} años"
              + (": el rezago se acumula año tras año. " if deficit * 2 > len(ys) else
                 ": la capacidad de cierre acompañó el ingreso en la mayoría de los años. ")
              + f"Ingreso medio: {fmt_int(ys['Recibidos'].mean())} avisos/año · cierre medio: "
              f"{fmt_int(ys['Cerrados'].mean())}. Área roja = pendiente que ya superó su plazo.")
    else:
        t3, s3 = "Evolución de la atención de avisos", ""

    # Título 3: segmentación del año foco
    t2, s2 = "Segmentación del año crítico", "Clic en un año de la gráfica superior para segmentarlo."
    if fy is not None:
        cy = c[c["Año cierre real"].eq(fy)]
        if len(cy):
            prev_share = pct(int(cy["Origen cierre"].eq("Años anteriores").sum()), len(cy))
            t2 = (f"{_y(fy)} mes a mes: {fmt_int(len(cy))} cierres, {fmt_pct(ontime(cy['Tiempo aviso']))} a tiempo; "
                  f"el {fmt_pct(prev_share)} eran avisos de años anteriores")
            bp = cy.groupby("Prioridad")["Tiempo aviso"].agg(n="size", r=ontime)
            bp = bp[bp["n"] >= 5]
            mm = cy.groupby(cy["Fecha de cierre"].dt.month).size()
            s2 = f"El mes con más cierres fue {MESES_ES[int(mm.idxmax()) - 1]} ({fmt_int(mm.max())}). "
            if len(bp):
                s2 += f"La prioridad «{bp['r'].idxmin()}» fue la más incumplida ({fmt_pct(bp['r'].min())} a tiempo). "
            s2 += ("Año elegido con un clic." if extra and extra.get("anio_cierre")
                   else "Se muestra el peor año; clic en otro año para cambiarlo.")

    if d.empty:
        answer = NO_DATA
    elif st.get("period") and st["period"][0] != st["period"][1]:
        grow = (not ys.empty) and ys["Pendientes"].iloc[-1] > ys["Pendientes"].iloc[0]
        answer = (f"La caída se concentra en {st['period'][0]}–{_y(st['period'][1])}: se cerraron avisos, "
                  "pero tarde" + (", mientras el pendiente seguía creciendo." if grow else "."))
    elif st["worst"] is not None:
        answer = (f"{st['n_valid'] - st['n_meet']} de {st['n_valid']} años quedan bajo la meta; "
                  f"el punto más bajo fue {_y(st['worst'])} ({fmt_pct(st['worst_rate'])}).")
    else:
        answer = "No hay cierres suficientes para comparar años con estos filtros."
    banner = arg_banner("evolucion", answer)

    drop_txt = (f"{abs(st['drops'][0][1]):.0f} pts" if st["drops"] else "—")
    drop_det = (f"Mayor caída interanual: {st['drops'][0][0]}" if st["drops"] else "Sin caídas ≥ 15 pts")
    kpis = [
        kpi("AVISOS ANALIZADOS", fmt_int(len(d)), f"{PERIODO} · marca normal", "info"),
        kpi("CUMPLIMIENTO DE CIERRES", fmt_pct(rate), f"{fmt_pts(rate - META_SLA)} frente a la meta", sla_kind(rate)),
        kpi("AÑO MÁS CRÍTICO", _y(st["worst"]), f"{fmt_pct(st['worst_rate'])} de cierres a tiempo", "danger"),
        kpi("CAÍDA MÁS FUERTE", drop_txt, drop_det, "danger" if st["drops"] else "ok"),
        kpi("MEJOR AÑO", _y(st["best"]), f"{fmt_pct(st['best_rate'])} a tiempo", sla_kind(st["best_rate"])),
        kpi("PENDIENTE AL CORTE", fmt_int(len(o)), f"{fmt_int(venc)} vencidos al {FECHA_CORTE}", "warning"),
    ]
    return html.Div([
        header(step_title("evolucion"),
               "Cuándo cayó el cumplimiento, cómo se acumuló el pendiente y qué pasó dentro del año crítico.",
               years, types, depts, prios, extra),
        banner,
        html.Div(kpis, className="kpi-row kpi-row-six"),
        html.Div([
            card(t1, fig_yearly_compliance(ys, st), s1, chart_key="y-comp"),
            card(t2, fig_year_segment(d, fy), s2, chart_key="y-seg"),
            card(t3, fig_attention_evolution(ys), s3, chart_key="y-evo"),
        ], className="story-grid story-grid-three"),
    ], className="page")


# ---------------- Capítulo 2 ----------------
def page_critico(d, years, types, depts, prios, extra):
    ys = yearly_stats(d)
    st = performance_story(ys)
    fy = focus_year(extra, st)
    c = closed_of(d)
    zs = zone_stats(d)
    ev, m = evaluable_zones(zs)
    zone = ev.loc[ev["Cumplimiento"].idxmin()] if ev is not None and len(ev) else None

    # Año crítico
    scope_y = c[c["Año cierre real"].eq(fy)] if fy is not None else c.iloc[0:0]
    cov_y = condition_coverage(scope_y)
    t_y, s_y = "Condiciones del año crítico", "Sin cierres para el año seleccionado."
    top_y = None
    if len(scope_y):
        late_y = scope_y[scope_y["Tiempo aviso"].eq("Atrasado")]
        if len(late_y):
            vc = late_y["Condición análisis"].value_counts()
            top_y = vc.index[0]
            t_y = (f"{_y(fy)}: «{_short(top_y, 46)}» explica {fmt_int(vc.iloc[0])} de los "
                   f"{fmt_int(len(late_y))} cierres atrasados")
        late_prev = pct(int(late_y["Origen cierre"].eq("Años anteriores").sum()), len(late_y)) if len(late_y) else np.nan
        s_y = ((f"El {fmt_pct(late_prev)} de esos atrasos eran avisos heredados de años anteriores. "
                if len(late_y) else "")
               + f"Código problema diligenciado en el {fmt_pct(cov_y)} de los cierres de {_y(fy)}. "
               + ("Antes de 2020 casi no se registraba: las categorías con «≈» se infieren de la descripción "
                  "original por palabras clave. " if cov_y < 50 else "")
               + "Clic en una barra para filtrar esa condición.")

    # Zona crítica
    t_z, s_z, top_z = "Condiciones de la zona crítica", "Sin cuadrillas evaluables.", None
    scope_z = d.iloc[0:0]
    if zone is not None:
        scope_z = d[d["Sector"].eq(zone["Sector"])]
        late_z = scope_z[scope_z["Tiempo aviso"].eq("Atrasado")]
        if len(late_z):
            vc = late_z["Condición análisis"].value_counts()
            top_z = vc.index[0]
            t_z = (f"Zona crítica {zone['Cuadrilla']} ({fmt_pct(zone['Cumplimiento'])} a tiempo): "
                   f"«{_short(top_z, 40)}» acumula {fmt_int(vc.iloc[0])} avisos atrasados")
        n_open = int(scope_z["Estado aviso"].eq("Abierto").sum())
        s_z = (f"Todos los avisos de la cuadrilla con peor cumplimiento entre las que tienen ≥ {m} cierres "
               f"({fmt_int(len(scope_z))} avisos, {fmt_int(n_open)} abiertos). "
               f"Código diligenciado: {fmt_pct(condition_coverage(scope_z))}.")

    # Por qué: externas vs operativas y brecha plazo/real
    ext = c["Condición análisis"].map(is_external) if len(c) else pd.Series(dtype=bool)
    r_ext = ontime(c.loc[ext, "Tiempo aviso"]) if len(c) and ext.any() else np.nan
    r_int = ontime(c.loc[~ext, "Tiempo aviso"]) if len(c) and (~ext).any() else np.nan
    gap = (r_int - r_ext) if pd.notna(r_ext) and pd.notna(r_int) else np.nan
    if pd.isna(gap):
        ext_verdict, ext_short = "sin datos suficientes para comparar", ""
    elif gap >= 5:
        ext_verdict = "depender de terceros sí retrasa el cierre"
        ext_short = "Lo que depende de terceros incumple más, y además hay plazos mal calibrados."
    elif gap <= -5:
        ext_verdict = "las operativas, que dependen solo de nosotros, son las que más se atrasan"
        ext_short = "El atraso está en la ejecución propia, no en los terceros."
    else:
        ext_verdict = "depender de terceros no explica el atraso"
        ext_short = ("Depender de terceros no explica el atraso: el problema está en cómo se asignan "
                     "y se atienden los plazos.")
    t_w, s_w = "¿Por qué ocurre? Plazo asignado frente a días reales por condición", ""
    if len(c):
        g = c.groupby("Condición análisis").agg(n=("Aviso", "size"), plazo=("Prioridad días", "median"),
                                                real=("Días abierto", "median"))
        g = g[(g["n"] >= 5) & (g["plazo"] > 0)]
        if len(g):
            g["x"] = g["real"] / g["plazo"]
            wc = g["x"].idxmax()
            t_w = (f"¿Por qué? «{_short(wc, 40)}» tarda {fmt_int(g.loc[wc, 'real'])} días frente a un "
                   f"plazo de {fmt_int(g.loc[wc, 'plazo'])}")
        s_w = (f"Las condiciones que dependen de terceros (negociación, permisos, propietarios, acceso) se cierran "
               f"a tiempo el {fmt_pct(r_ext)}, frente al {fmt_pct(r_int)} de las operativas: {ext_verdict}. "
               "Círculo = plazo asignado; rombo = días reales (color según % atrasado).")

    worst_y_txt = f"{fmt_pct(st['worst_rate'])} a tiempo" if st["worst"] is not None else "—"
    kpis = [
        kpi("AÑO CRÍTICO", _y(st["worst"]), worst_y_txt, "danger"),
        kpi("ZONA CRÍTICA", zone["Sector"] if zone is not None else "—",
            f"{zone['Cuadrilla']} · {fmt_pct(zone['Cumplimiento'])}" if zone is not None else "Sin datos",
            "danger", text_value=True),
        kpi("CONDICIÓN CRÍTICA DEL AÑO", _short(top_y, 30) if top_y else "—",
            f"Más cierres atrasados en {_y(fy)}", "danger", text_value=True),
        kpi("DEPENDEN DE TERCEROS", fmt_pct(r_ext), "a tiempo (negociación, permisos, acceso)", sla_kind(r_ext)),
        kpi("OPERATIVAS", fmt_pct(r_int), "a tiempo (ejecución propia)", sla_kind(r_int)),
        kpi("COBERTURA CÓDIGO PROBLEMA", fmt_pct(condition_coverage(d)), "Sistemático desde 2020", "info"),
    ]
    banner = arg_banner("critico",
        (f"En {_y(fy)} los atrasos se concentran en «{_short(top_y, 40)}»"
         + (f"; en {zone['Sector']} pesa «{_short(top_z, 36)}»" if top_z else "")
         + ". " + ext_short)
        if top_y else (NO_DATA if d.empty else "No hay cierres atrasados en el año en foco con estos filtros."))
    return html.Div([
        header(step_title("critico"),
               "Condición problema en el año y en la cuadrilla más críticos, y causa probable del atraso.",
               years, types, depts, prios, extra),
        banner,
        html.Div(kpis, className="kpi-row kpi-row-six"),
        html.Div([
            card(t_y, fig_condition_breakdown(scope_y, empty_msg=f"Sin cierres en {_y(fy)}"), s_y, chart_key="cond-year"),
            card(t_z, fig_condition_breakdown(scope_z, empty_msg="Sin cuadrilla crítica"), s_z, chart_key="cond-zone"),
            card(t_w, fig_condition_why(d), s_w, chart_key="cond-why"),
        ], className="story-grid story-grid-three"),
    ], className="page")


# ---------------- Conclusión ----------------
def _join_es(items):
    items = [x for x in items if x]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " y " + items[-1] if items else ""


def annual_table_html(g):
    """La tabla «Resultados anuales de gestión de avisos» del notebook, tal cual se calcula."""
    if g is None or g.empty:
        return html.Div("No hay datos con los filtros seleccionados.", className="empty-note")
    cols = ["Año", "Objetivo", "Abren", "Anticipos", "Del año", "Pendientes", "Cierran", "Adelantos", "Atrasos",
            "Atender", "Atendidos", "% resuelto", "No atendidos"]
    head = html.Thead(html.Tr([html.Th(c, scope="col") for c in cols]))
    rows = []
    for _, r in g[cols].iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if c == "Año":
                cells.append(html.Td(_y(int(v))))
            elif c == "% resuelto":
                cells.append(html.Td(fmt_pct(v)))
            else:
                cells.append(html.Td(fmt_int(v)))
        rows.append(html.Tr(cells))
    note = html.Div(
        "Objetivo: avisos que vencen en el año (fecha de aviso + plazo de la prioridad) · Anticipos: se cerraron en un "
        "año anterior al que vencían · Del año: se cerraron en su año objetivo · Pendientes: se cerraron en un año "
        "posterior · Cierran: cierres del año · Adelantos / Atrasos: cierres del año de avisos que vencían después / "
        "antes · Atender: carga exigible · Atendidos: exigible atendido en el año · % resuelto = (Del año + Anticipos) "
        "÷ Objetivo · No atendidos = Atender − Atendidos. Los años posteriores al corte solo incluyen avisos ya "
        "registrados.", className="annual-note")
    return html.Div([html.Div(html.Table([html.Caption("Resultados anuales de gestión de avisos",
                                                       className="sr-only"), head, html.Tbody(rows)],
                                         className="story-data-table annual-table"),
                              className="story-table-wrap", tabIndex=0, role="region",
                              **{"aria-label": "Tabla de resultados anuales"}), note])


def page_conclusion(d, years, types, depts, prios, extra):
    g = annual_management(d)
    cs = capacity_story(g)
    head, body = capacity_verdict(cs)
    c = closed_of(d)
    o = opened_of(d)
    urg = c[c["Prioridad"].isin(URGENT_PRIOS)]
    lng = c[c["Prioridad"].isin(LONG_PRIOS)]
    r_urg = ontime(urg["Tiempo aviso"]) if len(urg) else np.nan
    r_lng = ontime(lng["Tiempo aviso"]) if len(lng) else np.nan
    st = performance_story(yearly_stats(d))
    zs = zone_stats(d)
    ev, m = evaluable_zones(zs)
    r_zone = _corr(ev["Carga anual"], ev["Cumplimiento"]) if ev is not None and len(ev) else np.nan
    under = int((ev["Cumplimiento"] < META_SLA).sum()) if ev is not None and len(ev) else 0
    pa = priority_assignment_table(d)
    risky = pa[pa["_riesgo"]] if len(pa) else pa
    a = filter_all(years, types, depts, prios)
    ext = a[a["marca"].eq("extremo")]
    venc = o[o["Tiempo aviso"].eq("Atrasado") & o["Torre"].ne("Sin dato")]
    towers = venc[["Linea", "Torre"]].drop_duplicates().shape[0]

    ok = cs.get("valid")
    # Una tarjeta por argumento: la cifra que sostiene la conclusión.
    ev_cards = []

    def ev_card(key, number, text, kind="info"):
        if number in ("—", "", None):
            return
        keys = [k for k, *_ in STORY_STEPS]
        i = keys.index(key) if key in keys else None
        step = STORY_STEPS[i] if i is not None else ANNEX_STEP
        tag = f"ARGUMENTO {i + 1}" if i is not None else "CONSECUENCIA"
        ev_cards.append(dcc.Link([
            html.Div(tag, className="ev-tag"),
            html.Div(step[2] if i is not None else "¿Qué nos deja el rezago?", className="ev-q"),
            html.Div(number, className=f"ev-num {kind}"),
            html.Div(text, className="ev-text"),
            html.Div("Ver el argumento →" if i is not None else "Ver el detalle →", className="ev-link"),
        ], href=step[1] if i is not None else "/foco", className="evidence-card",
            title=f"{tag}: {number} {text}"))

    if ok:
        ev_card("capacidad", fmt_pct(cs["coverage"]),
                f"de lo que vencía se cerró ({fmt_int(cs['closed'])} de {fmt_int(cs['due'])}). Hoy cerramos "
                f"{fmt_int(cs['cap'])} avisos/año y vencen {fmt_int(cs['dem'])}.",
                "ok" if cs["coverage"] >= 90 else "danger")
        ev_card("foco", fmt_pct(cs["adel_share"]),
                f"de los cierres fueron avisos que aún no vencían ({fmt_int(cs['adel'])}), mientras "
                f"{fmt_int(cs['late'])} se dejaron vencer y se cerraron tarde.", "danger")
    ev_card("priorizacion", fmt_pct(r_urg),
            f"de lo urgente (Mes y Trimestre) se cierra a tiempo, frente al {fmt_pct(r_lng)} de lo de largo plazo.",
            "danger")
    if st["worst"] is not None and ok:
        gw = g[g["Año"].eq(st["worst"])]
        share_w = pct(gw["Del año"].iat[0], gw["Cierran"].iat[0]) if len(gw) and gw["Cierran"].iat[0] else np.nan
        ev_card("evolucion", _y(st["worst"]),
                f"fue el peor año ({fmt_pct(st['worst_rate'])} a tiempo): solo el {fmt_pct(share_w)} de sus cierres "
                "fue de lo que vencía ese año.", "danger")
    if ev is not None and len(ev):
        ev_card("cuadrillas", f"{under} de {len(ev)}",
                f"cuadrillas incumplen la meta y su carga no explica el resultado: {_corr_text(r_zone)}.",
                "danger" if under else "ok")
    if len(risky):
        rr = risky["_largo"].idxmax()
        ev_card("critico", fmt_pct(risky.loc[rr, "_largo"]),
                f"de «{_short(rr, 40)}», una condición de riesgo, recibió plazo de dos años o más.", "warning")
    ev_card("territorio", fmt_int(towers),
            f"torres tienen avisos vencidos ({fmt_int(len(venc))} avisos): ahí se concentra el trabajo de campo.",
            "warning")
    if ok:
        ev_cards.append(dcc.Link([
            html.Div("CONSECUENCIA", className="ev-tag"),
            html.Div("¿Qué nos deja este foco?", className="ev-q"),
            html.Div(fmt_int(cs["exig"]), className="ev-num danger"),
            html.Div(f"avisos exigibles en {_y(cs['exig_year'])}: {fmt_dec(cs['years_to_clear'])} años de la "
                     "capacidad actual.", className="ev-text"),
            html.Div("Ver el detalle →", className="ev-link"),
        ], href="/foco", className="evidence-card",
            title=f"Consecuencia: {fmt_int(cs['exig'])} avisos exigibles"))

    recos = []
    if ok:
        recos.append(f"Atender por fecha objetivo: primero lo vencido y lo que vence en el año. Los adelantos "
                     f"consumieron el {fmt_pct(cs['adel_share'])} de la capacidad; solo deberían hacerse por riesgo.")
    if pd.notna(r_urg):
        recos.append(f"Reservar capacidad fija para lo urgente (Mes y Trimestre), que hoy se cumple el "
                     f"{fmt_pct(r_urg)}.")
    if len(risky):
        recos.append(f"Asignar la prioridad según el riesgo: «{_short(rr, 40)}» no debería recibir plazos de "
                     "dos años o más.")
    if ok and pd.notna(cs["years_to_clear"]) and cs["years_to_clear"] > 1:
        recos.append(f"Evacuar el rezago exigible ({fmt_int(cs['exig'])} avisos, unos "
                     f"{fmt_dec(cs['years_to_clear'])} años de capacidad) con un refuerzo temporal, una vez corregido "
                     "el foco. Más personal sin cambiar el foco seguiría adelantando lo que no vence.")
    if len(ext):
        recos.append(f"Depurar los {fmt_int(len(ext))} avisos extremos "
                     f"({fmt_int(int(ext['Estado aviso'].eq('Abierto').sum()))} abiertos) para medir sobre datos limpios.")

    hero_t, hero_s = "Lo que cerramos frente a lo que vencía, año a año", ""
    if ok:
        hero_t = (f"Cada año cerramos casi lo mismo que vencía, pero solo el {fmt_pct(cs['del_share'])} de los "
                  "cierres fue de lo que vencía ese año")
        hero_s = (f"Azul: cierres de lo que vencía en el año ({fmt_pct(cs['del_share'])}). Ámbar: rezago de años "
                  f"anteriores ({fmt_pct(cs['atr_share'])}). Rojo: avisos que aún no vencían "
                  f"({fmt_pct(cs['adel_share'])}). Línea: lo que vencía. Fuente: tabla «Resultados anuales de "
                  "gestión de avisos». Clic en un año para ponerlo en foco.")

    verdict = html.Div([
        html.Div("CONCLUSIÓN", className="verdict-kicker"),
        html.H2(head, className="verdict-title"),
        html.Div(body, className="verdict-text"),
        html.Div([dcc.Link("Empezar por el argumento 1 →", href=STORY_STEPS[0][1], className="verdict-cta"),
                  html.Span(f"Periodo: {PERIODO} · base: {fmt_int(len(d))} avisos (marca normal) · meta ≥ "
                            f"{META_SLA:.0f} % a tiempo", className="verdict-meta")], className="verdict-foot"),
    ], className="verdict")
    return html.Div([
        header("Conclusión", "La respuesta primero; los siete argumentos que la sostienen, después.",
               years, types, depts, prios, extra),
        verdict,
        html.Div(ev_cards, className="evidence-grid", role="list", **{"aria-label": "Evidencia por argumento"}),
        html.Div([
            card(hero_t, fig_closure_destination(g), hero_s, chart_key="dest"),
            html.Div([
                html.H2("Qué hacer, según los datos", className="chart-title"),
                html.Ol([html.Li(r) for r in recos], className="reco-list"),
            ], className="chart-card reco-card"),
        ], className="conclusion-grid"),
    ], className="page page-conclusion")


# ---------------- Argumento 1 · ¿Nos falta personal? ----------------
def page_capacidad(d, years, types, depts, prios, extra):
    g = annual_management(d)
    cs = capacity_story(g)
    ys = yearly_stats(d)
    v = ys[ys["Cerrados"] >= 5] if not ys.empty else ys
    r_year = _corr(v["Cerrados"], v["Cumplimiento"]) if v is not None and len(v) else np.nan
    ok = cs.get("valid")

    t1, s1 = "Avisos que vencen frente a capacidad de cierre", ""
    t2, s2 = "Vencido y cerrado acumulados", ""
    if ok:
        lead = ("La capacidad acompaña lo que vence" if cs["cap_cov"] >= 90 else
                "La capacidad no alcanza para lo que vence")
        t1 = (f"{lead}: en {cs['r0']}–{cs['r1']} cerramos {fmt_int(cs['cap'])} avisos/año y vencían "
              f"{fmt_int(cs['dem'])}/año ({fmt_pct(cs['cap_cov'])})")
        fut = {y: n for y, n in cs["future_due"].items() if y > PARTIAL_YEAR and n}
        s1 = (f"Solo en {cs['n_deficit']} de {cs['n_years']} años se cerró menos de lo que vencía"
              + (f" (el mayor déficit fue en {cs['worst_def_year']}: {fmt_int(cs['worst_def'])} avisos)"
                 if cs["worst_def_year"] else "") + ". "
              + (("Barras claras: lo que vencerá en " + _join_es([f"{y} ({fmt_int(n)})" for y, n in fut.items()])
                  + " con los avisos ya registrados. ") if fut else "")
              + f"Capacidad operativa = promedio móvil de {CAPACITY_WINDOW} años de los cierres, como en el notebook.")
        gap = cs["due"] - cs["closed"]
        months = gap / cs["cap"] * 12 if cs["cap"] else np.nan
        t2 = (f"En el acumulado {cs['y0']}–{cs['y1']} cerramos {fmt_int(cs['closed'])} de {fmt_int(cs['due'])} avisos "
              f"que vencían ({fmt_pct(cs['coverage'])})")
        s2 = ((f"La brecha acumulada es de {fmt_int(gap)} avisos: menos de {max(1, int(np.ceil(months)))} "
               f"{_plural(max(1, int(np.ceil(months))), 'mes', 'meses')} de capacidad en {cs['n_years']} años. "
               if gap > 0 else f"Cerramos {fmt_int(-gap)} avisos más de los que vencieron. ")
              + "Si faltara personal, la línea azul se separaría cada año más de la gris.")
    t3, s3 = "Capacidad de cierre frente a cumplimiento por año", ""
    if v is not None and len(v) >= 2:
        top = v.loc[v["Cerrados"].idxmax()]
        if (pd.isna(r_year) or r_year < .3) and top["Cumplimiento"] < META_SLA:
            t3 = (f"Cerrar más no fue cerrar mejor: {_y(top['Año'])} tuvo más cierres ({fmt_int(top['Cerrados'])}) "
                  f"y solo {fmt_pct(top['Cumplimiento'])} a tiempo")
        else:
            t3 = (f"{_y(top['Año'])} tuvo más cierres ({fmt_int(top['Cerrados'])}) con "
                  f"{fmt_pct(top['Cumplimiento'])} a tiempo")
        prev_top = pct(top["Cerrados_previos"], top["Cerrados"])
        s3 = (f"Relación entre cierres por año y cumplimiento: {_corr_text(r_year)}. Tamaño = avisos recibidos. "
              + (f"En {_y(top['Año'])}, el {fmt_pct(prev_top)} de los cierres fue rezago, que llega ya vencido. "
                 if prev_top >= 30 else "")
              + "Más capacidad, por sí sola, no mejora el cumplimiento. Clic en un año para ponerlo en foco.")

    if not ok:
        finding = NO_DATA if d.empty else "No hay años completos suficientes para medir la capacidad."
    elif cs["coverage"] >= 90 and cs["cap_cov"] >= 90:
        finding = (f"No falta personal: entre {cs['y0']} y {cs['y1']} cerramos el {fmt_pct(cs['coverage'])} de lo que "
                   f"vencía, y la capacidad de los últimos {CAPACITY_WINDOW} años ({fmt_int(cs['cap'])}/año) cubre lo "
                   f"que vence ({fmt_int(cs['dem'])}/año). Tampoco cerrar más trajo más cumplimiento.")
    else:
        finding = (f"La capacidad se queda corta: cerramos el {fmt_pct(cs['coverage'])} de lo que vencía y la "
                   f"capacidad reciente cubre el {fmt_pct(cs['cap_cov'])} de lo que vence.")
    kpis = [
        kpi(f"VENCÍAN {cs['y0']}–{cs['y1']}" if ok else "VENCÍAN", fmt_int(cs.get("due", 0)),
            "Avisos con fecha objetivo en el periodo", "info"),
        kpi("CERRAMOS", fmt_int(cs.get("closed", 0)), "Cierres en el mismo periodo", "info"),
        kpi("COBERTURA", fmt_pct(cs.get("coverage")), "Cierres ÷ avisos que vencían",
            "ok" if ok and cs["coverage"] >= 90 else "danger"),
        kpi("CAPACIDAD ACTUAL", f"{fmt_int(cs.get('cap', 0))}/año",
            f"Promedio {cs['r0']}–{cs['r1']}" if ok else "Promedio 5 años", "info"),
        kpi("LO QUE VENCE HOY", f"{fmt_int(cs.get('dem', 0))}/año",
            f"Promedio {cs['r0']}–{cs['r1']}" if ok else "", "info"),
        kpi("AÑOS CON DÉFICIT", f"{cs['n_deficit']} de {cs['n_years']}" if ok else "—",
            "Cierres < lo que vencía", "warning" if ok and cs["n_deficit"] else "ok"),
    ]
    return html.Div([
        header(step_title("capacidad"),
               "Avisos que vencen cada año (tabla «Resultados anuales de gestión de avisos») frente a lo que cerramos.",
               years, types, depts, prios, extra),
        arg_banner("capacidad", finding),
        html.Div(kpis, className="kpi-row kpi-row-six"),
        html.Div([
            card(t1, fig_capacity_vs_due(g, cs), s1, chart_key="cap-due"),
            card(t2, fig_cumulative_capacity(g, cs), s2, chart_key="cap-cum"),
            card(t3, fig_capacity_years(ys), s3, chart_key="cap-year"),
        ], className="story-grid story-grid-three"),
    ], className="page")


# ---------------- Argumento 2 · ¿En qué usamos la capacidad? ----------------
def page_foco(d, years, types, depts, prios, extra):
    g = annual_management(d)
    cs = capacity_story(g)
    ok = cs.get("valid")
    t1 = s1 = t2 = s2 = t3 = s3 = ""
    if ok:
        ratio = cs["adel"] / cs["late"] if cs["late"] else np.nan
        t1 = (f"Lo que adelantamos ({fmt_int(cs['adel'])}) casi iguala lo que dejamos vencer ({fmt_int(cs['late'])})"
              if pd.notna(ratio) and .75 <= ratio <= 1.25 else
              f"Adelantamos {fmt_int(cs['adel'])} avisos mientras {fmt_int(cs['late'])} se cerraron tarde")
        s1 = ("Cada cierre adelantado es capacidad que no se dedicó a lo que vencía ese año. Rojo: cierres de avisos "
              "que aún no vencían (Adelantos). Ámbar: avisos que vencían en el año y se cerraron después (Pendientes).")
        t2 = (f"Ningún año resolvió en su año objetivo el {META_SLA:.0f} % de lo que le vencía; el mejor fue "
              f"{_y(cs['res_best_year'])} ({fmt_pct(cs['res_best'])})" if cs["res_meet"] == 0 else
              f"Solo {cs['res_meet']} de {cs['res_n']} años resolvieron en su año el {META_SLA:.0f} % de lo que vencía")
        s2 = ("Resuelto en su año = cerrado en su año objetivo o antes (Del año + Anticipos) ÷ lo que vencía "
              "(Objetivo), columna «% resuelto» de la tabla. Verde ≥ 80 % · ámbar 60–79 % · rojo < 60 %.")
        t3 = (f"La carga exigible pasó de {fmt_int(cs['exig_first'])} a {fmt_int(cs['exig'])} avisos en "
              f"{_y(cs['exig_year'])}: {fmt_dec(cs['years_to_clear'])} años de la capacidad actual")
        s3 = ("Exigible (Atender) = lo que vence en el año + lo vencido que sigue pendiente. Rojo = lo que no se atendió "
              "en el año (Atender − Atendidos). La línea es la capacidad operativa: el rezago ya supera lo que se "
              "cierra en un año.")
        finding = (f"El problema es el foco: solo el {fmt_pct(cs['del_share'])} de los cierres fue de lo que vencía en "
                   f"el año; el {fmt_pct(cs['adel_share'])} se fue en avisos que aún no vencían y el "
                   f"{fmt_pct(cs['atr_share'])} en rezago. Así, lo exigible creció hasta {fmt_int(cs['exig'])} avisos.")
    else:
        finding = NO_DATA if d.empty else "No hay años completos suficientes para analizar el uso de la capacidad."
    kpis = [
        kpi("CIERRES DE LO QUE VENCÍA", fmt_pct(cs.get("del_share")), "Cerrados en su año objetivo", "info"),
        kpi("CIERRES ADELANTADOS", fmt_pct(cs.get("adel_share")),
            f"{fmt_int(cs.get('adel', 0))} avisos que aún no vencían", "danger"),
        kpi("CIERRES DE REZAGO", fmt_pct(cs.get("atr_share")),
            f"{fmt_int(cs.get('atr', 0))} avisos vencidos en años anteriores", "warning"),
        kpi("CERRADOS TARDE", fmt_int(cs.get("late", 0)), "Vencían en el año y se cerraron después", "warning"),
        kpi(f"EXIGIBLE {_y(cs.get('exig_year'))}" if ok else "EXIGIBLE", fmt_int(cs.get("exig", 0)),
            "Vence + vencido pendiente", "danger"),
        kpi("AÑOS PARA PONERSE AL DÍA", fmt_dec(cs.get("years_to_clear")), "Exigible ÷ capacidad actual", "danger"),
    ]
    return html.Div([
        header(step_title("foco"),
               "A qué se dedicaron los cierres de cada año y cómo creció lo exigible (tabla del notebook).",
               years, types, depts, prios, extra),
        arg_banner("foco", finding),
        html.Div(kpis, className="kpi-row kpi-row-six"),
        html.Div([
            card(t1, fig_early_vs_late(g, cs), s1, chart_key="early"),
            card(t2, fig_resolved_share(g, cs), s2, chart_key="resolved"),
            card(t3, fig_exigible(g, cs), s3, chart_key="exig"),
        ], className="story-grid story-grid-three"),
        html.Details([
            html.Summary("Tabla: Resultados anuales de gestión de avisos (cálculo del notebook)"),
            html.Div([annual_table_html(g)], className="chart-card story-detail-card story-extra-card"),
        ], className="story-extra"),
    ], className="page")


# ---------------- Argumento 5 · ¿Es un problema de unas pocas cuadrillas? ----------------
def page_cuadrillas(d, years, types, depts, prios, extra):
    st = performance_story(yearly_stats(d))
    zs = zone_stats(d)
    ev, m = evaluable_zones(zs)
    r_zone = _corr(ev["Carga anual"], ev["Cumplimiento"]) if ev is not None and len(ev) else np.nan
    under = int((ev["Cumplimiento"] < META_SLA).sum()) if ev is not None and len(ev) else 0

    t1, s1 = "Cumplimiento por cuadrilla y año de cierre", ""
    if st.get("period") and ev is not None and len(ev):
        s_, w_ = st["period"]
        c = closed_of(d)
        cp = c[c["Año cierre real"].between(s_, w_) & c["Sector"].isin(ev["Sector"])]
        rp = cp.groupby("Sector")["Tiempo aviso"].agg(n="size", r=ontime)
        rp = rp[rp["n"] >= 5]
        if len(rp):
            k = int((rp["r"] < META_SLA - BANDA_ALERTA).sum())
            t1 = (f"En {s_}–{_y(w_)}, {k} de {len(rp)} cuadrillas cerraron a tiempo menos del "
                  f"{META_SLA - BANDA_ALERTA:.0f} %: la caída fue general")
    s1 = ("Filas de peor (arriba) a mejor cumplimiento total; número = % a tiempo; recuadro = periodo de caída. "
          "Clic en una fila para filtrar la cuadrilla.")

    t2, s2 = "Carga de cada cuadrilla frente a su cumplimiento", ""
    if ev is not None and len(ev) >= 2:
        med = ev["Carga anual"].median()
        low = ev[ev["Carga anual"] <= med]
        under_low = int((low["Cumplimiento"] < META_SLA).sum())
        t2 = (f"{under_low} de {len(low)} cuadrillas con carga baja (≤ {fmt_dec(med)} avisos/año) también "
              f"incumplen la meta" if under_low else
              f"Las cuadrillas con carga baja (≤ {fmt_dec(med)} avisos/año) cumplen la meta")
        if pd.isna(r_zone) or abs(r_zone) < .4:
            zr = "la carga no explica el resultado"
        elif r_zone < 0:
            zr = "las cuadrillas con más carga cumplen peor, así que la capacidad sí pesa"
        else:
            zr = "las cuadrillas con más carga incluso cumplen mejor"
        s2 = (f"Relación entre carga y cumplimiento: {_corr_text(r_zone)}; {zr}. "
              "Cuadrilla = sector operativo. Tamaño = pendientes vencidos. Clic en un punto para filtrar.")

    t3, s3 = "Ranking de cuadrillas por cumplimiento", ""
    if ev is not None and len(ev):
        w = ev.loc[ev["Cumplimiento"].idxmin()]
        b = ev.loc[ev["Cumplimiento"].idxmax()]
        t3 = (f"{under} de {len(ev)} {_plural(len(ev), 'cuadrilla está', 'cuadrillas están')} bajo la meta; "
              f"ni la mejor ({b['Sector']}, {fmt_pct(b['Cumplimiento'])}) la alcanza" if under == len(ev) and len(ev) > 1
              else f"{under} de {len(ev)} {_plural(len(ev), 'cuadrilla está', 'cuadrillas están')} bajo la meta; "
                   f"la más rezagada es {w['Cuadrilla']}")
        s3 = (f"La más rezagada es {w['Cuadrilla']} ({fmt_pct(w['Cumplimiento'])}, {fmt_dec(w['Carga anual'])} "
              f"avisos/año). Se muestran las 12 más bajas con ≥ {m} cierres. Clic en una barra para filtrar.")

    if ev is None or not len(ev):
        finding = NO_DATA if d.empty else "No hay cuadrillas con cierres suficientes para comparar."
    elif under / len(ev) >= .8 and (pd.isna(r_zone) or abs(r_zone) < .4):
        finding = (f"No es un problema de unas pocas cuadrillas: {under} de {len(ev)} incumplen la meta y la carga no "
                   f"explica el resultado: {_corr_text(r_zone)}. Es un patrón de gestión común, coherente con el "
                   "foco equivocado de los argumentos 2 y 3.")
    elif pd.notna(r_zone) and r_zone <= -.4:
        finding = (f"Las cuadrillas con más carga cumplen peor ({_corr_text(r_zone).replace('relación ', '')}): aquí sí hay una señal de "
                   "capacidad que conviene revisar cuadrilla por cuadrilla.")
    else:
        finding = (f"{under} de {len(ev)} cuadrillas incumplen la meta; el resultado varía entre cuadrillas más que "
                   "por su carga.")
    cte = {}
    c = closed_of(d)
    for name in ("Centro", "Suroccidente"):
        x = c[c["CTE"].eq(name)]
        cte[name] = (ontime(x["Tiempo aviso"]) if len(x) else np.nan, len(x))
    kpis = [
        kpi("CUADRILLAS BAJO LA META", f"{under} de {len(ev) if ev is not None else 0}", f"Con ≥ {m} cierres",
            "danger" if under else "ok"),
        kpi("CARGA vs CUMPLIMIENTO", "r = " + fmt_dec(r_zone, 2, sign=True) if pd.notna(r_zone) else "—",
            "Por cuadrilla", "info"),
        kpi("MÁS REZAGADA", w["Sector"] if ev is not None and len(ev) else "—",
            f"{fmt_pct(w['Cumplimiento'])} a tiempo" if ev is not None and len(ev) else "", "danger", text_value=True),
        kpi("MEJOR", b["Sector"] if ev is not None and len(ev) else "—",
            f"{fmt_pct(b['Cumplimiento'])} a tiempo" if ev is not None and len(ev) else "",
            sla_kind(b["Cumplimiento"]) if ev is not None and len(ev) else "info", text_value=True),
        kpi("CTE CENTRO", fmt_pct(cte["Centro"][0]), f"{fmt_int(cte['Centro'][1])} cierres", sla_kind(cte["Centro"][0])),
        kpi("CTE SUROCCIDENTE", fmt_pct(cte["Suroccidente"][0]), f"{fmt_int(cte['Suroccidente'][1])} cierres",
            sla_kind(cte["Suroccidente"][0])),
    ]
    return html.Div([
        header(step_title("cuadrillas"),
               "Desempeño de cada cuadrilla en el tiempo, frente a su carga y comparada con las demás.",
               years, types, depts, prios, extra),
        arg_banner("cuadrillas", finding),
        html.Div(kpis, className="kpi-row kpi-row-six"),
        html.Div([
            card(t1, fig_zone_heatmap(d, st), s1, chart_key="zone-heat"),
            # Intercambio de posiciones: el ranking (28 de 28) pasa abajo a la
            # izquierda y la relación carga/cumplimiento (15 de 15) pasa a la derecha.
            card(t3, fig_sector_ranking(zs), s3, chart_key="rank-sector"),
            card(t2, fig_capacity_sectors(zs), s2, chart_key="cap-sector"),
        ], className="story-grid story-grid-three"),
    ], className="page")


# ---------------- Capítulo 4 ----------------
def page_priorizacion(d, years, types, depts, prios, extra):
    c = closed_of(d)
    o = opened_of(d)
    pu = priority_use_stats(d)
    pa = priority_assignment_table(d)
    urg = c[c["Prioridad"].isin(URGENT_PRIOS)]
    lng = c[c["Prioridad"].isin(LONG_PRIOS)]
    r_urg = ontime(urg["Tiempo aviso"]) if len(urg) else np.nan
    r_lng = ontime(lng["Tiempo aviso"]) if len(lng) else np.nan
    early = pct(int(lng["Uso del plazo"].lt(.5).sum()), len(lng)) if len(lng) else np.nan

    t1, s1 = "Uso del plazo según la prioridad", ""
    if len(pu):
        up = [p for p in URGENT_PRIOS if p in pu.index]
        lp = [p for p in LONG_PRIOS if p in pu.index]
        if up and lp:
            u, l = pu.loc[up[0]], pu.loc[lp[0]]
            lead = "Lo urgente llega tarde" if u["uso"] > 1 else "Lo urgente se cierra dentro del plazo"
            t1 = (f"{lead}: «{up[0]}» tarda {fmt_dec(u['uso'])}× su plazo, mientras «{lp[0]}» "
                  f"se cierra en {fmt_dec(l['uso'])}×")
        s1 = (f"El {fmt_pct(early)} de los avisos de largo plazo (dos a seis años) se cerró antes de consumir la mitad "
              f"de su plazo, mientras lo urgente (Mes y Trimestre) cumple el {fmt_pct(r_urg)}. "
              + ("Se resuelve primero lo que puede esperar. " if pd.notna(r_urg) and pd.notna(r_lng) and r_urg < r_lng
                 else "")
              + "Línea roja = se agotó el plazo. Clic en una caja para filtrar.")

    t3, s3 = "Momentos de retraso por prioridad", ""
    ymax, n_late_max = None, 0
    cc = c[c["Prioridad"].isin(PRIORITY_ORDER)]
    if len(cc):
        ly = cc[cc["Tiempo aviso"].eq("Atrasado")].groupby("Año cierre real").size()
        if len(ly):
            ymax, n_late_max = int(ly.idxmax()), int(ly.max())
            t3 = f"{_y(ymax)} fue el momento con más cierres atrasados ({fmt_int(ly.max())})"
            ph = cc.assign(_y=cc["Año cierre real"].astype(int)).groupby(["Prioridad", "_y"])["Tiempo aviso"].agg(
                n="size", r=ontime)
            ph = ph[ph["n"] >= 3]
            zero = ph[ph["r"] == 0].reset_index().groupby("Prioridad").size()
            if len(zero):
                pz = zero.idxmax()
                t3 += (f"; «{pz}» no cumplió ningún cierre en {zero.max()} "
                       f"{_plural(zero.max(), 'año', 'años')}")
            new_tri = d[d["Prioridad"].eq("Trimestre")].groupby("Año").size()
            s3 = ("Celdas rojas = prioridad que no se pudo cumplir ese año. ")
            tri = cc[cc["Prioridad"].eq("Trimestre")]
            if len(new_tri) and new_tri.max() >= 20 and len(tri) and ontime(tri["Tiempo aviso"]) < META_SLA - BANDA_ALERTA:
                s3 += (f"En {int(new_tri.idxmax())} se asignaron {fmt_int(new_tri.max())} avisos «Trimestre», "
                       "un plazo que la operación no estaba logrando. ")
            s3 += "Clic en una celda para segmentar ese año."

    t4, s4 = "¿La prioridad asignada corresponde al riesgo?", ""
    if len(pa):
        risky = pa[pa["_riesgo"]]
        if len(risky):
            rr = risky["_largo"].idxmax()
            t4 = (f"Mala asignación: «{_short(rr, 40)}» es un riesgo, pero el {fmt_pct(risky.loc[rr, '_largo'])} "
                  f"recibió plazo de dos años o más")
        cols = [p for p in PRIORITY_ORDER if p in pa.columns]
        spread = (pa[cols] > 0).sum(axis=1)
        wide = spread.idxmax()
        used = [p for p in cols if pa.loc[wide, p] > 0]
        s4 = ("Prioridad asignada por código problema (avisos con código, sistemático desde 2020); "
              "⚠ = condición de riesgo. "
              + (f"«{_short(wide, 40)}» recibe {int(spread.max())} prioridades distintas, de «{used[0]}» a "
                 f"«{used[-1]}»: la prioridad no sigue un criterio uniforme." if spread.max() >= 3 else ""))

    urg_open_late = int(o[o["Prioridad"].isin(URGENT_PRIOS) & o["Tiempo aviso"].eq("Atrasado")].shape[0])
    kpis = [
        kpi("CUMPLIMIENTO URGENTES", fmt_pct(r_urg), "Mes y Trimestre", sla_kind(r_urg)),
        kpi("CUMPLIMIENTO LARGO PLAZO", fmt_pct(r_lng), "Dos a seis años", sla_kind(r_lng)),
        kpi("CIERRES ANTICIPADOS", fmt_pct(early), "Largo plazo cerrado antes de la mitad del plazo", "warning"),
        kpi("AÑO CON MÁS RETRASOS", _y(ymax) if ymax is not None else "—",
            f"{fmt_int(n_late_max)} cierres atrasados", "danger"),
        kpi("URGENTES VENCIDOS ABIERTOS", fmt_int(urg_open_late), f"Al corte {FECHA_CORTE}",
            "danger" if urg_open_late else "ok"),
        kpi("BRECHA URGENTE vs LARGO", fmt_pts(r_urg - r_lng) if pd.notna(r_urg) and pd.notna(r_lng) else "—",
            "Diferencia de cumplimiento", "danger"),
    ]
    if d.empty or c.empty:
        answer = NO_DATA if d.empty else "No hay cierres con estos filtros."
    else:
        answer = f"Lo urgente cumple el {fmt_pct(r_urg)} y lo de largo plazo el {fmt_pct(r_lng)}."
        causes = []
        if pd.notna(early) and early >= 25:
            causes.append("se cierran antes de tiempo avisos que aún podían esperar")
        risky = pa[pa["_riesgo"] & (pa["_largo"] > 50)] if len(pa) else pa
        if len(risky):
            causes.append("condiciones de riesgo reciben plazos largos")
        if causes:
            answer += " " + (", ".join(causes[:-1]) + " y " + causes[-1] if len(causes) > 1 else causes[0]).capitalize() + "."
    banner = arg_banner("priorizacion", answer)
    return html.Div([
        header(step_title("priorizacion"),
               "Uso del plazo por prioridad, coherencia de la prioridad asignada y momentos de retraso.",
               years, types, depts, prios, extra),
        banner,
        html.Div(kpis, className="kpi-row kpi-row-six"),
        html.Div([
            card(t1, fig_priority_use(d), s1, chart_key="prio-use"),
            card(t4, fig_priority_assignment(d), s4, chart_key="prio-assign"),
            card(t3, fig_priority_heat(d), s3, chart_key="prio-heat"),
        ], className="story-grid story-grid-three story-prioritization"),
    ], className="page")


# ---------------- Capítulo 6 ----------------
def page_atipicos(a, years, types, depts, prios, extra):
    n = len(a)
    ext = a[a["marca"].eq("extremo")]
    esc = a[a["marca"].eq("escaso")]
    atip = a[a["Clase dato"].eq("Atípico dentro de la base")]
    base = a[a["marca"].eq("normal")]
    quick = a[a["Estado aviso"].eq("Cerrado") & a["Días abierto"].le(1)]
    no_prio = a[~a["Prioridad"].isin(PRIORITY_ORDER)]

    t1 = (f"{fmt_int(len(ext))} avisos «extremos» superan {fmt_int(EXTREME_MIN_DAYS)} días y "
          f"{fmt_int(int(ext['Estado aviso'].eq('Abierto').sum()))} siguen abiertos") if len(ext) else \
        "Distribución de días abiertos por prioridad"
    s1 = ("Cada punto es un aviso; la raya azul marca el plazo de su prioridad. Rojo y cian quedan fuera de la "
          "base de análisis; ámbar son atípicos estadísticos (más de Q3 + 1,5·IQR de su prioridad) que sí se "
          "conservan.")
    ey = ext.groupby("Año").size()
    t2 = (f"{fmt_int(ey.max())} de los {fmt_int(len(ext))} extremos se registraron en {int(ey.idxmax())}"
          if len(ey) else "Avisos fuera de la base por año")
    s2 = ("Son casos heredados que distorsionan promedios y tiempos; se analizan aparte para decidir si se "
          "cierran administrativamente o se depuran.")
    t3 = "Motivos por los que un aviso resulta extraño"
    s3 = (f"{fmt_int(len(no_prio))} avisos no tienen una prioridad estándar y {fmt_int(len(quick))} se cerraron en "
          "0–1 días: revisar si son registros de prueba o cierres administrativos.")
    kpis = [
        kpi("REGISTROS TOTALES", fmt_int(n), "Antes de depurar", "info"),
        kpi("BASE ANALIZADA", fmt_int(len(base)), f"{fmt_pct(pct(len(base), n))} · marca normal", "ok"),
        kpi("EXTREMOS EXCLUIDOS", fmt_int(len(ext)),
            f"Mediana: {fmt_int(ext['Días abierto'].median()) if len(ext) else '—'} días abierto", "danger"),
        kpi("ESCASOS EXCLUIDOS", fmt_int(len(esc)), "Prioridad no estándar o datos mínimos", "warning"),
        kpi("ATÍPICOS EN LA BASE", fmt_int(len(atip)), "Se conservan, pero se señalan", "warning"),
        kpi("CIERRES EN 0–1 DÍAS", fmt_int(len(quick)), "Posibles cierres administrativos", "info"),
    ]
    banner = arg_banner("atipicos",
        (f"El {fmt_pct(pct(len(ext) + len(esc), n))} de los registros se excluye: avisos con años abiertos "
         "o sin prioridad válida. Incluirlos inflaría los tiempos y escondería el problema real de gestión."))
    return html.Div([
        header(step_title("atipicos"),
               "Qué registros se excluyen de la base, por qué y cuáles conviene depurar.",
               years, types, depts, prios, extra),
        banner,
        html.Div(kpis, className="kpi-row kpi-row-six"),
        html.Div([
            card(t3, fig_outlier_reasons(a), s3),
            card(t2, fig_outliers_by_year(a), s2),
            card(t1, fig_outlier_scatter(a), s1),
        ], className="story-grid story-grid-three"),
        html.Details([
            html.Summary("Detalle: los 20 avisos más extraños (texto original)"),
            html.Div([outlier_table(a)], className="chart-card story-detail-card story-extra-card"),
        ], className="story-extra"),
    ], className="page")


def _swatch_dot(color, shape="dot"):
    style = {"display": "inline-block", "verticalAlign": "middle", "marginRight": "6px", "background": color}
    if shape == "line":
        style.update(width="18px", height="5px", borderRadius="3px")
    else:
        size = "9px" if shape == "tower" else "12px"
        style.update(width=size, height=size, borderRadius="50%")
    return html.Span(style=style)

def map_reading_guide():
    """Guía breve, en lenguaje sencillo, para leer el mapa integrado."""
    warn = f"{META_SLA - BANDA_ALERTA:.0f}"
    meta = f"{META_SLA:.0f}"

    def row(color, text, shape="dot"):
        return html.Li([_swatch_dot(color, shape), text])

    blocks = [
        html.Div([
            html.Div("1 · Líneas: ¿cumplen los plazos?", className="map-guide-title"),
            html.Ul([
                row(GREEN, f"Verde: cierra a tiempo el {meta} % o más (cumple la meta).", "line"),
                row(AMBER, f"Ámbar: entre {warn} % y {meta} % (en riesgo).", "line"),
                row(RED, f"Rojo: menos de {warn} % (crítica).", "line"),
                row(NEUTRAL, f"Gris: menos de {MIN_CERRADOS_LINEA} cierres, no se puede evaluar.", "line"),
                html.Li("Más gruesa = más avisos pendientes por atender."),
            ]),
        ], className="map-guide-block"),
        html.Div([
            html.Div("2 · Torres: ¿dónde está el problema puntual?", className="map-guide-title"),
            html.Ul([
                row(RED, "Roja: tiene avisos vencidos. Es el punto a visitar primero.", "tower"),
                row(AMBER, "Ámbar: tiene pendientes, pero aún dentro del plazo.", "tower"),
                row(GREEN, "Verde: sin pendientes.", "tower"),
                html.Li("Más grande = más avisos registrados en esa torre."),
            ]),
        ], className="map-guide-block"),
        html.Div([
            html.Div("3 · Municipios: ¿cuánta carga sigue abierta?", className="map-guide-title"),
            html.Ul([
                row(RED, "Rojo: 67 % o más de sus avisos sigue abierto."),
                row(AMBER, "Ámbar: entre 34 % y 66 % sigue abierto."),
                row(GREEN, "Verde: 33 % o menos sigue abierto."),
                html.Li("Círculo más grande = más avisos en el municipio."),
            ]),
        ], className="map-guide-block"),
        html.Div([
            html.Div("4 · Cómo usarlo", className="map-guide-title"),
            html.Ul([
                html.Li("En el panel del mapa, «Solo lo crítico» deja únicamente lo que está en rojo."),
                html.Li("Marca o desmarca cada categoría para comparar."),
                html.Li("Pasa el cursor sobre una línea, torre o municipio para ver su ficha con cifras."),
                html.Li("El icono de capas (arriba a la derecha) cambia el fondo: relieve, calles o fondo claro."),
                html.Li("Los filtros laterales y los clics en las gráficas también filtran el mapa."),
            ]),
        ], className="map-guide-block"),
    ]
    return html.Details([
        html.Summary("¿Cómo leer este mapa? (guía rápida)"),
        html.Div(blocks, className="map-guide-grid"),
        html.Div([
            html.B("Ejemplo de lectura: "),
            "una línea roja y gruesa con varias torres rojas es la primera prioridad: incumple la meta, "
            "acumula muchos pendientes y ya tiene avisos vencidos. Un municipio grande y rojo indica una zona "
            "con mucha carga que sigue sin resolverse.",
        ], className="map-guide-example"),
    ], open=False, className="map-guide")

def page_territorio(d, years, types, depts, prios, extra):
    lines = build_line_stats(d)
    evaluated = lines[lines["Cerrados"] >= MIN_CERRADOS_LINEA] if not lines.empty else lines
    if len(evaluated):
        venc_lines = evaluated.sort_values("Vencidos", ascending=False)
        top = venc_lines.iloc[0]
        map_summary = (
            f"La línea con mayor número de pendientes vencidos es {top['Linea']} "
            f"({fmt_int(top['Vencidos'])} casos), con un cumplimiento de {fmt_pct(top['Cumplimiento'])}. "
            "Consulta los detalles de cada línea, torre y municipio directamente en el mapa."
        ) if top["Vencidos"] > 0 else (
            "El mapa permite consultar la distribución de líneas, torres y avisos municipales, "
            "así como los indicadores de gestión de cada municipio."
        )
    else:
        map_summary = "No hay líneas evaluables con los filtros seleccionados. El mapa conserva la consulta territorial disponible."

    return html.Div([
        header(step_title("territorio"),
               "Visualización integrada de líneas, torres y municipios para identificar zonas críticas y orientar la asignación de cuadrillas.",
               years, types, depts, prios, extra),
        arg_banner("territorio",
                   "El foco se corrige en campo: el mapa ubica las líneas, torres y municipios con avisos vencidos. "
                   "Una línea roja y gruesa con torres rojas es la primera prioridad de intervención."),
        html.Div(territory_kpis(d), className="kpi-row kpi-row-six"),
        html.Div([
            html.H2("Mapa integrado de líneas de transmisión, torres y gestión municipal", className="chart-title"),
            map_reading_guide(),
            integrated_map(d),
            html.Div(map_summary, className="chart-subtitle", title=map_summary),
            html.Div(
                "El trazado de las líneas es aproximado: conecta las torres según su numeración y no representa "
                "necesariamente el trazado oficial de la infraestructura.",
                className="map-note"
            )
        ], className="chart-card integrated-map-card territory-map-card"),
    ], className="page page-territory")

def page_placeholder():
    return build_home()


# ============================================================
# BARRA LATERAL Y LAYOUT PRINCIPAL
# ============================================================
years_opts = [{"label": _year_label(y) + (" (parcial)" if y == PARTIAL_YEAR else ""), "value": int(y)} for y in YEARS]
prio_opts = [{"label": p, "value": p} for p in PRIORITY_ORDER if p in df["Prioridad"].unique()]

def _field(label, control):
    """Filtro con su etiqueta asociada (htmlFor) para tecnologías de asistencia."""
    return html.Div([html.Label(label, className="tb-label", htmlFor=control.id), control], className="tb-field")

filter_toolbar = html.Div([
    _field("AÑO", dcc.Dropdown(id="f-year", options=years_opts, value=[], multi=True, clearable=True,
                               searchable=True, placeholder="Todos los años")),
    _field("TIPO DE AVISO", dcc.Dropdown(id="f-type", options=options("Tipo de aviso"), value=[], multi=True,
                                         clearable=True, searchable=True, placeholder="Todos los tipos")),
    _field("DEPARTAMENTO", dcc.Dropdown(id="f-dept", options=options("Departamento"), value=[], multi=True,
                                        clearable=True, searchable=True, placeholder="Todos los departamentos")),
    _field("PRIORIDAD", dcc.Dropdown(id="f-prio", options=prio_opts, value=[], multi=True, clearable=True,
                                     searchable=True, placeholder="Todas las prioridades")),
], className="page-filter-row page-filter-controls", role="group", **{"aria-label": "Filtros del tablero"})

# ------------------------------------------------------------
# Barra lateral: identidad, navegación y acciones globales
# ------------------------------------------------------------
NAV_ITEMS = ([("inicio", "/inicio", "Inicio"), ("conclusion", "/conclusion", "Conclusión")]
             + [(k, p, f"{i + 1} · {short}") for i, (k, p, _q, short) in enumerate(STORY_STEPS)]
             + [(ANNEX_STEP[0], ANNEX_STEP[1], f"Anexo · {ANNEX_STEP[3]}")])
# Rutas de versiones anteriores que se redirigen al capítulo equivalente.
LEGACY_PATHS = {"/": "/inicio", "/resumen": "/evolucion", "/cumplimiento": "/critico", "/pendientes": "/priorizacion"}

def _nav_children(label, current=False):
    """Punto decorativo + texto; la página actual se anuncia a los lectores de pantalla."""
    return [html.Span(className="nav-dot", **{"aria-hidden": "true"}), label] + (
        [html.Span(" (página actual)", className="sr-only")] if current else [])


sidebar = html.Aside([
    html.Div([
        html.Img(src="/assets/logo_emblem.png", className="sidebar-brand-logo", alt="ENERGY"),
        html.Div("GESTIÓN DE AVISOS", className="sidebar-brand-title"),
        html.Div("GRID INTELLIGENCE · EQ 2", className="sidebar-brand-tag"),
    ], className="sidebar-brand"),
    html.Nav([
        dcc.Link(_nav_children("Inicio"), href="/inicio", className="nav-link", id="nav-inicio"),
        html.Div("LA HISTORIA", className="section-label", **{"aria-hidden": "true"}),
    ] + [
        dcc.Link(_nav_children(label), href=path, className="nav-link", id=f"nav-{key}")
        for key, path, label in NAV_ITEMS[1:-1]
    ] + [
        html.Div("ANEXO", className="section-label", **{"aria-hidden": "true"}),
        dcc.Link(_nav_children(NAV_ITEMS[-1][2]), href=NAV_ITEMS[-1][1], className="nav-link",
                 id=f"nav-{NAV_ITEMS[-1][0]}"),
    ], className="sidebar-nav", **{"aria-label": "Páginas del tablero"}),
    html.Div("ACCIONES", className="section-label sidebar-actions-label"),
    html.Div([
        html.Button("Restablecer filtros", id="reset-filters", n_clicks=0, className="sidebar-action-btn",
                    title="Quitar todos los filtros"),
        html.Button([html.Span("☾", className="ti-moon", **{"aria-hidden": "true"}),
                     html.Span("☀", className="ti-sun", **{"aria-hidden": "true"}),
                     html.Span("Modo oscuro / claro")], id="theme-toggle", n_clicks=0,
                    className="sidebar-action-btn", title="Cambiar entre modo claro y oscuro"),
    ], className="sidebar-actions"),
    html.Div("FILTROS", className="section-label sidebar-filters-label"),
    html.Div([filter_toolbar], className="sidebar-filters"),
    html.Div([
        html.H2("AUTORES · EQUIPO 2", className="authors-title"),
        html.Div([html.Div("MG", className="author-avatar", **{"aria-hidden": "true"}), html.Div("Mauricio Guerrero", className="author-name")], className="author-row"),
        html.Div([html.Div("DR", className="author-avatar", **{"aria-hidden": "true"}), html.Div("Daniel Rodriguez", className="author-name")], className="author-row"),
        html.Div([html.Div("JB", className="author-avatar", **{"aria-hidden": "true"}), html.Div("Juan Bojacá", className="author-name")], className="author-row"),
        html.Div([html.Div("AN", className="author-avatar", **{"aria-hidden": "true"}), html.Div("Andres Nova", className="author-name")], className="author-row")
    ], className="authors-panel"),
], id="sidebar", className="sidebar", **{"aria-label": "Navegación, acciones y filtros"})

app.layout = html.Div([
    # Primer elemento enfocable: permite saltar la barra lateral con el teclado.
    html.A("Saltar al contenido principal", href="#main-content", className="skip-link"),
    dcc.Location(id="url", refresh=False),
    dcc.Store(id="extra-filters", data={}),
    dcc.Store(id="theme-store", storage_type="local"),
    html.Div([
        sidebar,
        html.Main([
            html.Div([
                html.Button("☰", id="sidebar-toggle", n_clicks=0, className="sidebar-toggle-btn",
                            title="Mostrar u ocultar la barra izquierda", **{"aria-label": "Mostrar u ocultar navegación"}),
                html.Div(id="page-header-content"),
            ], className="main-heading-shell"),
            html.Div(id="page-content"),
        ], className="main-content", id="main-content", tabIndex=-1),
    ], className="app-body"),
], className="app-shell")

# ============================================================
# CALLBACKS
# ============================================================

@app.callback(
    Output("f-year", "value"),
    Output("f-type", "value"),
    Output("f-dept", "value"),
    Output("f-prio", "value"),
    Output("extra-filters", "data"),
    Input("reset-filters", "n_clicks"),
    prevent_initial_call=True
)
def reset_filters(_):
    return [], [], [], [], {}

def _toggle(values, val):
    return [v for v in values if v != val] if val in values else values + [val]

@app.callback(
    Output("f-year", "value", allow_duplicate=True),
    Output("f-type", "value", allow_duplicate=True),
    Output("f-dept", "value", allow_duplicate=True),
    Output("f-prio", "value", allow_duplicate=True),
    Output("extra-filters", "data", allow_duplicate=True),
    Input({"type": "interactive-chart", "id": ALL}, "clickData"),
    State("f-year", "value"),
    State("f-type", "value"),
    State("f-dept", "value"),
    State("f-prio", "value"),
    State("extra-filters", "data"),
    prevent_initial_call=True
)
def handle_all_chart_clicks(click_list, years, types, depts, prios, extra):
    # Ignorar disparos vacíos cuando se renderiza una nueva pestaña
    if not ctx.triggered or not ctx.triggered[0].get("value"):
        return (dash.no_update,) * 5

    trig_id = ctx.triggered_id
    if not isinstance(trig_id, dict):
        return (dash.no_update,) * 5

    chart_key = trig_id.get("id")
    point = ctx.triggered[0]["value"]["points"][0]

    years = list(years or [])
    types = list(types or [])
    depts = list(depts or [])
    prios = list(prios or [])
    extra = dict(extra or {})

    def _meta0():
        meta = point.get("customdata")
        if isinstance(meta, (list, tuple)) and meta:
            return meta[0]
        return meta

    def _toggle_extra(key, val):
        if val in (None, ""):
            return
        extra[key] = None if extra.get(key) == val else val

    def _year_from(v):
        try:
            return int(str(v).rstrip("*"))
        except (TypeError, ValueError):
            return None

    if chart_key in ("y-comp", "origin", "dest"):
        y = _year_from(point.get("x"))
        if y is not None:
            extra["anio_cierre"] = None if extra.get("anio_cierre") == y else y

    elif chart_key == "cap-year":
        y = _year_from(_meta0())
        if y is not None:
            extra["anio_cierre"] = None if extra.get("anio_cierre") == y else y

    elif chart_key == "prio-heat":
        y = _year_from(point.get("x"))
        if y is not None:
            extra["anio_cierre"] = None if extra.get("anio_cierre") == y else y

    elif chart_key == "zone-heat":
        sector = str(point.get("y", "")).split(" · ")[0]
        _toggle_extra("sector", sector)
        y = _year_from(point.get("x"))
        if y is not None and extra.get("sector"):
            extra["anio_cierre"] = y

    elif chart_key in ("cap-sector", "rank-sector"):
        _toggle_extra("sector", _meta0())

    elif chart_key in ("cond-year", "cond-zone", "cond-why", "prio-assign"):
        _toggle_extra("condicion", _meta0())

    elif chart_key == "prio-use":
        val = point.get("x")
        if val in PRIORITY_ORDER:
            prios = _toggle(prios, val)

    return years, types, depts, prios, extra

@app.callback(
    Output("page-header-content", "children"),
    Output("page-content", "children"),
    Input("url", "pathname"),
    Input("f-year", "value"),
    Input("f-type", "value"),
    Input("f-dept", "value"),
    Input("f-prio", "value"),
    Input("extra-filters", "data"),
    Input("theme-store", "data")
)
def render_page(pathname, years, types, depts, prios, extra, theme):
    token = CURRENT_THEME.set("dark" if theme == "dark" else "light")
    seq_token = CARD_SEQ.set([0])
    try:
        d = filter_data(years, types, depts, prios, extra)
        path = LEGACY_PATHS.get(pathname or "/inicio", pathname or "/inicio")
        if path == "/conclusion": page = page_conclusion(d, years, types, depts, prios, extra)
        elif path == "/foco": page = page_foco(d, years, types, depts, prios, extra)
        elif path == "/cuadrillas": page = page_cuadrillas(d, years, types, depts, prios, extra)
        elif path == "/evolucion": page = page_evolucion(d, years, types, depts, prios, extra)
        elif path == "/critico": page = page_critico(d, years, types, depts, prios, extra)
        elif path == "/capacidad": page = page_capacidad(d, years, types, depts, prios, extra)
        elif path == "/priorizacion": page = page_priorizacion(d, years, types, depts, prios, extra)
        elif path == "/territorio": page = page_territorio(d, years, types, depts, prios, extra)
        elif path == "/atipicos":
            page = page_atipicos(filter_all(years, types, depts, prios), years, types, depts, prios, extra)
        else:
            page = html.Div([header("Inicio", ""),
                             html.Div(dcc.Link("Empezar la historia: ver la conclusión →", href="/conclusion",
                                               className="home-cta-link"), className="home-cta"),
                             build_home()], className="page")
        children = list(page.children) if isinstance(page.children, (list, tuple)) else [page.children]
        page_header = children[0] if children else None
        page_body = html.Div(children[1:], className=page.className or "page")
        return page_header, page_body
    finally:
        CURRENT_THEME.reset(token)
        CARD_SEQ.reset(seq_token)

# Modo claro/oscuro: el atributo data-theme del <html> activa los tokens de color del CSS
# y el valor guardado hace que render_page re-coloree las gráficas.
app.clientside_callback(
    """
    function(n, cur) {
        var ctx = window.dash_clientside.callback_context;
        var clicked = ctx.triggered && ctx.triggered.length > 0 &&
                      ctx.triggered[0].prop_id === 'theme-toggle.n_clicks';
        var t = cur;
        if (!t) {
            t = (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
        }
        if (clicked) { t = (t === 'dark') ? 'light' : 'dark'; }
        document.documentElement.setAttribute('data-theme', t);
        return (t === cur) ? window.dash_clientside.no_update : t;
    }
    """,
    Output("theme-store", "data"),
    Input("theme-toggle", "n_clicks"),
    State("theme-store", "data"),
)

@app.callback(
    [Output(f"nav-{key}", "className") for key, _, _ in NAV_ITEMS]
    + [Output(f"nav-{key}", "children") for key, _, _ in NAV_ITEMS],
    Input("url", "pathname")
)
def active_nav(path):
    p = LEGACY_PATHS.get(path or "/inicio", path or "/inicio")
    classes = [("nav-link active" if p == x else "nav-link") for _, x, _ in NAV_ITEMS]
    children = [_nav_children(label, current=(p == x)) for _, x, label in NAV_ITEMS]
    return classes + children

@app.callback(
    Output("sidebar", "className"), Input("sidebar-toggle", "n_clicks")
)
def toggle_sidebar(n):
    return "sidebar collapsed" if n and n % 2 == 1 else "sidebar"

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=int(os.environ.get("PORT", 8050)))
