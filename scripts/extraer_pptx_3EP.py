#!/usr/bin/env python3
"""
extraer_pptx_3EP.py — fichas de 3º EP (tipo B: texto de contexto, transferencias, definición,
sinónimos/antónimos, frases). Un power por palabra, con la misma estructura que 4º-6º EP.

Fuentes:
  · 2.º trimestre (U11-U16): .pptx directamente en «3º EP…/Segundo Trimestre/Unidad N/U<N> Palabra.pptx»
  · 1.er trimestre (U1-U10): en Drive son Google Slides (.gslides); hay que exportarlos a .pptx
    y dejarlos en la carpeta indicada con --pptx-t1 (nombre «U<N> Palabra.pptx»).

Uso:  python extraer_pptx_3EP.py [--salida CARPETA] [--pptx-t1 CARPETA]
"""
import argparse
import json
import re
import sys
from pathlib import Path

from pptx import Presentation

import extraer_pptx as base
import extraer_pptx_B as B

CODIGO, NOMBRE = "3EP", "3º Primaria"
RAIZ = base.PROGRAMA / "3º EP UNIDADES VOCABULARIO Y LECTURA"


def listar_t2():
    out = []
    for uni in sorted((RAIZ / "Segundo Trimestre").iterdir(), key=lambda p: (len(p.name), p.name)):
        m = re.match(r"Unidad (\d+)", uni.name)
        if not (uni.is_dir() and m):
            continue
        for f in sorted(uni.glob("*.pptx")):
            if "inferencias" in f.name.lower():
                continue
            out.append((f"U{m.group(1)}", f))
    return out


def listar_dir(carpeta):
    out = []
    for f in sorted(Path(carpeta).glob("U*.pptx")):
        m = re.match(r"U(\d+)\s+(.+)\.pptx$", f.name)
        if m and "inferencias" not in f.name.lower():
            out.append((f"U{m.group(1)}", f))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida")
    ap.add_argument("--pptx-t1", help="carpeta con los pptx exportados del 1.er trimestre")
    args = ap.parse_args()
    salida = Path(args.salida) if args.salida else base.BASE
    origenes = listar_t2() + (listar_dir(args.pptx_t1) if args.pptx_t1 else [])
    origenes.sort(key=lambda x: (int(x[0][1:]), x[1].name))

    fichas, incid = [], []
    for unidad, f in origenes:
        palabra = re.match(r"U\d+\s+(.+)\.pptx$", f.name).group(1).strip()
        B.palabras_del_nombre = lambda nombre, p=palabra: [p]      # una palabra por power
        try:
            fs, av = B.extraer(f, CODIGO, unidad, NOMBRE, salida / "assets" / "img" / CODIGO)
        except Exception as e:
            incid.append(f"{f.name}: ERROR {e}")
            continue
        fichas.extend(fs)
        print(f"  {unidad} {', '.join(x['palabra'] for x in fs)}")
        incid.extend(f"{unidad} · {a}" for a in av)
    (salida / "datos").mkdir(parents=True, exist_ok=True)
    with open(salida / "datos" / f"{CODIGO}.json", "w", encoding="utf-8") as fh:
        json.dump(fichas, fh, ensure_ascii=False, indent=1)
    print(f"{CODIGO}: {len(fichas)} fichas")
    if incid:
        print("\nINCIDENCIAS:")
        for a in incid:
            print(" -", a)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
