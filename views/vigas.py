"""Vista Streamlit de Fase 1: vigas simplemente apoyadas."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from core.vigas import (
    EPS_TOL,
    cargar_patron_oro,
    comparar_patron_oro,
    parse_viga_txt,
    render_dcl,
    resolver_viga,
)
from ui import badge, card_title, error_card, hero, metric_grid

BASE_DIR = Path(__file__).resolve().parents[1]
DATOS = BASE_DIR / "datos"


def render() -> None:
    hero(
        kicker="Fase 1 · Módulo 1",
        titulo="Reacciones en",
        acento="Vigas",
        descripcion=(
            "Equilibrio estático resuelto con la formulación matricial "
            "[K_eq]·[R] = [F_cargas]. Cargas puntuales, distribuidas y combinadas "
            "con el signo declarado en el archivo."
        ),
        formula="[K_eq] · [R] = [F_cargas]   →   R = K_eq⁻¹ · F_cargas",
    )

    with st.container(border=True):
        card_title("📁", "Cargar archivo de entrada")
        col_upload, col_ejemplo1, col_ejemplo2 = st.columns([3, 1, 1], gap="medium")
        with col_upload:
            archivo = st.file_uploader(
                "Archivo viga.txt",
                type=["txt"],
                key="viga_uploader",
                label_visibility="collapsed",
                help="Contrato: TIPO MAGNITUD_kN X_INICIO_m X_FIN_m",
            )
        with col_ejemplo1:
            st.download_button(
                "⬇️ viga.txt",
                data=(DATOS / "viga.txt").read_text(encoding="utf-8"),
                file_name="viga.txt",
                mime="text/plain",
                width="stretch",
                key="viga_download",
            )
        with col_ejemplo2:
            st.download_button(
                "⬇️ carga arriba",
                data=(DATOS / "viga_carga_arriba.txt").read_text(encoding="utf-8"),
                file_name="viga_carga_arriba.txt",
                mime="text/plain",
                width="stretch",
                key="viga_arriba_download",
            )

    if archivo is None:
        st.info("Sube un archivo `viga.txt` compatible para comenzar el análisis.")
        return

    try:
        texto = archivo.getvalue().decode("utf-8-sig")
        L, CP, CD = parse_viga_txt(texto)
    except UnicodeDecodeError:
        error_card("Codificación inválida", "El archivo no está codificado en UTF-8.")
        return
    except ValueError as exc:
        error_card("Contrato de datos inválido", str(exc))
        return

    resultado = resolver_viga(L, CP, CD)

    patron = cargar_patron_oro(DATOS / "patron_oro_viga.json")
    comparacion = comparar_patron_oro(resultado, patron)

    # ----- MÉTRICAS -----
    carga_total = float(sum(P for P, _ in CP))
    carga_total += sum(q * (xf - xi) for q, xi, xf in CD)
    metric_grid(
        [
            ("Longitud L", f"{resultado.L:.2f} <small>m</small>", None),
            ("Reacción R_A", f"{resultado.R_A:,.2f} <small>kN</small>", "#34d399"),
            ("Reacción R_B", f"{resultado.R_B:,.2f} <small>kN</small>", "#34d399"),
            ("Carga total", f"{carga_total:,.2f} <small>kN</small>", "#f87171"),
        ]
    )

    col_izq, col_der = st.columns([1, 1.15], gap="large")

    with col_izq:
        with st.container(border=True):
            card_title("📋", "Datos de entrada parseados")
            filas = [
                {
                    "Entidad": "LUZ",
                    "Magnitud": f"{L:.4f}",
                    "x_ini (m)": "0.0000",
                    "x_fin (m)": "0.0000",
                    "Detalle": f"L = {L:.4f} m",
                }
            ]
            for P, x in CP:
                filas.append({
                    "Entidad": "PUNTUAL",
                    "Magnitud": f"{P:.2f}",
                    "x_ini (m)": f"{x:.2f}",
                    "x_fin (m)": f"{x:.2f}",
                    "Detalle": f"P = {P:.2f} kN en x = {x:.2f} m",
                })
            for q, xi, xf in CD:
                filas.append({
                    "Entidad": "DISTRIBUIDA",
                    "Magnitud": f"{q:.2f}",
                    "x_ini (m)": f"{xi:.2f}",
                    "x_fin (m)": f"{xf:.2f}",
                    "Detalle": f"q = {q:.2f} kN/m en [{xi:.2f}, {xf:.2f}] m",
                })
            st.dataframe(pd.DataFrame(filas), width="stretch", hide_index=True)

        with st.container(border=True):
            card_title("⚖️", "Reacciones de apoyo")
            st.markdown(
                f"""
                <div style="font-size:0.9rem;color:#cbd5e1;line-height:1.8;">
                    <b>R_A</b> = <span style="color:#34d399;font-weight:800;">{resultado.R_A:,.4f} kN</span><br>
                    <b>R_B</b> = <span style="color:#34d399;font-weight:800;">{resultado.R_B:,.4f} kN</span><br>
                    <span style="color:#64748b;font-size:0.8rem;">Convención: positivo hacia arriba.</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with col_der:
        with st.container(border=True):
            card_title("🔍", "Auditoría de equilibrio")
            if resultado.cumple_equilibrio:
                st.markdown(badge("Equilibrio comprobado", "ok"), unsafe_allow_html=True)
            else:
                st.markdown(badge("No demostrable", "ko"), unsafe_allow_html=True)

            st.markdown(
                f"""
                <div style="font-size:0.88rem;color:#cbd5e1;line-height:1.8;margin-top:0.8rem;">
                    |ΣF<sub>x</sub>| = {abs(resultado.sum_Fx):.2e} kN<br>
                    |ΣF<sub>y</sub>| = {abs(resultado.sum_Fy):.2e} kN<br>
                    |ΣM<sub>A</sub>| = {abs(resultado.sum_MA):.2e} kN·m<br>
                    |ΣM<sub>B</sub>| = {abs(resultado.sum_MB):.2e} kN·m<br>
                    <span style="color:#64748b;font-size:0.78rem;">Tolerancia: {EPS_TOL:.0e} kN / kN·m.</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if comparacion is not None:
                st.divider()
                if comparacion["coincide"]:
                    st.markdown(badge("Patrón oro SMath válido", "ok"), unsafe_allow_html=True)
                else:
                    st.markdown(badge("Diferencia contra SMath", "warn"), unsafe_allow_html=True)
                st.dataframe(
                    pd.DataFrame([
                        {"Parámetro": "R_A", "SMath (kN)": comparacion["R_A_oro"],
                         "Python (kN)": resultado.R_A, "Error (%)": comparacion["error_RA_pct"]},
                        {"Parámetro": "R_B", "SMath (kN)": comparacion["R_B_oro"],
                         "Python (kN)": resultado.R_B, "Error (%)": comparacion["error_RB_pct"]},
                    ]),
                    width="stretch",
                    hide_index=True,
                )
            else:
                st.caption(
                    "El patrón oro registrado aplica solo al caso oficial. "
                    "Para este archivo, la verdad es la auditoría de equilibrio."
                )

        with st.container(border=True):
            card_title("📐", "Diagrama de cuerpo libre")
            fig = render_dcl(resultado.L, resultado.CP, resultado.CD, resultado.R_A, resultado.R_B)
            st.pyplot(fig, width="stretch")
            import matplotlib.pyplot as plt
            plt.close(fig)

    with st.expander("🔧 Ensamblaje matricial y residuo"):
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.markdown("**Matriz `K_eq`**")
            st.dataframe(pd.DataFrame(resultado.K_eq, columns=["R_A", "R_B"]),
                         width="stretch")
        with c2:
            st.markdown("**Vector `F_cargas` (kN, kN·m)**")
            st.dataframe(pd.DataFrame(resultado.F_cargas, columns=["Valor"]),
                         width="stretch")
        st.markdown("**Residuo `K_eq·R − F_cargas`**")
        st.code(f"[{resultado.res_Fy:.6e}, {resultado.res_M:.6e}]")

    with st.expander("📄 Archivo fuente"):
        st.code(texto, language="text")

    with st.expander("🧭 Consideraciones de ingeniería"):
        st.markdown(
            """
            - La viga se modela como simplemente apoyada en `x = 0` y `x = L`.
            - No se incluyen cargas horizontales; por eso `ΣF_x = 0` se satisface con `R_Ax = 0`.
            - El signo de `MAGNITUD_kN` se respeta: negativo = hacia abajo, positivo = hacia arriba.
            - La herramienta verifica equilibrio; **no** dimensiona la sección ni calcula esfuerzos internos.
            - Para otro archivo, el patrón de verdad es la auditoría de equilibrio y la comprobación manual.
            """
        )
