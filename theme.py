"""
theme.py — Paleta ENERGY (fuente única de colores).

Para cambiar la paleta de TODO el proyecto (gráficas + home) edite solo
los cinco colores de marca de esta sección. El CSS de /assets usa los
mismos valores (ver bloque :root en assets/style.css).
"""

# ------------------------------------------------------------
# 1) Colores de marca (paleta oficial)
# ------------------------------------------------------------
NAVY   = "#10274F"   # Azul profundo   (más oscuro)
NAVY_2 = "#183B78"   # Azul marino
BLUE   = "#1F4D9C"   # Azul corporativo (primario)
BLUE_2 = "#2863C9"   # Azul intenso
CYAN   = "#3078F2"   # Azul brillante   (acento)

BRAND = [
    ("Azul profundo", NAVY, "Fondos oscuros, texto sobre claro"),
    ("Azul marino", NAVY_2, "Variación oscura"),
    ("Azul corporativo", BLUE, "Color primario"),
    ("Azul intenso", BLUE_2, "Variación media"),
    ("Azul brillante", CYAN, "Acento y énfasis"),
]


# ------------------------------------------------------------
# 2) Utilidades para derivar tonos a partir de la marca
# ------------------------------------------------------------
def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(c1, c2, t):
    """Mezcla c1 -> c2. t=0 devuelve c1, t=1 devuelve c2."""
    a, b = _rgb(c1), _rgb(c2)
    return "#{:02X}{:02X}{:02X}".format(*(round(x + (y - x) * t) for x, y in zip(a, b)))


def tint(c, t):
    """Aclara un color mezclándolo con blanco (t entre 0 y 1)."""
    return mix(c, "#FFFFFF", t)


# ------------------------------------------------------------
# 3) Colores derivados y semánticos
# ------------------------------------------------------------
LIGHT_BLUE = tint(CYAN, 0.50)
# Colores semánticos con contraste WCAG 2.1 AA: ≥ 4,5:1 frente al blanco (texto blanco
# sobre barras y celdas, y texto de color sobre fondo claro).
GREEN = "#3B6D11"    # semántico: cumplimiento            (6,2:1 sobre blanco)
RED = "#C62828"      # semántico: abierto / atraso / alerta (5,6:1; antes #E24B4A, 3,9:1)
AMBER = "#9C5D0A"    # semántico: acumulado / advertencia  (5,3:1; antes #BA7517, 3,8:1)
TEXT = "#1A2540"
MUTED = "#3D4F6B"
GRID = "#E8EDF4"
NEUTRAL = "#7D8EA1"  # categoría neutra: 3,4:1 sobre blanco (antes #A9B6C3, 2,0:1)

DERIVED = [
    ("Brillante 50%", tint(CYAN, 0.50)),
    ("Brillante 75%", tint(CYAN, 0.75)),
    ("Corporativo 50%", tint(BLUE, 0.50)),
    ("Corporativo 80%", tint(BLUE, 0.80)),
    ("Corporativo 92%", tint(BLUE, 0.92)),
]

# Series categóricas (Pareto, líneas por prioridad): marca + tonos claros
# intercalados para que las series vecinas se distingan.
INSTITUTIONAL_PALETTE = [
    NAVY, CYAN, NAVY_2, tint(CYAN, 0.45), BLUE,
    tint(BLUE, 0.50), BLUE_2, tint(NAVY_2, 0.55), tint(CYAN, 0.70),
]

TYPE_COLORS = {
    "Vegetación": NAVY,
    "Construcciones": BLUE,
    "Obras": CYAN,
    "Permiso Ingreso": tint(CYAN, 0.50),
    "Invasión/Explanacion": tint(BLUE, 0.70),
}
STATUS_COLORS = {"Cerrado": BLUE, "Abierto": RED}
# "A tiempo" usa el verde semántico de cumplimiento en todas las páginas.
TIME_COLORS = {"A tiempo": GREEN, "Atrasado": RED}
CTE_COLORS = {"Centro": NAVY, "Suroccidente": CYAN, "Sin dato": NEUTRAL}

# Escala de calor: de casi blanco a azul profundo.
HEATMAP_SCALE = [
    [0.00, tint(CYAN, 0.94)],
    [0.25, tint(CYAN, 0.75)],
    [0.50, CYAN],
    [0.78, BLUE],
    [1.00, NAVY],
]

