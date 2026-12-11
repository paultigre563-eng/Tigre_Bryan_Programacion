"""Solver de cerchas isostáticas por matriz de equilibrio (método del SMath).

A · Sol = Feq
Sol = A⁻¹ · Feq

Sol contiene primero las m fuerzas internas y después las r reacciones.
No usa matriz de rigidez K ni desplazamientos.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from core.cerchas import Cercha, parse_cercha_txt

ESTADO_ISO = "CERCHA ISOSTÁTICA (GH = 0) — Cálculo completado"
ESTADO_HIPER = "CERCHA HIPERESTÁTICA (GH > 0) — No se resuelve en este programa"
ESTADO_MECANISMO = "MECANISMO / HIPOSTÁTICA (GH < 0) — No se resuelve en este programa"
ESTADO_IMPROPIO = "MECANISMO IMPROPIO (det = 0) — Inestabilidad geométrica, no resoluble"

MENSAJE_NO_ISO = "No calculado: La estructura NO es isostática."
MENSAJE_INESTABLE = "No calculado: Configuración geométrica inestable."


@dataclass
class ResultadoEstatica:
    cercha: Cercha
    A: np.ndarray
    Feq: np.ndarray
    Sol: np.ndarray
    N: np.ndarray
    R: dict[str, float]
    det: float
    rango: int


def estado_texto(cercha: Cercha) -> str:
    if cercha.gh > 0:
        return ESTADO_HIPER
    if cercha.gh < 0:
        return ESTADO_MECANISMO
    return ESTADO_ISO


def resolver_estatica(cercha: Cercha) -> ResultadoEstatica:
    """Resuelve una cercha isostática mediante equilibrio nodal."""
    if cercha.gh > 0:
        raise ValueError(ESTADO_HIPER)
    if cercha.gh < 0:
        raise ValueError(ESTADO_MECANISMO)

    j = cercha.j
    m = cercha.m
    r = cercha.r
    neq = 2 * j
    if m + r != neq:
        raise ValueError(MENSAJE_NO_ISO)

    A = np.zeros((neq, m + r), dtype=float)
    Feq = np.zeros(neq, dtype=float)

    indice = {nodo.id: i for i, nodo in enumerate(cercha.nodos)}
    for i, nodo in enumerate(cercha.nodos):
        Feq[2 * i] = -nodo.cx
        Feq[2 * i + 1] = -nodo.cy

    for b, barra in enumerate(cercha.barras):
        a = cercha.nodo(barra.n1)
        z = cercha.nodo(barra.n2)
        dx = z.x - a.x
        dy = z.y - a.y
        L = float(np.hypot(dx, dy))
        cx = dx / L
        cy = dy / L
        i1 = indice[a.id]
        i2 = indice[z.id]
        A[2 * i1, b] = cx
        A[2 * i1 + 1, b] = cy
        A[2 * i2, b] = -cx
        A[2 * i2 + 1, b] = -cy

    col = m
    for i, nodo in enumerate(cercha.nodos):
        if nodo.apoyo_x:
            A[2 * i, col] = 1.0
            col += 1
        if nodo.apoyo_y:
            A[2 * i + 1, col] = 1.0
            col += 1

    rango = int(np.linalg.matrix_rank(A))
    det = float(np.linalg.det(A)) if A.shape[0] == A.shape[1] else 0.0
    if rango < neq or abs(det) <= 1e-12:
        raise ValueError(ESTADO_IMPROPIO)

    Sol = np.linalg.solve(A, Feq)
    N = Sol[:m]
    reacciones = {}
    col = m
    for nodo in cercha.nodos:
        if nodo.apoyo_x:
            reacciones[f"{nodo.id}x"] = float(Sol[col])
            col += 1
        if nodo.apoyo_y:
            reacciones[f"{nodo.id}y"] = float(Sol[col])
            col += 1

    return ResultadoEstatica(
        cercha=cercha,
        A=A,
        Feq=Feq,
        Sol=Sol,
        N=N,
        R=reacciones,
        det=det,
        rango=rango,
    )
