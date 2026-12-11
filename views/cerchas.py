"""Vista de Fase 2 con la misma salida que sm/Entrega2_Estesi_final.sm.

Muestra:
1. Datos de entrada
2. Diagnóstico de isostaticidad
3. TablaBarras y TablaReacciones
4. Gráfico de la cercha
"""

from __future__ import annotations

from math import hypot
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Polygon

from core.cerchas import parse_cercha_txt
from core.cerchas_estatica import (
    ESTADO_IMPROPIO,
    MENSAJE_INESTABLE,
    MENSAJE_NO_ISO,
    estado_texto,
    resolver_estatica,
)
from ui import card_title, error_card

BASE_DIR = Path(__file__).resolve().parents[1]
DATOS = BASE_DIR / "datos"


def _fmt(valor: float) -> str:
    texto = f"{float(valor):.4f}".rstrip("0").rstrip(".")
    if texto in ("", "-0"):
        return "0"
    return texto


def _tabla_nodos(cercha) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "Nodo": n.id,
            "X": _fmt(n.x),
            "Y": _fmt(n.y),
            "Fx": _fmt(n.cx),
            "Fy": _fmt(n.cy),
            "Apoyo_X": n.apoyo_x,
            "Apoyo_Y": n.apoyo_y,
        }
        for n in cercha.nodos
    ])


def _tabla_barras_entrada(cercha) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "Barra": b.id,
            "Nodo_Inicial": b.n1,
            "Nodo_Final": b.n2,
        }
        for b in cercha.barras
    ])


def _tabla_barras_resultado(cercha, resultado) -> pd.DataFrame:
    filas = []
    for i, barra in enumerate(cercha.barras):
        valor = float(resultado.N[i])
        if abs(valor) <= 1e-9:
            tipo = "Cero (0)"
        elif valor > 0:
            tipo = "Tracción (+)"
        else:
            tipo = "Compresión (-)"
        filas.append({
            "Barra": barra.id,
            "Nodo_i": barra.n1,
            "Nodo_f": barra.n2,
            "Esfuerzo_N": _fmt(valor),
            "Tipo": tipo,
        })
    return pd.DataFrame(filas)


def _tabla_reacciones(cercha, resultado) -> pd.DataFrame:
    filas = []
    for nodo in cercha.nodos:
        if nodo.apoyo_x:
            filas.append({
                "Nodo": nodo.id,
                "Reacción": "Rx",
                "Valor": _fmt(resultado.R.get(f"{nodo.id}x", 0.0)),
            })
        if nodo.apoyo_y:
            filas.append({
                "Nodo": nodo.id,
                "Reacción": "Ry",
                "Valor": _fmt(resultado.R.get(f"{nodo.id}y", 0.0)),
            })
    return pd.DataFrame(filas)


def _estado_smath(cercha) -> str:
    if cercha.gh > 0:
        return "CERCHA HIPERESTÁTICA (GH > 0) — No se resuelve en este programa"
    if cercha.gh < 0:
        return "MECANISMO / HIPOSTÁTICA (GH < 0) — No se resuelve en este programa"
    return "CERCHA ISOSTÁTICA (GH = 0) — Cálculo completado"


def _mensaje_no_calculado(cercha) -> str:
    if cercha.gh != 0:
        return "No calculado: La estructura NO es isostática."
    return "No calculado: Configuración geométrica inestable."


