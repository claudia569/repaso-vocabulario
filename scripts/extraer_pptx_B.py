#!/usr/bin/env python3
"""
extraer_pptx_B.py — extrae las fichas de los powers de DÍA 1 de 4º, 5º y 6º EP.

Cada power «U#_DIA1_PALABRA1_PALABRA2_PALABRA3_#EP.pptx» trae 3 palabras. Las
slides se reconocen por su TÍTULO (la primera línea de texto), no por su posición:

    «Airear»                              -> slide del texto de contexto (+ imagen)
    «Transferencia a otros contextos»     -> ejemplo de uso (texto + imagen), 1 o 2
    «Definición de airear»                -> definición
    «Sinónimos y antónimos de airear»     -> la que lleve las palabras escritas
    «Creación de frases con airear»       -> frases de ejemplo

Salida (igual que extraer_pptx.py): datos/<CURSO>.json y assets/img/<CURSO>/*.webp

Uso:  python extraer_pptx_B.py [--salida CARPETA] [--cursos 4EP 5EP 6EP]
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

from pptx import Presentation

import extraer_pptx as base   # reutiliza texto(), limpiar(), guardar_img(), PROGRAMA

CURSOS_B = {
    "4º EP UNIDADES VOCABULARIO Y LECTURA": ("4EP", "primaria", "4º Primaria"),
    "5º EP UNIDADES VOCABULARIO Y LECTURA": ("5EP", "primaria", "5º Primaria"),
    "6º EP UNIDADES VOCABULARIO Y LECTURA": ("6EP", "primaria", "6º Primaria"),
}


def sin_tildes(s):
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def norm(s):
    return re.sub(r"\s+", " ", sin_tildes(s).lower()).strip(" .:¿?¡!")


def slug(palabra):
    return re.sub(r"[^A-Za-z0-9]+", "", sin_tildes(palabra).upper())


def lineas(shape):
    return [base.limpiar(l) for l in base.texto(shape).split("\n") if base.limpiar(l)]


def es_fondo(shape, prs):
    """Imagen que ocupa toda la slide: es decoración, no contenido."""
    return (shape.width or 0) >= prs.slide_width * 0.9 and (shape.height or 0) >= prs.slide_height * 0.9


def imagenes(slide, prs):
    return sorted((s for s in slide.shapes if s.shape_type == 13 and not es_fondo(s, prs)),
                  key=lambda s: (s.top or 0, s.left or 0))


def titulo(slide):
    for sh in slide.shapes:
        if sh.has_text_frame and base.limpiar(base.texto(sh)):
            return base.limpiar(base.texto(sh).split("\n")[0])
    return ""


def textos_sin_titulo(slide):
    """Líneas de texto de la slide, sin la primera (el título)."""
    out, saltado = [], False
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        ls = lineas(sh)
        if not ls:
            continue
        if not saltado:
            saltado = True
            ls = ls[1:]          # el título puede ir en la misma caja que el texto
        out.extend(ls)
    return out


def parsear_sin_ant(slide, prs):
    """Devuelve (sinónimos, antónimos). Admite dos formatos:
       - una caja por columna: «Sinónimos» + palabras en líneas
       - una caja por palabra, colocada en la columna izquierda/derecha."""
    mitad = prs.slide_width / 2
    sin, ant = [], []
    primero = True
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        ls = lineas(sh)
        if not ls:
            continue
        if primero:                 # título de la slide
            primero = False
            continue
        lado = "sin" if (sh.left or 0) < mitad else "ant"
        for l in ls:
            n = norm(l)
            if n in ("sinonimos", "antonimos"):
                lado = "sin" if n == "sinonimos" else "ant"
                continue
            m = re.match(r"(?i)^(sin[óo]nimos|ant[óo]nimos)\s+(.*)$", l)
            if m:                    # «Sinónimos Alto Prominente Encumbrado» en una línea
                lado = "sin" if norm(m.group(1)) == "sinonimos" else "ant"
                palabras = m.group(2).split()
                (sin if lado == "sin" else ant).extend(palabras)
                continue
            (sin if lado == "sin" else ant).append(l)
    return sin, ant


def palabras_del_nombre(nombre):
    """U1_DIA1_AIREAR_ORNAMENTAR_REMODELAR_5EP.pptx -> [AIREAR, ORNAMENTAR, REMODELAR]"""
    # el sufijo _4EP no siempre está (p. ej. U10 de 4º EP)
    m = re.match(r"U\d+_DIA1_(.+?)(?:_[456]EP)?\.pptx$", nombre, re.I)
    return m.group(1).split("_") if m else []


def extraer(ruta, codigo, unidad, nombre_curso, salida_img):
    prs = Presentation(str(ruta))
    tokens = {norm(w): w for w in palabras_del_nombre(ruta.name)}
    fichas, avisos = {}, []
    actual = None

    def ficha(clave):
        if clave not in fichas:
            palabra = tokens.get(clave, clave).capitalize() if False else tokens.get(clave, clave).upper()
            fichas[clave] = {
                "curso": codigo, "curso_nombre": nombre_curso, "etapa": "primaria",
                "unidad": unidad, "palabra": palabra, "tipo": "B",
                "contexto": "", "img_contexto": None, "transferencias": [],
                "definicion": "", "sinonimos": [], "antonimos": [], "frases": [],
                "fonemas": [], "silabas": [],
            }
        return fichas[clave]

    for i, sl in enumerate(prs.slides, 1):
        t = titulo(sl)
        n = norm(t)
        m = re.match(r"(definicion de|sinonimos y antonimos de|creacion de frases con) (.+)$", n)
        if m:
            actual = m.group(2)
            f = ficha(actual)
            tipo = m.group(1)
            if tipo == "definicion de":
                txt = " ".join(textos_sin_titulo(sl))
                if txt:
                    f["definicion"] = base.limpiar(txt)
            elif tipo.startswith("sinonimos"):
                s, a = parsear_sin_ant(sl, prs)
                if len(s) + len(a) > len(f["sinonimos"]) + len(f["antonimos"]):
                    f["sinonimos"] = [{"texto": x, "img": None} for x in s]
                    f["antonimos"] = [{"texto": x, "img": None} for x in a]
            else:
                fr = [x for x in textos_sin_titulo(sl) if len(x) > 3 and set(x) - set("_ .")]
                if len(fr) > len(f["frases"]):
                    f["frases"] = fr
            continue

        if n in tokens:                       # slide que lleva el nombre de la palabra
            actual = n
            f = ficha(actual)
            f["palabra"] = t.strip().upper()      # con tildes: ENERGÉTICO, JÚBILO…
            resto = " ".join(textos_sin_titulo(sl))
            if len(resto) > 40 and not f["contexto"]:
                f["contexto"] = base.limpiar(resto)
            pics = imagenes(sl, prs)
            if pics and not f["img_contexto"]:
                f["img_contexto"] = base.guardar_img(
                    pics[0], salida_img / f"{codigo}_{unidad}_{slug(f['palabra'])}_ctx.webp")
            continue

        if n.startswith("transferencia") and actual:
            f = ficha(actual)
            txt = base.limpiar(" ".join(textos_sin_titulo(sl)))
            pics = imagenes(sl, prs)
            if not txt and not pics:
                avisos.append(f"{f['palabra']}: slide {i} de transferencia vacía")
                continue
            k = len(f["transferencias"]) + 1
            img = (base.guardar_img(pics[0], salida_img /
                   f"{codigo}_{unidad}_{slug(f['palabra'])}_tr{k}.webp") if pics else None)
            f["transferencias"].append({"texto": txt, "img": img})

    # --- control de calidad --------------------------------------------------
    orden = [tokens[k] for k in tokens]
    resultado = []
    for clave in tokens:
        f = fichas.get(clave)
        if not f:
            avisos.append(f"{tokens[clave]}: no se encontró en el power")
            continue
        for campo, etiqueta in (("contexto", "sin texto de contexto"), ("definicion", "sin definición"),
                                ("frases", "sin frases")):
            if not f[campo]:
                avisos.append(f"{f['palabra']}: {etiqueta}")
        if len(f["sinonimos"]) != 3 or len(f["antonimos"]) != 3:
            avisos.append(f"{f['palabra']}: sin={len(f['sinonimos'])} ant={len(f['antonimos'])}")
        if not f["transferencias"]:
            avisos.append(f"{f['palabra']}: sin transferencias")
        resultado.append(f)
    return resultado, avisos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", help="carpeta donde escribir datos/ y assets/img/")
    ap.add_argument("--cursos", nargs="*", default=["4EP", "5EP", "6EP"])
    args = ap.parse_args()
    salida = Path(args.salida) if args.salida else base.BASE
    print(f"Origen: {base.PROGRAMA}\nSalida: {salida}")

    todas = []
    for carpeta, (codigo, _etapa, nombre) in CURSOS_B.items():
        if codigo not in args.cursos:
            continue
        raiz = base.PROGRAMA / carpeta
        fichas = []
        for uni in sorted((p for p in raiz.iterdir() if p.is_dir()), key=lambda p: (len(p.name), p.name)):
            m = re.match(r"U(\d+)", uni.name)
            if not m:
                continue
            unidad = f"U{m.group(1)}"
            for f in sorted(uni.glob("*.pptx")):
                if not re.search(r"_DIA1_", f.name.upper()) or f.name.startswith(("Copia", "~$")):
                    continue
                try:
                    fs, av = extraer(f, codigo, unidad, nombre, salida / "assets" / "img" / codigo)
                except Exception as e:
                    todas.append(f"{codigo} {unidad} {f.name}: ERROR {e}")
                    continue
                fichas.extend(fs)
                print(f"  {codigo} {unidad}: {', '.join(x['palabra'] for x in fs)}")
                todas.extend(f"{codigo} {unidad} · {a}" for a in av)
        (salida / "datos").mkdir(parents=True, exist_ok=True)
        if fichas:
            with open(salida / "datos" / f"{codigo}.json", "w", encoding="utf-8") as fh:
                json.dump(fichas, fh, ensure_ascii=False, indent=1)
        print(f"{codigo}: {len(fichas)} fichas")
    if todas:
        print("\nINCIDENCIAS:")
        for a in todas:
            print(" -", a)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