# Ranking: 10 pasos, del más claro al más oscuro.
RANK_PALETTE = [mix(tint(CYAN, 0.60), NAVY, i / 9) for i in range(10)]

# Sombreado y líneas de año en la gráfica de cumplimiento mensual.
YEAR_BAND = tint(BLUE, 0.92)
YEAR_LINE = tint(BLUE, 0.70)


# ------------------------------------------------------------
# 4) Modo oscuro
# ------------------------------------------------------------
import re

# Las gráficas se construyen una sola vez con la paleta clara y, en modo
# oscuro, se re-colorean con este mapa (mismas familias de azul de la marca,
# solo más luminosas donde el tono original se perdería sobre el fondo).
# Los tokens de color de la interfaz (tarjetas, textos, bordes) viven en
# assets/style.css, bajo [data-theme="dark"].
DARK_CARD = NAVY                       # fondo de tarjeta en modo oscuro

DARK_COLOR_MAP = {
    TEXT: "#E8EEF9",                   # texto principal
    MUTED: "#A9B8D3",                  # texto secundario
    GRID: "#23406F",                   # cuadrícula
    NAVY: "#D2E1FC",                   # serie más oscura -> la más clara
    NAVY_2: "#9DBEF7",
    BLUE: "#6C9CEE",
    GREEN: "#68A82D",                  # verde semántico, más luminoso
    RED: "#FF8A80",                    # rojo semántico legible sobre azul profundo
    AMBER: "#F0B45A",                  # ámbar semántico legible sobre azul profundo
    YEAR_BAND: "#16305E",              # sombreado por año
    YEAR_LINE: "#2B4A80",
}
# BLUE_2, CYAN y NEUTRAL ya tienen contraste suficiente sobre DARK_CARD.
_DARK_MAP_UPPER = {k.upper(): v for k, v in DARK_COLOR_MAP.items()}


def _lum(h):
    r, g, b = _rgb(h)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def _dark_color(value, parent_key=None):
    """Devuelve el color equivalente en modo oscuro (o el mismo si no aplica)."""
    if not isinstance(value, str):
        return value
    v = value.strip()
    if v.lower() == "white":
        # Solo los separadores de las donas (marker.line) toman el color de la tarjeta.
        return DARK_CARD if parent_key == "line" else value
    if v.startswith("#") and len(v) == 7:
        mapped = _DARK_MAP_UPPER.get(v.upper())
        if mapped:
            return mapped
        # Tonos muy oscuros no mapeados: se aclaran para no perderse en el fondo.
        if _lum(v) < 0.20:
            return mix(v, "#FFFFFF", 0.55)
    return value


def _remap_text(s):
    """Re-colorea los estilos en línea dentro de textos HTML de Plotly (anotaciones)."""
    for src, dst in _DARK_MAP_UPPER.items():
        s = re.sub(re.escape(src), dst, s, flags=re.IGNORECASE)
    return s


_COLOR_KEYS = ("color", "colors", "bgcolor", "bordercolor", "linecolor",
               "gridcolor", "fillcolor", "tickcolor", "zerolinecolor")


def _remap(obj, parent_key=None):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k == "text" and isinstance(v, str):
                out[k] = _remap_text(v)
            elif k == "colorscale":
                # Las escalas de los mapas de calor conservan sus tonos: llevan cifras en blanco
                # que necesitan el mismo contraste en ambos modos.
                out[k] = v
            elif k in _COLOR_KEYS and isinstance(v, str):
                # En "color" el contexto (p. ej. "line") lo da el padre.
                out[k] = _dark_color(v, parent_key=parent_key if k == "color" else k)
            else:
                out[k] = _remap(v, k)
        return out
    if isinstance(obj, (list, tuple)):
        return [(_dark_color(x, parent_key) if isinstance(x, str) else _remap(x, parent_key))
                for x in obj]
    return obj


def themed_figure(fig, mode):
    """Aplica el modo (claro/oscuro) a una figura de Plotly. En claro no cambia nada."""
    if mode != "dark" or fig is None:
        return fig
    import plotly.graph_objects as go
    d = fig.to_dict()
    template = d.get("layout", {}).pop("template", None)
    d = _remap(d)
    if template is not None:
        d["layout"]["template"] = template
    return go.Figure(d)