def _grafico_matplotlib(cercha, resultado):
    """DCL de la cercha: barras, nudos, apoyos, cargas, reacciones y fuerzas."""
    if resultado is None:
        return None

    BG = "#0b1120"
    GRID = "#1e293b"
    TEXT = "#cbd5e1"
    MUTED = "#94a3b8"
    TENSION = "#38bdf8"
    COMPRESION = "#f87171"
    CERO = "#64748b"
    CARGA = "#ef4444"
    REACCION = "#34d399"
    APOYO = "#3b82f6"

    fig, ax = plt.subplots(figsize=(10.5, 6.4), dpi=150)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)

    xs = [n.x for n in cercha.nodos]
    ys = [n.y for n in cercha.nodos]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    span = max(xmax - xmin, ymax - ymin, 1.0)
    pad = 0.30 * span
    ax.set_xlim(xmin - pad, xmax + pad)
    ax.set_ylim(ymin - pad, ymax + pad)
    ax.set_aspect("equal", adjustable="box")
    ax.grid(True, color=GRID, linewidth=0.8, linestyle="--", alpha=0.6)
    ax.tick_params(colors=TEXT, labelsize=8)
    for spine in ax.spines.values():
        spine.set_color("#334155")
    ax.set_xlabel("x (m)", color=MUTED, fontsize=9)
    ax.set_ylabel("y (m)", color=MUTED, fontsize=9)
    ax.set_title(
        "Cercha isostática — fuerzas axiales y reacciones",
        color="#e2e8f0",
        fontsize=11,
        fontweight="bold",
        pad=12,
    )

    cx0 = sum(xs) / len(xs)
    cy0 = sum(ys) / len(ys)
    flecha = 0.16 * span
    m = len(cercha.barras)
    off_lbl = 0.075 * span if m <= 12 else 0.055 * span
    fs = 9 if m <= 12 else 8 if m <= 20 else 7
    posiciones = []

    def elegir_posicion(candidatos):
        for cand in candidatos:
            if all(hypot(cand[0] - px, cand[1] - py) > 0.085 * span for px, py in posiciones):
                return cand
        return candidatos[0]

    def dibujar_flecha(x0, y0, x1, y1, color, ancho=2.2):
        ax.annotate(
            "",
            xy=(x1, y1),
            xytext=(x0, y0),
            arrowprops=dict(
                arrowstyle="-|>",
                color=color,
                lw=ancho,
                shrinkA=0,
                shrinkB=0,
                mutation_scale=13,
            ),
            zorder=9,
        )

    def texto(valor, color, x, y, ha="left", va="center", size=7.5):
        ax.text(
            x,
            y,
            valor,
            color=color,
            fontsize=size,
            fontweight="bold",
            ha=ha,
            va=va,
            zorder=10,
            bbox=dict(boxstyle="round,pad=0.16", facecolor=BG, edgecolor="none", alpha=0.82),
        )

    # Barras y fuerzas axiales
    for i, barra in enumerate(cercha.barras):
        a = cercha.nodo(barra.n1)
        b = cercha.nodo(barra.n2)
        valor = float(resultado.N[i])
        if abs(valor) <= 1e-9:
            color, etiqueta = CERO, "0"
        elif valor > 0:
            color, etiqueta = TENSION, f"+{_fmt(valor)} kN (T)"
        else:
            color, etiqueta = COMPRESION, f"{_fmt(valor)} kN (C)"

        ax.plot(
            [a.x, b.x],
            [a.y, b.y],
            color=color,
            lw=4.0 if m <= 14 else 3.2,
            solid_capstyle="round",
            zorder=2,
        )

        mx = (a.x + b.x) / 2.0
        my = (a.y + b.y) / 2.0
        dx = b.x - a.x
        dy = b.y - a.y
        largo = hypot(dx, dy) or 1.0
        nx, ny = -dy / largo, dx / largo
        if nx * (mx - cx0) + ny * (my - cy0) < 0:
            nx, ny = -nx, -ny
        if abs(ny) < 1e-9 and nx < 0:
            nx, ny = -nx, -ny

        candidatos = [
            (mx + nx * off_lbl, my + ny * off_lbl),
            (mx - nx * off_lbl, my - ny * off_lbl),
            (mx + nx * off_lbl * 1.6, my + ny * off_lbl * 1.6),
            (mx - nx * off_lbl * 1.6, my - ny * off_lbl * 1.6),
        ]
        px, py = elegir_posicion(candidatos)
        posiciones.append((px, py))
        ax.text(
            px,
            py,
            etiqueta,
            color=color,
            fontsize=fs,
            fontweight="bold",
            ha="center",
            va="center",
            zorder=6,
            bbox=dict(boxstyle="round,pad=0.18", facecolor=BG, edgecolor="none", alpha=0.82),
        )

    # Nudos
    ax.plot(
        xs,
        ys,
        linestyle="none",
        marker="o",
        markersize=7,
        markerfacecolor="#f8fafc",
        markeredgecolor=APOYO,
        markeredgewidth=2,
        zorder=7,
    )
    for n in cercha.nodos:
        ax.text(
            n.x,
            n.y + 0.035 * span,
            f"N{n.id}",
            color=TEXT,
            fontsize=8.5,
            fontweight="bold",
            ha="center",
            va="bottom",
            zorder=8,
        )

    # Apoyos
    w = 0.045 * span
    d = 0.10 * span
    for n in cercha.nodos:
        if n.apoyo_x and n.apoyo_y:
            ax.add_patch(Polygon(
                [(n.x - w, n.y - d), (n.x + w, n.y - d), (n.x, n.y)],
                closed=True, facecolor=APOYO, edgecolor=APOYO, zorder=4,
            ))
            ax.plot([n.x - 1.35 * w, n.x + 1.35 * w], [n.y - d, n.y - d],
                    color=APOYO, lw=3, zorder=4)
            for k in (-1.2, -0.4, 0.4, 1.2):
                ax.plot([n.x + k * w, n.x + k * w + 0.35 * w],
                        [n.y - d - 0.015 * span, n.y - d - 0.05 * span],
                        color=APOYO, lw=1, zorder=3)
            ax.text(n.x, n.y - d - 0.07 * span, "Fijo", color=APOYO,
                    fontsize=7.5, ha="center", va="top", zorder=8)
        elif n.apoyo_y:
            ax.add_patch(Polygon(
                [(n.x - w, n.y - d), (n.x + w, n.y - d), (n.x, n.y)],
                closed=True, facecolor=APOYO, edgecolor=APOYO, zorder=4,
            ))
            ax.plot([n.x - 1.35 * w, n.x + 1.35 * w], [n.y - d, n.y - d],
                    color=APOYO, lw=3, zorder=4)
            for dxc in (-0.45 * w, 0.45 * w):
                ax.add_patch(Circle(
                    (n.x + dxc, n.y - d - 0.025 * span), 0.018 * span,
                    facecolor=BG, edgecolor=APOYO, lw=2, zorder=5,
                ))
            ax.text(n.x, n.y - d - 0.075 * span, "Rodillo", color=APOYO,
                    fontsize=7.5, ha="center", va="top", zorder=8)
        elif n.apoyo_x:
            sentido = -1 if n.x <= cx0 else 1
            ax.add_patch(Polygon(
                [(n.x + sentido * d, n.y - w), (n.x + sentido * d, n.y + w), (n.x, n.y)],
                closed=True, facecolor=APOYO, edgecolor=APOYO, zorder=4,
            ))
            ax.plot([n.x + sentido * d, n.x + sentido * d],
                    [n.y - 1.35 * w, n.y + 1.35 * w], color=APOYO, lw=3, zorder=4)
            for dyc in (-0.45 * w, 0.45 * w):
                ax.add_patch(Circle(
                    (n.x + sentido * (d + 0.025 * span), n.y + dyc), 0.018 * span,
                    facecolor=BG, edgecolor=APOYO, lw=2, zorder=5,
                ))
            ax.text(n.x + sentido * (d + 0.06 * span), n.y, "Rodillo", color=APOYO,
                    fontsize=7.5, ha="left" if sentido > 0 else "right",
                    va="center", zorder=8)

    # Cargas nodales
    for n in cercha.nodos:
        lado_n = -1 if n.x <= cx0 else 1
        if abs(n.cx) > 1e-9:
            tip_x = n.x + (flecha if n.cx > 0 else -flecha)
            dibujar_flecha(n.x, n.y, tip_x, n.y, CARGA)
            texto(
                f"Fx = {_fmt(n.cx)} kN", CARGA,
                tip_x,
                n.y + (0.03 * span if n.y <= cy0 else -0.03 * span),
                ha="center",
                va="bottom" if n.y <= cy0 else "top",
            )
        if abs(n.cy) > 1e-9:
            tip_y = n.y + (flecha if n.cy > 0 else -flecha)
            dibujar_flecha(n.x, n.y, n.x, tip_y, CARGA)
            texto(
                f"Fy = {_fmt(n.cy)} kN", CARGA,
                n.x,
                tip_y + (0.03 * span if n.cy > 0 else -0.03 * span),
                ha="center",
                va="bottom" if n.cy > 0 else "top",
            )

    # Reacciones
    for n in cercha.nodos:
        lado_n = -1 if n.x <= cx0 else 1
        for eje in ("x", "y"):
            clave = f"{n.id}{eje}"
            if clave not in resultado.R:
                continue
            valor = float(resultado.R[clave])
            if abs(valor) <= 1e-9:
                ax.text(
                    n.x + lado_n * 0.03 * span,
                    n.y + (0.0 if eje == "x" else 0.025 * span),
                    f"R{n.id}{eje} = 0",
                    color=MUTED,
                    fontsize=7,
                    ha="right" if lado_n < 0 else "left",
                    va="center",
                    zorder=9,
                )
                continue
            if eje == "x":
                tip_x = n.x + (flecha if valor > 0 else -flecha)
                dibujar_flecha(n.x, n.y, tip_x, n.y, REACCION)
                texto(
                    f"R{n.id}x = {_fmt(valor)} kN", REACCION,
                    tip_x,
                    n.y + (0.03 * span if n.y <= cy0 else -0.03 * span),
                    ha="center",
                    va="bottom" if n.y <= cy0 else "top",
                )
            else:
                tip_y = n.y + (flecha if valor > 0 else -flecha)
                dibujar_flecha(n.x, n.y, n.x, tip_y, REACCION)
                texto(
                    f"R{n.id}y = {_fmt(valor)} kN", REACCION,
                    n.x + lado_n * 0.03 * span,
                    tip_y,
                    ha="right" if lado_n < 0 else "left",
                    va="center",
                )

    # Leyenda
    handles = [
        Line2D([0], [0], color=TENSION, lw=3.5, label="Tracción (+)"),
        Line2D([0], [0], color=COMPRESION, lw=3.5, label="Compresión (−)"),
        Line2D([0], [0], color=CERO, lw=3.5, label="Cero (0)"),
        Line2D([0], [0], color=CARGA, lw=2, marker=">", markersize=6, label="Carga nodal"),
        Line2D([0], [0], color=REACCION, lw=2, marker="^", markersize=6, label="Reacción"),
        Line2D([0], [0], color=APOYO, lw=0, marker="^", markersize=7, label="Apoyo fijo"),
        Line2D([0], [0], color=APOYO, lw=0, marker="o", markersize=6,
               markerfacecolor=BG, label="Rodillo"),
    ]
    leg = ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        ncol=4,
        frameon=False,
        fontsize=7,
    )
    for t in leg.get_texts():
        t.set_color(TEXT)

    fig.subplots_adjust(left=0.07, right=0.98, top=0.92, bottom=0.18)
    return fig


