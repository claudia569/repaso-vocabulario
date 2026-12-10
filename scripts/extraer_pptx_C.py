#!/usr/bin/env python3
"""
extraer_pptx_C.py — extrae las fichas de 2º EP (un power por palabra, días 1-3).

Cada power «N dia PALABRA.pptx» (N = 1..3; el día 4 es un texto de tipo y NO es una palabra):
    slide 1  título + texto de contexto (+ imagen)
    slide 2  PALABRA, bocas de los sonidos (fila de imágenes) y sílabas con su imagen
    slide 3  Definición / Sinónimo / Antónimo / «Inventamos una oración» (+ frase)
    slide 4  «Pensamos: ¿por qué?» (preguntas; desde U3; no se pinta)

Salida: datos/2EP.json y assets/img/2EP/*.webp  (ficha tipo "C")

Uso:  python extraer_pptx_C.py [--salida CARPETA]
"""
import argparse
import json
import re
import sys
from pathlib import Path

from pptx import Presentation

import extraer_pptx as base
from fonemas import fonemas as derivar_fonemas

CARPETA = "2º EP UNIDADES VOCABULARIO Y LECTURA"
CODIGO, NOMBRE = "2EP", "2º Primaria"


def slug(p):
    return re.sub(r"[^A-Za-z0-9]+", "", p.upper().translate(str.maketrans("ÁÉÍÓÚÜÑ", "AEIOUUN")))


def cajas(slide):
    # \x0b = salto de línea suave de PowerPoint: se cambia por espacio para no pegar párrafos
    def t(sh):
        return base.limpiar(sh.text_frame.text.replace("\x0b", " ").replace("\n", " "))
    return [(sh, t(sh)) for sh in slide.shapes if sh.has_text_frame and t(sh)]


def tras(t, etiqueta):
    m = re.match(rf"(?i)^{etiqueta}\s*:\s*(.*)$", t)
    return m.group(1).strip(" .") if m else None


def lista(txt):
    return [x.strip() for x in re.split(r"[,;]", txt) if x.strip()]


def extraer(ruta, unidad, salida_img):
    prs = Presentation(str(ruta))
    sl = list(prs.slides)
    av = []
    if len(sl) < 3:
        return None, ["menos de 3 slides"]

    # slide 2: palabra con tildes, bocas y sílabas
    c2 = cajas(sl[1])
    palabra = next((t for sh, t in c2 if t.isupper() and " " not in t and len(t) > 2
                    and (sh.top or 0) < prs.slide_height * 0.15), None)
    if not palabra:
        palabra = base.limpiar(ruta.stem.split("dia", 1)[-1]).upper()
        av.append("palabra tomada del nombre del archivo")
    pre = f"{CODIGO}_{unidad}_{slug(palabra)}"

    # bocas: imágenes de la fila superior (no el logo de la esquina ni las de sílabas)
    pics = [s for s in sl[1].shapes if s.shape_type == 13]
    bocas = sorted([p for p in pics if prs.slide_height * 0.15 < (p.top or 0) < prs.slide_height * 0.4],
                   key=lambda s: s.left or 0)
    fon = derivar_fonemas(palabra)
    fonemas_img = [base.guardar_img(p, salida_img / f"{pre}_fon{i+1}.webp") for i, p in enumerate(bocas)]
    if len(fonemas_img) != len(fon):
        av.append(f"bocas={len(fonemas_img)} vs fonemas regla={len(fon)}")

    # sílabas: textos por encima de la fila de imágenes de sílaba
    sil = [t for sh, t in sorted(c2, key=lambda x: x[0].left or 0)
           if prs.slide_height * 0.5 < (sh.top or 0) < prs.slide_height * 0.7 and t.isupper()]

    # slide 1: contexto
    c1 = sorted(cajas(sl[0]), key=lambda x: x[0].top or 0)
    contexto = base.limpiar(c1[1][1]) if len(c1) > 1 else ""
    titulo = c1[0][1] if c1 else ""
    pics1 = [s for s in sl[0].shapes if s.shape_type == 13 and (s.left or 0) < prs.slide_width * 0.8]
    img_ctx = base.guardar_img(pics1[0], salida_img / f"{pre}_ctx.webp") if pics1 else None

    # slide 3: definición, sinónimos, antónimos, frase
    d = s = a = frase = ""
    for sh, t in cajas(sl[2]):
        d = tras(t, "Definici[oó]n") or d
        s = tras(t, "Sin[oó]nimos?") or s
        a = tras(t, "Ant[oó]nimos?") or a
        if t.startswith(("“", '"')):
            frase = t.strip("“”\" ")
    sin, ant = lista(s), lista(a)
    if d:
        d = d[0].upper() + d[1:] + ("" if d.endswith(".") else ".")

    ficha = {
        "curso": CODIGO, "curso_nombre": NOMBRE, "etapa": "primaria", "unidad": unidad,
        "archivo": ruta.name, "palabra": palabra, "tipo": "C",
        "titulo_texto": titulo, "contexto": contexto, "img_contexto": img_ctx,
        "fonemas": fon, "fonemas_img": fonemas_img, "silabas": sil,
        "definicion": d, "frase": frase,
        "sinonimos": [{"texto": x, "img": None} for x in sin],
        "antonimos": [{"texto": x, "img": None} for x in ant],
    }
    for campo, nombre in (("contexto", "sin texto"), ("definicion", "sin definición"),
                          ("frase", "sin frase"), ("silabas", "sin sílabas")):
        if not ficha[campo]:
            av.append(nombre)
    if not sin or not ant:
        av.append(f"sin={len(sin)} ant={len(ant)}")
    return ficha, av


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida")
    args = ap.parse_args()
    salida = Path(args.salida) if args.salida else base.BASE
    raiz = base.PROGRAMA / CARPETA
    fichas, incid = [], []
    for uni in sorted((p for p in raiz.iterdir() if p.is_dir() and re.match(r"U\d+", p.name)),
                      key=lambda p: (len(p.name), p.name)):
        unidad = "U" + re.match(r"U(\d+)", uni.name).group(1)
        for f in sorted(uni.glob("[123] dia *.pptx")):
            try:
                ficha, av = extraer(f, unidad, salida / "assets" / "img" / CODIGO)
            except Exception as e:
                incid.append(f"{f.name}: ERROR {e}")
                continue
            if ficha is None:
                incid.append(f"{unidad} {f.name}: {av[0]}")
                continue
            fichas.append(ficha)
            print(f"  {unidad} {ficha['palabra']:<12} sil={ficha['silabas']} bocas={len(ficha['fonemas_img'])}")
            incid.extend(f"{unidad} {ficha['palabra']}: {x}" for x in av)
    (salida / "datos").mkdir(parents=True, exist_ok=True)
    with open(salida / "datos" / f"{CODIGO}.json", "w", encoding="utf-8") as fh:
        json.dump(fichas, fh, ensure_ascii=False, indent=1)
    print(f"{CODIGO}: {len(fichas)} fichas")
    if incid:
        print("\nINCIDENCIAS:")
        for i in incid:
            print(" -", i)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
