"""Módulo 1: reacciones en vigas simplemente apoyadas.

Contrato: viga.txt con cabecera exacta y filas LUZ / PUNTUAL / DISTRIBUIDA.
Convención: X hacia la derecha, Y hacia arriba, momentos antihorarios positivos.
El signo de las cargas se respeta tal como llega en el archivo.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HEADER = "TIPO MAGNITUD_kN X_INICIO_m X_FIN_m"
EPS_TOL = 1.0e-6


@dataclass
class ResultadoViga:
    L: float
    CP: np.ndarray
    CD: np.ndarray
    R_A: float
    R_B: float
    K_eq: np.ndarray
    F_cargas: np.ndarray
    res_Fy: float
    res_M: float
    sum_Fx: float
    sum_Fy: float
    sum_MA: float
    sum_MB: float

    @property
    def cumple_equilibrio(self) -> bool:
        return (
            abs(self.sum_Fx) <= EPS_TOL
            and abs(self.sum_Fy) <= EPS_TOL
            and abs(self.sum_MA) <= EPS_TOL
            and abs(self.sum_MB) <= EPS_TOL
        )


def parse_viga_txt(file_content: str):
    """Lee y valida viga.txt. Devuelve (L, CP, CD)."""
    text = file_content.lstrip("\ufeff")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError("El archivo está vacío.")

    if " ".join(lines[0].split()) != HEADER:
        raise ValueError(
            "Cabecera inválida. Se esperaba exactamente: " + HEADER
        )

    L = None
    CP = []
    CD = []

    for idx, line in enumerate(lines[1:], start=2):
        tokens = line.split()
        if len(tokens) != 4:
            raise ValueError(
                f"Fila {idx} inválida: se requieren 4 columnas exactas."
            )

        tipo = tokens[0].upper()
        try:
            valor = float(tokens[1])
            x_ini = float(tokens[2])
            x_fin = float(tokens[3])
        except ValueError:
            raise ValueError(
                f"Fila {idx}: los campos numéricos contienen caracteres no válidos."
            ) from None

        if not all(np.isfinite(v) for v in (valor, x_ini, x_fin)):
            raise ValueError(f"Fila {idx}: no se permiten valores NaN o infinitos.")

        if tipo == "LUZ":
            if L is not None:
                raise ValueError("Regla de parada: múltiples filas LUZ.")
            if valor <= 0.0:
                raise ValueError(
                    f"Regla de parada 1: LUZ = {valor} m debe ser mayor que cero."
                )
            L = valor

        elif tipo == "PUNTUAL":
            if abs(x_ini - x_fin) > 1.0e-5:
                raise ValueError(
                    f"Regla de parada 2: carga puntual con X_INICIO = {x_ini} "
                    f"distinto de X_FIN = {x_fin}."
                )
            CP.append([valor, x_ini])

        elif tipo == "DISTRIBUIDA":
            if x_ini >= x_fin:
                raise ValueError(
                    f"Regla de parada 4: intervalo nulo o invertido "
                    f"({x_ini} >= {x_fin})."
                )
            CD.append([valor, x_ini, x_fin])

        else:
            raise ValueError(f"Fila {idx}: tipo de carga desconocido '{tipo}'.")

    if L is None:
        raise ValueError("Regla de parada 6: el archivo no contiene el registro LUZ.")

    for valor, x in CP:
        if x < 0.0 or x > L:
            raise ValueError(
                f"Regla de parada 3: carga puntual en x = {x} m fuera de [0, {L}]."
            )

    for valor, x_ini, x_fin in CD:
        if x_ini < 0.0 or x_fin > L:
            raise ValueError(
                f"Regla de parada 5: tramo [{x_ini}, {x_fin}] m fuera de [0, {L}]."
            )

    CP_arr = np.array(CP, dtype=float) if CP else np.empty((0, 2), dtype=float)
    CD_arr = np.array(CD, dtype=float) if CD else np.empty((0, 3), dtype=float)
    return L, CP_arr, CD_arr


def resolver_viga(L: float, CP: np.ndarray, CD: np.ndarray) -> ResultadoViga:
    """Ensambla [K_eq][R] = [F_cargas] y audita el equilibrio completo."""
    F_p = float(np.sum(CP[:, 0])) if CP.size else 0.0
    M_p_A = float(np.sum(CP[:, 0] * CP[:, 1])) if CP.size else 0.0

    F_d = 0.0
    M_d_A = 0.0
    if CD.size:
        for q, xi, xf in CD:
            fuerza = q * (xf - xi)
            x_cen = (xi + xf) / 2.0
            F_d += fuerza
            M_d_A += fuerza * x_cen

    F_ext = F_p + F_d
    M_ext_A = M_p_A + M_d_A

    K_eq = np.array([[1.0, 1.0], [0.0, L]], dtype=float)
    F_cargas = np.array([[-F_ext], [-M_ext_A]], dtype=float)
    R = np.linalg.solve(K_eq, F_cargas)
    R_A = float(R[0, 0])
    R_B = float(R[1, 0])

    residuo = K_eq @ R - F_cargas

    # Auditoría independiente con las cargas originales.
    sum_Fx = 0.0  # No hay cargas horizontales en el contrato.
    sum_Fy = R_A + R_B + F_ext
    sum_MA = R_B * L + M_ext_A
    sum_MB = -R_A * L
    if CP.size:
        sum_MB += float(np.sum(CP[:, 0] * (CP[:, 1] - L)))
    if CD.size:
        for q, xi, xf in CD:
            fuerza = q * (xf - xi)
            x_cen = (xi + xf) / 2.0
            sum_MB += fuerza * (x_cen - L)

    return ResultadoViga(
        L=float(L),
        CP=CP,
        CD=CD,
        R_A=R_A,
        R_B=R_B,
        K_eq=K_eq,
        F_cargas=F_cargas,
        res_Fy=float(residuo[0, 0]),
        res_M=float(residuo[1, 0]),
        sum_Fx=float(sum_Fx),
        sum_Fy=float(sum_Fy),
        sum_MA=float(sum_MA),
        sum_MB=float(sum_MB),
    )


def cargar_patron_oro(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def comparar_patron_oro(
    resultado: ResultadoViga, patron: dict
) -> dict | None:
    """Compara solo si el caso cargado coincide con el caso oficial registrado."""
    if not np.isclose(resultado.L, patron["L"], atol=1e-9):
        return None

    cp_oro = np.array(patron["cargas_puntuales"], dtype=float).reshape(-1, 2)
    cd_oro = np.array(patron["cargas_distribuidas"], dtype=float).reshape(-1, 3)
    if resultado.CP.shape != cp_oro.shape or resultado.CD.shape != cd_oro.shape:
        return None
    if resultado.CP.size and not np.allclose(resultado.CP, cp_oro, atol=1e-9):
        return None
    if resultado.CD.size and not np.allclose(resultado.CD, cd_oro, atol=1e-9):
        return None

    RA_oro = float(patron["R_A"])
    RB_oro = float(patron["R_B"])
    error_RA = abs(resultado.R_A - RA_oro) / max(abs(RA_oro), 1e-12) * 100.0
    error_RB = abs(resultado.R_B - RB_oro) / max(abs(RB_oro), 1e-12) * 100.0
    tolerancia = float(patron.get("tolerancia_pct", 0.01))
    return {
        "R_A_oro": RA_oro,
        "R_B_oro": RB_oro,
        "error_RA_pct": error_RA,
        "error_RB_pct": error_RB,
        "tolerancia_pct": tolerancia,
        "coincide": error_RA <= tolerancia and error_RB <= tolerancia,
    }


def render_dcl(
    L: float,
    CP: np.ndarray,
    CD: np.ndarray,
    R_A: float,
    R_B: float,
):
    """Diagrama de cuerpo libre con flechas según el signo real."""
    fig, ax = plt.subplots(figsize=(10.5, 3.4), dpi=150)
    fig.patch.set_facecolor("#0b1120")
    ax.set_facecolor("#0b1120")

    ax.plot([0, L], [0, 0], color="#f8fafc", linewidth=6, solid_capstyle="round")

    ax.plot(0, -0.18, "^", markersize=15, color="#3b82f6")
    ax.plot(L, -0.18, "^", markersize=15, color="#3b82f6")
    ax.text(0, -0.42, "A", ha="center", va="top", color="#93c5fd", fontsize=10, fontweight="bold")
    ax.text(L, -0.42, "B", ha="center", va="top", color="#93c5fd", fontsize=10, fontweight="bold")

    def flecha(x, desde, hasta, color):
        ax.annotate(
            "",
            xy=(x, hasta),
            xytext=(x, desde),
            arrowprops=dict(facecolor=color, edgecolor=color, width=2.5, headwidth=10),
        )

    for x, R, etiqueta in ((0.0, R_A, "R_A"), (L, R_B, "R_B")):
        if R >= 0:
            flecha(x, -0.95, 0.0, "#10b981")
            ax.text(
                x, -1.22, f"{etiqueta} = {R:,.2f} kN",
                ha="center", va="top", color="#10b981", fontweight="bold", fontsize=10,
            )
        else:
            flecha(x, 0.95, 0.0, "#10b981")
            ax.text(
                x, 1.12, f"{etiqueta} = {R:,.2f} kN",
                ha="center", va="bottom", color="#10b981", fontweight="bold", fontsize=10,
            )

    if CP.size:
        for P, x in CP:
            if P < 0:
                flecha(x, 0.85, 0.0, "#ef4444")
                ax.text(
                    x, 0.98, f"{P:.2f} kN",
                    ha="center", va="bottom", color="#ef4444", fontweight="bold", fontsize=9,
                )
            else:
                flecha(x, -0.85, 0.0, "#ef4444")
                ax.text(
                    x, -0.98, f"+{P:.2f} kN",
                    ha="center", va="top", color="#ef4444", fontweight="bold", fontsize=9,
                )

    if CD.size:
        for q, xi, xf in CD:
            alto = 0.5 if q < 0 else -0.5
            ax.fill_between([xi, xf], 0, alto, color="#f59e0b", alpha=0.22, hatch="//")
            ax.plot([xi, xf], [alto, alto], color="#d97706", linestyle="--", linewidth=1.4)
            for x in np.linspace(xi, xf, 5):
                if q < 0:
                    flecha(x, alto, 0.0, "#d97706")
                else:
                    flecha(x, alto, 0.0, "#d97706")
            etiqueta_y = alto + (0.10 if q < 0 else -0.10)
            ax.text(
                (xi + xf) / 2.0,
                etiqueta_y,
                f"q = {q:.2f} kN/m",
                ha="center",
                va="bottom" if q < 0 else "top",
                color="#d97706",
                fontweight="bold",
                fontsize=9,
            )

    ax.set_xlim(-1.0, L + 1.0)
    ax.set_ylim(-1.65, 1.55)
    ax.axis("off")
    plt.tight_layout(pad=0.8)
    return fig