def render() -> None:
    st.markdown("## ENTREGA 2 — CERCHA GENÉRICA")

    with st.container(border=True):
        card_title("📁", "Cargar archivo de entrada")
        col_upload, col_ejemplo1, col_ejemplo2, col_ejemplo3 = st.columns([2.4, 1, 1, 1], gap="medium")
        with col_upload:
            archivo = st.file_uploader(
                "Archivo cercha.txt",
                type=["txt"],
                key="cercha_uploader_smath",
                label_visibility="collapsed",
            )
        with col_ejemplo1:
            st.download_button(
                "⬇️ cercha.txt",
                data=(DATOS / "cercha.txt").read_text(encoding="utf-8"),
                file_name="cercha.txt",
                mime="text/plain",
                width="stretch",
                key="cercha_smath_download",
            )
        with col_ejemplo2:
            st.download_button(
                "⬇️ cruzada",
                data=(DATOS / "cercha_cruzada.txt").read_text(encoding="utf-8"),
                file_name="cercha_cruzada.txt",
                mime="text/plain",
                width="stretch",
                key="cercha_smath_cruzada_download",
            )
        with col_ejemplo3:
            st.download_button(
                "⬇️ hiperestática",
                data=(DATOS / "cercha_hiperestatica.txt").read_text(encoding="utf-8"),
                file_name="cercha_hiperestatica.txt",
                mime="text/plain",
                width="stretch",
                key="cercha_smath_hiperestatica_download",
            )

    if archivo is None:
        st.info("Sube un archivo `cercha.txt` compatible para comenzar.")
        return

    try:
        texto = archivo.getvalue().decode("utf-8-sig")
        cercha = parse_cercha_txt(texto)
    except UnicodeDecodeError:
        error_card("Codificación inválida", "El archivo no está codificado en UTF-8.")
        return
    except ValueError as exc:
        error_card("Contrato de datos inválido", str(exc))
        return

    # 1. DATOS DE ENTRADA
    st.markdown("### 1. DATOS DE ENTRADA DE LA CERCHA")
    st.markdown(
        'Matriz **"nodos"** (j × 7): '
        '`[ Nodo | X | Y | Fx | Fy | Apoyo_X (1/0) | Apoyo_Y (1/0) ]`'
    )
    st.dataframe(_tabla_nodos(cercha), width="stretch", hide_index=True)
    st.markdown(
        'Matriz **"barras"** (m × 3): '
        '`[ Barra | Nodo_Inicial | Nodo_Final ]`'
    )
    st.dataframe(_tabla_barras_entrada(cercha), width="stretch", hide_index=True)

    resultado = None
    estado = estado_texto(cercha)
    mensaje_no_calculado = MENSAJE_NO_ISO
    if cercha.gh == 0:
        try:
            resultado = resolver_estatica(cercha)
        except ValueError:
            resultado = None
            estado = ESTADO_IMPROPIO
            mensaje_no_calculado = MENSAJE_INESTABLE

    # 2. DIAGNÓSTICO
    st.markdown("### 2. DIAGNÓSTICO DE ISOSTATICIDAD")
    st.dataframe(
        pd.DataFrame([
            {"Parámetro": "j", "Valor": str(cercha.j)},
            {"Parámetro": "m", "Valor": str(cercha.m)},
            {"Parámetro": "r", "Valor": str(cercha.r)},
            {"Parámetro": "GH", "Valor": str(cercha.gh)},
            {"Parámetro": "Estado", "Valor": estado},
        ]),
        width="stretch",
        hide_index=True,
    )

    if cercha.gh > 0:
        st.warning(estado)
    elif cercha.gh < 0:
        st.warning(estado)
    elif resultado is None:
        st.error(estado)

    # 3. RESULTADOS
    st.markdown("### 3. RESULTADOS ESTRUCTURALES")
    if resultado is not None:
        st.markdown("**Esfuerzos Internos en Barras:**")
        st.dataframe(_tabla_barras_resultado(cercha, resultado),
                     width="stretch", hide_index=True)
        st.markdown("**Reacciones en Apoyos:**")
        st.dataframe(_tabla_reacciones(cercha, resultado),
                     width="stretch", hide_index=True)
    else:
        st.markdown("**Esfuerzos Internos en Barras:**")
        st.info(mensaje_no_calculado)
        st.markdown("**Reacciones en Apoyos:**")
        st.info(mensaje_no_calculado)

    # 4. GRÁFICO (solo si es isostática y se resolvió)
    if resultado is not None:
        st.markdown("### 4. GRÁFICO DE LA CERCHA")
        fig = _grafico_matplotlib(cercha, resultado)
        st.pyplot(fig, width="stretch")
        plt.close(fig)
