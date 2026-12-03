from __future__ import annotations

import json
import sys
from pathlib import Path

DIGITOS = set(range(1, 10))
CELDAS = tuple((r, c) for r in range(9) for c in range(9))


def construir_unidades():
    filas = [tuple((r, c) for c in range(9)) for r in range(9)]
    columnas = [tuple((r, c) for r in range(9)) for c in range(9)]
    cajas = [tuple((r, c) for r in range(br, br + 3) for c in range(bc, bc + 3))
             for br in (0, 3, 6) for bc in (0, 3, 6)]
    return filas + columnas + cajas


UNIDADES = construir_unidades()
UNIDADES_CELDA = {celda: [u for u in UNIDADES if celda in u] for celda in CELDAS}
VECINOS = {celda: set().union(*(set(u) for u in UNIDADES_CELDA[celda])) - {celda}
           for celda in CELDAS}


class KillerCSP:
    """CSP con restricciones AllDifferent y suma/no repetición en jaulas."""

    def __init__(self, jaulas, pistas=None):
        if not isinstance(jaulas, list) or not jaulas:
            raise ValueError("'jaulas' debe ser una lista de jaulas con suma y celdas.")
        self.jaulas = []
        vistos = set()
        for jaula in jaulas:
            total = jaula.get("suma")
            celdas = tuple(tuple(pos) for pos in jaula.get("celdas", []))
            if not isinstance(total, int) or not 1 <= total <= 45:
                raise ValueError("Cada suma de jaula debe ser un entero entre 1 y 45.")
            if not celdas or any(len(pos) != 2 or not (0 <= pos[0] < 9 and 0 <= pos[1] < 9) for pos in celdas):
                raise ValueError("Cada jaula debe tener celdas válidas, con índices de 0 a 8.")
            if len(set(celdas)) != len(celdas) or vistos.intersection(celdas):
                raise ValueError("Una celda no puede repetirse ni pertenecer a más de una jaula.")
            self.jaulas.append((total, celdas))
            vistos.update(celdas)
        if vistos != set(CELDAS):
            raise ValueError("Cada celda debe pertenecer exactamente a una jaula.")
        if sum(total for total, _ in self.jaulas) != 405:
            raise ValueError("La suma de todas las jaulas debe ser 405 (9 filas con dígitos del 1 al 9).")
        for total, celdas in self.jaulas:
            if len(celdas) > 9 or sum(range(1, len(celdas) + 1)) > total or sum(range(10-len(celdas), 10)) < total:
                raise ValueError(f"La jaula con suma {total} tiene tamaño/suma imposible.")
            alcanzadas = {celdas[0]}
            while True:
                nuevas = alcanzadas | {b for a in alcanzadas for b in VECINOS[a] if b in celdas}
                if nuevas == alcanzadas:
                    break
                alcanzadas = nuevas
            if alcanzadas != set(celdas):
                raise ValueError("Las celdas de cada jaula deben formar un grupo ortogonalmente conectado.")
        self.tuplas = []
        for total, celdas in self.jaulas:
            opciones = self._combinaciones(len(celdas), total)
            if not opciones:
                raise ValueError(f"No hay combinación válida para la jaula de suma {total}.")
            self.tuplas.append((celdas, opciones))
        self.pistas = pistas or [[0] * 9 for _ in range(9)]
        if len(self.pistas) != 9 or any(len(f) != 9 for f in self.pistas):
            raise ValueError("'pistas' debe ser una matriz de 9x9 (0 indica celda vacía).")

    @staticmethod
    def _combinaciones(n, total):
        """Tuplas ordenadas por celda, sin repetición, cuya suma es total."""
        salida = []
        def rec(prefijo, disponibles, faltan):
            if len(prefijo) == n:
                if faltan == 0:
                    salida.append(tuple(prefijo))
                return
            restante = n - len(prefijo) - 1
            for d in sorted(disponibles):
                minimo = sum(sorted(disponibles - {d})[:restante]) if restante else 0
                maximo = sum(sorted(disponibles - {d}, reverse=True)[:restante]) if restante else 0
                if minimo <= faltan - d <= maximo:
                    rec(prefijo + [d], disponibles - {d}, faltan - d)
        rec([], DIGITOS, total)
        return tuple(salida)

    @staticmethod
    def _hay_emparejamiento(celdas, dominios, fija=None):
        """Comprueba si existe un emparejamiento celda-dígito para AllDifferent."""
        emparejados = {}
        if fija:
            celda, valor = fija
            if valor not in dominios[celda]:
                return False
            emparejados[valor] = celda
        orden = sorted((c for c in celdas if not fija or c != fija[0]), key=lambda c: len(dominios[c]))
        def aumentar(celda, vistos):
            for valor in dominios[celda] - vistos:
                vistos.add(valor)
                if valor not in emparejados or (emparejados[valor] != (fija[0] if fija else None)
                                                  and aumentar(emparejados[valor], vistos)):
                    emparejados[valor] = celda
                    return True
            return False
        return all(aumentar(celda, set()) for celda in orden)

    def propagar(self, dominios):
        """Consistencia de dominio: AllDifferent por matching y soporte exacto de jaulas."""
        cambio = True
        while cambio:
            cambio = False
            for unidad in UNIDADES:
                if not self._hay_emparejamiento(unidad, dominios):
                    return False
                for celda in unidad:
                    permitidos = {v for v in dominios[celda]
                                  if self._hay_emparejamiento(unidad, dominios, (celda, v))}
                    if not permitidos:
                        return False
                    if permitidos != dominios[celda]:
                        dominios[celda] = permitidos
                        cambio = True
            for celdas, opciones in self.tuplas:
                compatibles = [t for t in opciones if all(t[i] in dominios[c] for i, c in enumerate(celdas))]
                if not compatibles:
                    return False
                for i, celda in enumerate(celdas):
                    permitidos = {t[i] for t in compatibles}
                    if permitidos != dominios[celda]:
                        dominios[celda] &= permitidos
                        if not dominios[celda]:
                            return False
                        cambio = True
        return True

    def resolver(self):
        dominios = {c: set(DIGITOS) for c in CELDAS}
        for r in range(9):
            for c in range(9):
                v = self.pistas[r][c]
                if v:
                    if v not in DIGITOS:
                        raise ValueError("Las pistas deben ser dígitos entre 1 y 9 o 0.")
                    dominios[(r, c)] = {v}
        if not self.propagar(dominios):
            return None
        return self._buscar(dominios)

    def _buscar(self, dominios):
        if all(len(dominios[c]) == 1 for c in CELDAS):
            return [[next(iter(dominios[(r, c)])) for c in range(9)] for r in range(9)]
        pendientes = [c for c in CELDAS if len(dominios[c]) > 1]
        # MRV del archivo de referencia; el desempate prioriza más vecinos restringidos.
        celda = min(pendientes, key=lambda c: (len(dominios[c]), -sum(len(dominios[n]) > 1 for n in VECINOS[c])))
        for valor in sorted(dominios[celda]):
            siguiente = {c: d.copy() for c, d in dominios.items()}
            siguiente[celda] = {valor}
            if self.propagar(siguiente):
                solucion = self._buscar(siguiente)
                if solucion is not None:
                    return solucion
        return None


def leer_json(ruta):
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    return KillerCSP(datos["jaulas"], datos.get("pistas"))


def imprimir(tablero):
    for i, fila in enumerate(tablero):
        print(" ".join(map(str, fila[:3])), "|", " ".join(map(str, fila[3:6])), "|", " ".join(map(str, fila[6:])))
        if i in (2, 5):
            print("------+-------+------")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python ProgIIIG3-Act05-Nombre1-Nombre2-Nombre3-Solucion.py tablero.json")
        raise SystemExit(2)
    solucion = leer_json(sys.argv[1]).resolver()
    if solucion is None:
        print("El tablero no tiene solución con las restricciones indicadas.")
        raise SystemExit(1)
    imprimir(solucion)