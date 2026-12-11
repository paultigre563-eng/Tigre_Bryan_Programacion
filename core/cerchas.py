"""Módulo 2: análisis matricial de cerchas planas isostáticas.

Contrato: cercha.txt con etiquetas *NUDOS y *BARRAS.
Método: rigidez directa, 2 grados de libertad por nudo.
Convención: X derecha, Y arriba, momentos antihorarios positivos.
Fuerza interna positiva = tracción; negativa = compresión.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
from math import atan2, degrees

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

EPS_TOL = 1.0e-6
COND_MAX = 1.0e12
EA_DEFECTO = 200_000.0

MENSAJE_HIPERESTATICA = "Hiperestática, no se resuelve en este programa."
MENSAJE_MECANISMO = "Mecanismo, no se resuelve en este programa."
MENSAJE_MECANISMO_GEOMETRICO = (
    "Mecanismo geométrico: GH = 0 pero la matriz Kff es singular o mal condicionada."
)


@dataclass(frozen=True)
class Nodo:
    id: int
    x: float
    y: float
    cx: float
    cy: float
    apoyo_x: int
    apoyo_y: int


@dataclass(frozen=True)
class Barra:
    id: int
    n1: int
    n2: int


@dataclass
class Cercha:
    nodos: list[Nodo]
    barras: list[Barra]
    texto: str = ""

    def nodo(self, nodo_id: int) -> Nodo:
        for nodo in self.nodos:
            if nodo.id == nodo_id:
                return nodo
        raise KeyError(nodo_id)

    @property
    def j(self) -> int:
        return len(self.nodos)

    @property
    def m(self) -> int:
        return len(self.barras)

    @property
    def r(self) -> int:
        return sum(n.apoyo_x + n.apoyo_y for n in self.nodos)

    @property
    def gh(self) -> int:
        return self.m + self.r - 2 * self.j

    @property
    def estado(self) -> str:
        if self.gh > 0:
            return "HIPERESTÁTICA"
        if self.gh < 0:
            return "MECANISMO"
        return "ISOSTÁTICA"

    @property
    def es_isostatica(self) -> bool:
        return self.gh == 0


@dataclass
class ResultadoCercha:
    cercha: Cercha
    EA: float
    K: np.ndarray
    F: np.ndarray
    d: np.ndarray
    R: np.ndarray
    N: np.ndarray
    longitudes: np.ndarray
    cosenos: np.ndarray
    senos: np.ndarray
    B: np.ndarray
    fijos: list[int]
    libres: list[int]
    rango_kff: int
    condicion_kff: float
    sum_Fx: float
    sum_Fy: float
    sum_M: float
    residuos_nodos: np.ndarray
    max_residuo: float

    @property
    def cumple_equilibrio(self) -> bool:
        return (
            abs(self.sum_Fx) <= EPS_TOL
            and abs(self.sum_Fy) <= EPS_TOL
            and abs(self.sum_M) <= EPS_TOL
            and self.max_residuo <= EPS_TOL
        )

    @property
    def reacciones(self) -> dict[str, float]:
        valores = {}
        for pos, dof in enumerate(self.fijos):
            nodo = self.cercha.nodos[dof // 2]
            direccion = "x" if dof % 2 == 0 else "y"
            valores[f"{nodo.id}{direccion}"] = float(self.R[pos])
        return valores

    @property
    def fuerzas(self) -> dict[str, float]:
        return {
            str(barra.id): float(valor)
            for barra, valor in zip(self.cercha.barras, self.N)
        }

    @property
    def desplazamientos(self) -> dict[str, float]:
        valores = {}
        for i, nodo in enumerate(self.cercha.nodos):
            valores[f"{nodo.id}x"] = float(self.d[2 * i])
            valores[f"{nodo.id}y"] = float(self.d[2 * i + 1])
        return valores


def _entero(token: str, etiqueta: str, fila: int) -> int:
    try:
        return int(token)
    except ValueError:
        raise ValueError(f"Fila {fila}: {etiqueta} debe ser un entero ('{token}').") from None


def _real(token: str, etiqueta: str, fila: int) -> float:
    try:
        valor = float(token)
    except ValueError:
        raise ValueError(f"Fila {fila}: {etiqueta} no es numérico ('{token}').") from None
    if not np.isfinite(valor):
        raise ValueError(f"Fila {fila}: {etiqueta} no puede ser NaN o infinito.")
    return valor


def parse_cercha_txt(file_content: str) -> Cercha:
    """Lee y valida el contrato cercha.txt."""
    texto = file_content.lstrip("\ufeff")
    lines = [line.strip() for line in texto.splitlines() if line.strip()]
    if not lines:
        raise ValueError("El archivo está vacío.")

    pos_nudos = [i for i, line in enumerate(lines) if line.upper() == "*NUDOS"]
    pos_barras = [i for i, line in enumerate(lines) if line.upper() == "*BARRAS"]
    if len(pos_nudos) != 1 or len(pos_barras) != 1:
        raise ValueError("Se requiere exactamente una etiqueta *NUDOS y una *BARRAS.")
    if pos_nudos[0] > pos_barras[0]:
        raise ValueError("La etiqueta *NUDOS debe aparecer antes de *BARRAS.")

    i_nudos = pos_nudos[0]
    i_barras = pos_barras[0]

    # ----- NUDOS -----
    bloque_nudos = lines[i_nudos + 1 : i_barras]
    if not bloque_nudos:
        raise ValueError("La sección *NUDOS está vacía.")
    header_nudos = bloque_nudos[0].split()
    if header_nudos != ["NUDO", "X_m", "Y_m", "Cx_kN", "Cy_kN", "ApoyoX", "ApoyoY"]:
        raise ValueError(
            "Cabecera de nudos inválida. Se esperaba: "
            "NUDO X_m Y_m Cx_kN Cy_kN ApoyoX ApoyoY"
        )

    nodos: list[Nodo] = []
    ids_nodos: set[int] = set()
    for idx, line in enumerate(bloque_nudos[1:], start=i_nudos + 3):
        tokens = line.split()
        if len(tokens) != 7:
            raise ValueError(f"Fila {idx}: un nudo requiere exactamente 7 columnas.")
        nodo_id = _entero(tokens[0], "NUDO", idx)
        x = _real(tokens[1], "X_m", idx)
        y = _real(tokens[2], "Y_m", idx)
        cx = _real(tokens[3], "Cx_kN", idx)
        cy = _real(tokens[4], "Cy_kN", idx)
        apoyo_x = _entero(tokens[5], "ApoyoX", idx)
        apoyo_y = _entero(tokens[6], "ApoyoY", idx)
        if apoyo_x not in (0, 1) or apoyo_y not in (0, 1):
            raise ValueError(f"Fila {idx}: ApoyoX y ApoyoY solo admiten 0 o 1.")
        if nodo_id in ids_nodos:
            raise ValueError(f"Fila {idx}: nudo duplicado con ID {nodo_id}.")
        ids_nodos.add(nodo_id)
        nodos.append(Nodo(nodo_id, x, y, cx, cy, apoyo_x, apoyo_y))

    if len(nodos) < 3:
        raise ValueError("Una cercha requiere al menos 3 nudos.")
    for i, a in enumerate(nodos):
        for b in nodos[i + 1 :]:
            if abs(a.x - b.x) <= 1.0e-9 and abs(a.y - b.y) <= 1.0e-9:
                raise ValueError(
                    f"Los nudos {a.id} y {b.id} tienen coordenadas coincidentes."
                )

    # ----- BARRAS -----
    bloque_barras = lines[i_barras + 1 :]
    if not bloque_barras:
        raise ValueError("La sección *BARRAS está vacía.")
    header_barras = bloque_barras[0].split()
    if header_barras != ["BARRA", "N1", "N2"]:
        raise ValueError("Cabecera de barras inválida. Se esperaba: BARRA N1 N2")

    barras: list[Barra] = []
    ids_barras: set[int] = set()
    pares: set[tuple[int, int]] = set()
    for idx, line in enumerate(bloque_barras[1:], start=i_barras + 3):
        tokens = line.split()
        if len(tokens) != 3:
            raise ValueError(f"Fila {idx}: una barra requiere exactamente 3 columnas.")
        barra_id = _entero(tokens[0], "BARRA", idx)
        n1 = _entero(tokens[1], "N1", idx)
        n2 = _entero(tokens[2], "N2", idx)
        if barra_id in ids_barras:
            raise ValueError(f"Fila {idx}: barra duplicada con ID {barra_id}.")
        ids_barras.add(barra_id)
        if n1 not in ids_nodos or n2 not in ids_nodos:
            raise ValueError(f"Fila {idx}: N1 o N2 no existe en la tabla de nudos.")
        if n1 == n2:
            raise ValueError(f"Fila {idx}: la barra {barra_id} tiene longitud cero.")
        par = tuple(sorted((n1, n2)))
        if par in pares:
            raise ValueError(f"Fila {idx}: barra duplicada entre nudos {n1} y {n2}.")
        pares.add(par)
        barras.append(Barra(barra_id, n1, n2))

    if len(barras) < 3:
        raise ValueError("Una cercha requiere al menos 3 barras.")

    usados = {b.n1 for b in barras} | {b.n2 for b in barras}
    aislados = sorted(n.id for n in nodos if n.id not in usados)
    if aislados:
        raise ValueError(f"Nudo(s) aislado(s), sin barras: {aislados}.")

    return Cercha(nodos=nodos, barras=barras, texto=texto)


def resolver_cercha(cercha: Cercha, EA: float = EA_DEFECTO) -> ResultadoCercha:
    """Resuelve una cercha con GH = 0 por rigidez directa."""
    if EA <= 0:
        raise ValueError("EA debe ser mayor que cero.")
    if cercha.gh > 0:
        raise ValueError(
            f"{MENSAJE_HIPERESTATICA} GH = +{cercha.gh}."
        )
    if cercha.gh < 0:
        raise ValueError(
            f"{MENSAJE_MECANISMO} GH = {cercha.gh}."
        )

    j = cercha.j
    ndof = 2 * j
    indice = {nodo.id: i for i, nodo in enumerate(cercha.nodos)}
    K = np.zeros((ndof, ndof), dtype=float)
    F = np.zeros(ndof, dtype=float)

    for nodo in cercha.nodos:
        i = indice[nodo.id]
        F[2 * i] += nodo.cx
        F[2 * i + 1] += nodo.cy

    longitudes = []
    cosenos = []
    senos = []
    Bs = []
    for barra in cercha.barras:
        a = cercha.nodo(barra.n1)
        b = cercha.nodo(barra.n2)
        dx, dy = b.x - a.x, b.y - a.y
        L = float(np.hypot(dx, dy))
        c, s = dx / L, dy / L
        B = np.array([-c, -s, c, s], dtype=float)
        k = (EA / L) * np.outer(B, B)
        dofs = [2 * indice[barra.n1], 2 * indice[barra.n1] + 1,
                2 * indice[barra.n2], 2 * indice[barra.n2] + 1]
        for i_local, i_global in enumerate(dofs):
            for j_local, j_global in enumerate(dofs):
                K[i_global, j_global] += k[i_local, j_local]
        longitudes.append(L)
        cosenos.append(c)
        senos.append(s)
        Bs.append(B)

    fijos = []
    for i, nodo in enumerate(cercha.nodos):
        if nodo.apoyo_x:
            fijos.append(2 * i)
        if nodo.apoyo_y:
            fijos.append(2 * i + 1)
    libres = [dof for dof in range(ndof) if dof not in fijos]

    d = np.zeros(ndof, dtype=float)
    if libres:
        Kff = K[np.ix_(libres, libres)]
        Ff = F[libres]
        rango = int(np.linalg.matrix_rank(Kff))
        try:
            condicion = float(np.linalg.cond(Kff))
        except np.linalg.LinAlgError:
            condicion = float("inf")
        if rango < len(libres) or not np.isfinite(condicion) or condicion > COND_MAX:
            raise ValueError(
                f"{MENSAJE_MECANISMO_GEOMETRICO} "
                f"(rango {rango}/{len(libres)}, condición {condicion:.3e})."
            )
        d[libres] = np.linalg.solve(Kff, Ff)
    else:
        rango = 0
        condicion = 0.0

    if fijos:
        Krf = K[np.ix_(fijos, libres)]
        Fr = F[fijos]
        R = Krf @ d[libres] - Fr
    else:
        R = np.empty(0, dtype=float)

    N = []
    for i, barra in enumerate(cercha.barras):
        a = cercha.nodo(barra.n1)
        b = cercha.nodo(barra.n2)
        dofs = [2 * indice[a.id], 2 * indice[a.id] + 1,
                2 * indice[b.id], 2 * indice[b.id] + 1]
        de = d[dofs]
        N.append(float((EA / longitudes[i]) * Bs[i] @ de))
    N = np.array(N, dtype=float)

    # Auditoría independiente: cargas aplicadas + reacciones + fuerzas de barras.
    reacciones_por_dof = {dof: float(valor) for dof, valor in zip(fijos, R)}
    residuos = np.zeros((j, 2), dtype=float)
    for i, nodo in enumerate(cercha.nodos):
        fx, fy = nodo.cx, nodo.cy
        for k, barra in enumerate(cercha.barras):
            if barra.n1 != nodo.id and barra.n2 != nodo.id:
                continue
            c = cosenos[k]
            s = senos[k]
            if barra.n1 == nodo.id:
                fx += N[k] * c
                fy += N[k] * s
            else:
                fx -= N[k] * c
                fy -= N[k] * s
        fx += reacciones_por_dof.get(2 * i, 0.0)
        fy += reacciones_por_dof.get(2 * i + 1, 0.0)
        residuos[i] = (fx, fy)

    sum_Fx = sum(n.cx for n in cercha.nodos)
    sum_Fy = sum(n.cy for n in cercha.nodos)
    sum_M = sum(n.x * n.cy - n.y * n.cx for n in cercha.nodos)
    for i, nodo in enumerate(cercha.nodos):
        rx = reacciones_por_dof.get(2 * i, 0.0)
        ry = reacciones_por_dof.get(2 * i + 1, 0.0)
        sum_Fx += rx
        sum_Fy += ry
        sum_M += nodo.x * ry - nodo.y * rx

    return ResultadoCercha(
        cercha=cercha,
        EA=float(EA),
        K=K,
        F=F,
        d=d,
        R=R,
        N=N,
        longitudes=np.array(longitudes, dtype=float),
        cosenos=np.array(cosenos, dtype=float),
        senos=np.array(senos, dtype=float),
        B=np.array(Bs, dtype=float),
        fijos=fijos,
        libres=libres,
        rango_kff=rango,
        condicion_kff=condicion,
        sum_Fx=float(sum_Fx),
        sum_Fy=float(sum_Fy),
        sum_M=float(sum_M),
        residuos_nodos=residuos,
        max_residuo=float(np.max(np.abs(residuos))) if residuos.size else 0.0,
    )


def cargar_patron_oro(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _misma_topologia(cercha: Cercha, patron: dict) -> bool:
    nodos_oro = np.array(patron["nodos"], dtype=float)
    barras_oro = np.array(patron["barras"], dtype=int)
    if nodos_oro.shape != (cercha.j, 7) or barras_oro.shape != (cercha.m, 3):
        return False
    for fila, nodo in zip(nodos_oro, cercha.nodos):
        if int(fila[0]) != nodo.id:
            return False
        if not np.allclose(fila[1:], [nodo.x, nodo.y, nodo.cx, nodo.cy, nodo.apoyo_x, nodo.apoyo_y], atol=1e-9):
            return False
    for fila, barra in zip(barras_oro, cercha.barras):
        if list(fila) != [barra.id, barra.n1, barra.n2]:
            return False
    return True


def comparar_patron_oro(
    resultado: ResultadoCercha, patron: dict
) -> dict | None:
    """Compara reacciones y fuerzas internas solo para el caso oficial."""
    if not _misma_topologia(resultado.cercha, patron):
        return None

    tolerancia = float(patron.get("tolerancia_pct", 0.01))
    filas = []
    peor_error = 0.0

    for clave, valor_oro in patron["reacciones"].items():
        valor_py = resultado.reacciones.get(clave)
        if valor_py is None:
            return None
        error = abs(valor_py - float(valor_oro)) / max(abs(float(valor_oro)), 1e-12) * 100.0
        if abs(float(valor_oro)) < 1e-12:
            error = abs(valor_py) * 100.0
        peor_error = max(peor_error, error)
        filas.append({
            "parametro": f"R {clave}",
            "tipo": "reacción",
            "smath": float(valor_oro),
            "python": valor_py,
            "error_pct": error,
        })

    for clave, valor_oro in patron["fuerzas"].items():
        valor_py = resultado.fuerzas.get(clave)
        if valor_py is None:
            return None
        error = abs(valor_py - float(valor_oro)) / max(abs(float(valor_oro)), 1e-12) * 100.0
        if abs(float(valor_oro)) < 1e-12:
            error = abs(valor_py) * 100.0
        peor_error = max(peor_error, error)
        filas.append({
            "parametro": f"N barra {clave}",
            "tipo": "fuerza interna",
            "smath": float(valor_oro),
            "python": valor_py,
            "error_pct": error,
        })

    return {
        "filas": filas,
        "peor_error_pct": peor_error,
        "tolerancia_pct": tolerancia,
        "coincide": peor_error <= tolerancia,
    }


def render_cercha(
    cercha: Cercha,
    resultado: ResultadoCercha | None = None,
    titulo: str = "",
):
    """Dibuja la cercha, sus cargas, apoyos y fuerzas internas."""
    fig, ax = plt.subplots(figsize=(9.5, 5.2), dpi=150)
    fig.patch.set_facecolor("#0b1120")
    ax.set_facecolor("#0b1120")

    xs = [n.x for n in cercha.nodos]
    ys = [n.y for n in cercha.nodos]
    margen = max(max(xs) - min(xs), max(ys) - min(ys), 1.0) * 0.18
    ax.set_xlim(min(xs) - margen, max(xs) + margen)
    ax.set_ylim(min(ys) - margen * 1.4, max(ys) + margen * 1.4)

    N = resultado.N if resultado is not None else None
    max_N = float(np.max(np.abs(N))) if N is not None and N.size else 1.0
    max_carga = max(
        [abs(n.cx) + abs(n.cy) for n in cercha.nodos] + [1.0]
    )
    escala_carga = max(max(xs) - min(xs), max(ys) - min(ys), 1.0) * 0.22

    for k, barra in enumerate(cercha.barras):
        a = cercha.nodo(barra.n1)
        b = cercha.nodo(barra.n2)
        if N is None:
            color, ancho = "#64748b", 2.0
            etiqueta = None
        else:
            valor = N[k]
            if abs(valor) <= 1e-9:
                color, ancho, etiqueta = "#64748b", 2.0, "0.00"
            elif valor > 0:
                color = "#38bdf8"
                ancho = 1.8 + 3.2 * abs(valor) / max_N
                etiqueta = f"+{valor:.2f}"
            else:
                color = "#f87171"
                ancho = 1.8 + 3.2 * abs(valor) / max_N
                etiqueta = f"{valor:.2f}"
        ax.plot([a.x, b.x], [a.y, b.y], color=color, linewidth=ancho,
                solid_capstyle="round", zorder=2)
        if etiqueta is not None:
            mx, my = (a.x + b.x) / 2, (a.y + b.y) / 2
            dx, dy = b.x - a.x, b.y - a.y
            norma = max(np.hypot(dx, dy), 1e-9)
            ox, oy = -dy / norma * 0.12, dx / norma * 0.12
            ax.text(mx + ox, my + oy, etiqueta, color=color, fontsize=8,
                    ha="center", va="center", fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.16", fc="#0b1120", ec="none", alpha=0.8))

    for nodo in cercha.nodos:
        ax.plot(nodo.x, nodo.y, "o", markersize=7, color="#f8fafc",
                markeredgecolor="#3b82f6", markeredgewidth=2, zorder=5)
        ax.text(nodo.x, nodo.y + 0.12, f"{nodo.id}", color="#cbd5e1",
                fontsize=9, ha="center", va="bottom", fontweight="bold", zorder=6)

        if nodo.apoyo_x and nodo.apoyo_y:
            ax.plot(nodo.x, nodo.y - 0.22, "^", markersize=13, color="#3b82f6", zorder=4)
            ax.plot([nodo.x - 0.18, nodo.x + 0.18], [nodo.y - 0.34, nodo.y - 0.34],
                    color="#3b82f6", linewidth=2)
        elif nodo.apoyo_y:
            ax.plot(nodo.x, nodo.y - 0.22, "^", markersize=13, color="#60a5fa", zorder=4)
            for dx in (-0.09, 0.09):
                ax.plot(nodo.x + dx, nodo.y - 0.34, "o", markersize=4,
                        color="#93c5fd", zorder=4)
        elif nodo.apoyo_x:
            ax.plot(nodo.x - 0.22, nodo.y, ">", markersize=13, color="#60a5fa", zorder=4)
            for dy in (-0.09, 0.09):
                ax.plot(nodo.x - 0.34, nodo.y + dy, "o", markersize=4,
                        color="#93c5fd", zorder=4)

        if abs(nodo.cx) > 1e-12 or abs(nodo.cy) > 1e-12:
            norma = max(np.hypot(nodo.cx, nodo.cy), 1e-12)
            ux, uy = nodo.cx / norma, nodo.cy / norma
            largo = escala_carga * min(1.0, norma / max_carga)
            ax.annotate(
                "",
                xy=(nodo.x, nodo.y),
                xytext=(nodo.x - ux * largo, nodo.y - uy * largo),
                arrowprops=dict(facecolor="#ef4444", edgecolor="#ef4444",
                                width=2.2, headwidth=9),
                zorder=5,
            )
            ax.text(
                nodo.x - ux * (largo + 0.16),
                nodo.y - uy * (largo + 0.16),
                f"({nodo.cx:.1f}, {nodo.cy:.1f}) kN",
                color="#f87171", fontsize=8, ha="center", va="center",
                fontweight="bold", zorder=6,
            )

    if resultado is not None:
        for dof, valor in zip(resultado.fijos, resultado.R):
            nodo = cercha.nodos[dof // 2]
            if abs(valor) <= 1e-9:
                continue
            dx, dy = (1.0, 0.0) if dof % 2 == 0 else (0.0, 1.0)
            signo = 1.0 if valor >= 0 else -1.0
            largo = escala_carga * 0.85
            ax.annotate(
                "",
                xy=(nodo.x + dx * signo * largo, nodo.y + dy * signo * largo),
                xytext=(nodo.x, nodo.y),
                arrowprops=dict(facecolor="#10b981", edgecolor="#10b981",
                                width=2.2, headwidth=9),
                zorder=4,
            )
            ax.text(
                nodo.x + dx * signo * (largo + 0.16),
                nodo.y + dy * signo * (largo + 0.16),
                f"{valor:.2f} kN",
                color="#34d399", fontsize=8, ha="center", va="center",
                fontweight="bold", zorder=6,
            )

    if N is not None:
        from matplotlib.lines import Line2D
        leyenda = [
            Line2D([0], [0], color="#38bdf8", lw=3, label="Tracción (+)"),
            Line2D([0], [0], color="#f87171", lw=3, label="Compresión (−)"),
            Line2D([0], [0], color="#64748b", lw=2, label="Fuerza nula"),
        ]
        ax.legend(handles=leyenda, loc="upper right", facecolor="#111827",
                  edgecolor="#334155", labelcolor="#e2e8f0", fontsize=8)

    if titulo:
        ax.set_title(titulo, color="#f8fafc", fontsize=11, fontweight="bold", pad=10)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")
    plt.tight_layout(pad=0.8)
    return fig


def tabla_barras(resultado: ResultadoCercha):
    """Devuelve filas listas para pandas/Streamlit."""
    indice = {nodo.id: i for i, nodo in enumerate(resultado.cercha.nodos)}
    filas = []
    for i, barra in enumerate(resultado.cercha.barras):
        valor = float(resultado.N[i])
        if abs(valor) <= 1e-9:
            tipo = "Nula"
        elif valor > 0:
            tipo = "Tracción"
        else:
            tipo = "Compresión"
        dofs = [
            2 * indice[barra.n1], 2 * indice[barra.n1] + 1,
            2 * indice[barra.n2], 2 * indice[barra.n2] + 1,
        ]
        filas.append({
            "Barra": barra.id,
            "N1": barra.n1,
            "N2": barra.n2,
            "L (m)": round(float(resultado.longitudes[i]), 4),
            "Ángulo (°)": round(degrees(atan2(resultado.senos[i], resultado.cosenos[i])), 3),
            "N (kN)": round(valor, 4),
            "Tipo": tipo,
            "ΔL (mm)": round(float(resultado.B[i] @ resultado.d[dofs]) * 1000.0, 6),
        })
    return filas
