#!/usr/bin/env python3
"""
extraer_pptx_D.py — fichas de ESO y CFGB (tipo "D").

Cada unidad (carpeta «UD N. …») trae un power «Sesión 1 Introducción de Vocabulario…» con 10 slides y 3 palabras:
    slides 2-4  una por palabra: categoría, PALABRA, origen, DEFINICIÓN + imagen
    slide 5     texto con las tres palabras (no se pinta)
    slide 6     inferencias (no se pinta)
    slide 7     «La palabra en otros contextos»: 4 ámbitos con un texto (se filtran por palabra)
    slide 8     sinónimos y antónimos de las tres palabras
    slides 9-10 actividades y repaso (no se pintan)

Salida: datos/<CODIGO>.json y assets/img/<CODIGO>/*.webp

Uso:  python extraer_pptx_D.py 2ESO|1CFGB [--salida CARPETA]
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

from pptx import Presentation

import extraer_pptx as base

CURSOS = {
    "2ESO":  ("2º ESO UNIDADES VOCABULARIO Y LECTURA", "2º ESO", "eso"),
    "1CFGB": ("1º CFGB UNIDADES VOCABULARIO Y LECTURA", "1º CFGB", "cfgb"),
    "1ESO":  ("1º ESO UNIDADES VOCABULARIO Y LECTURA", "1º ESO", "eso"),
}


def sin_tildes(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def slug(p):
    return re.sub(r"[^A-Za-z0-9]+", "", sin_tildes(p).upper())


def cajas(slide):
    def t(sh):
        return base.limpiar(sh.text_frame.text.replace("\x0b", " ").replace("\n", " "))
    return [(sh, t(sh)) for sh in slide.shapes if sh.has_text_frame and t(sh)]


def quitar_emoji(t):
    return re.sub(r"^[^\wÁÉÍÓÚÜÑáéíóúüñ¿¡«“\"]+", "", t).strip()


def es_palabra(t):
    return t.isupper() and " " not in t and len(t) > 2 and not t.startswith("UD")


def raiz(palabra):
    """Prefijo para localizar la palabra (y sus formas) en un texto."""
    p = sin_tildes(palabra.lower())
    return p[:max(4, len(p) - 4)]


def extraer_ud_largo(prs, ruta, unidad, codigo, nombre_curso, etapa, salida_img):
    """Formato de 1º ESO UD3 (18 slides): por palabra, un bloque de 5 slides:
    definición (+ sinónimos/antónimos en una línea), texto, otros contextos, inferencias, imagen."""
    sl = list(prs.slides)
    av, fichas = [], []
    for k in range(3):
        a = 2 + 5 * k
        if a + 4 >= len(sl):
            av.append(f"{unidad}: faltan slides de la palabra {k+1}")
            break
        textos = [t for _, t in cajas(sl[a])]
        palabra = next((t for t in textos if es_palabra(t)), None)
        if not palabra:
            av.append(f"{unidad} slide {a+1}: sin palabra")
            continue
        i_def = next((i for i, t in enumerate(textos) if sin_tildes(t).upper().startswith("DEFINICION")), None)
        definicion = textos[i_def + 1] if i_def is not None and i_def + 1 < len(textos) else ""
        categoria = textos[1] if len(textos) > 1 else ""

        def lista(etq):
            for i, t in enumerate(textos):
                if sin_tildes(t).upper().startswith(etq) and i + 1 < len(textos):
                    return [{"texto": x.strip(" .")[0].upper() + x.strip(" .")[1:], "img": None}
                            for x in re.split(r"[,;]", textos[i + 1]) if x.strip(" .")]
            return []
        # otros contextos
        ctxs, etiqueta = [], ""
        for _, t in cajas(sl[a + 2]):
            if "otros contextos" in t or t.startswith("UD"):
                continue
            if len(t) < 40 and not t.endswith("."):
                etiqueta = t
            else:
                ctxs.append({"ambito": etiqueta, "texto": t})
                etiqueta = ""
        pics = sorted([p for p in sl[a + 4].shapes if p.shape_type == 13],
                      key=lambda p: -((p.width or 0) * (p.height or 0)))
        pre = f"{codigo}_{unidad}_{slug(palabra)}"
        img = base.guardar_img(pics[0], salida_img / f"{pre}_img.webp") if pics else None
        fichas.append({
            "curso": codigo, "curso_nombre": nombre_curso, "etapa": etapa, "unidad": unidad,
            "archivo": ruta.name, "palabra": palabra, "tipo": "D", "categoria": categoria,
            "origen": "", "definicion": definicion, "img_dibujo": img, "contextos": ctxs,
            "sinonimos": lista("SINONIMO"), "antonimos": lista("ANTONIMO"), "frases": [],
        })
        for campo in ("definicion", "img_dibujo", "contextos", "sinonimos", "antonimos"):
            if not fichas[-1][campo]:
                av.append(f"{unidad} {palabra}: sin {campo}")
    return fichas, av


def extraer_ud(ruta, unidad, codigo, nombre_curso, etapa, salida_img):
    prs = Presentation(str(ruta))
    sl = list(prs.slides)
    av = []
    if len(sl) > 12 and any("vamos a aprender" in t for _, t in cajas(sl[1])):
        return extraer_ud_largo(prs, ruta, unidad, codigo, nombre_curso, etapa, salida_img)
    if len(sl) < 8:
        return [], [f"{unidad}: solo {len(sl)} slides"]

    # --- palabras: slides con «DEFINICIÓN» y una imagen
    fichas = []
    for i, s in enumerate(sl[:5]):
        cs = cajas(s)
        textos = [t for _, t in cs]
        if not any(sin_tildes(t).upper().startswith("DEFINICION") for t in textos):
            continue
        iw = next((k for k, t in enumerate(textos) if es_palabra(t)), None)
        if iw is None:
            av.append(f"{unidad} slide {i+1}: sin palabra")
            continue
        palabra = textos[iw]
        origen = textos[iw + 1] if iw + 1 < len(textos) and not sin_tildes(textos[iw + 1]).upper().startswith("DEFINICION") else ""
        idef = next(k for k, t in enumerate(textos) if sin_tildes(t).upper().startswith("DEFINICION"))
        definicion = textos[idef + 1] if idef + 1 < len(textos) else ""
        categoria = textos[iw - 1] if iw > 0 and not textos[iw - 1].startswith("UD") else ""
        pics = sorted([p for p in s.shapes if p.shape_type == 13],
                      key=lambda p: -((p.width or 0) * (p.height or 0)))
        pre = f"{codigo}_{unidad}_{slug(palabra)}"
        img = base.guardar_img(pics[0], salida_img / f"{pre}_img.webp") if pics else None
        fichas.append({
            "curso": codigo, "curso_nombre": nombre_curso, "etapa": etapa, "unidad": unidad,
            "archivo": ruta.name, "palabra": palabra, "tipo": "D",
            "categoria": categoria, "origen": origen, "definicion": definicion,
            "img_dibujo": img, "contextos": [], "sinonimos": [], "antonimos": [], "frases": [],
        })
        if not img:
            av.append(f"{unidad} {palabra}: sin imagen")
    if len(fichas) != 3:
        av.append(f"{unidad}: {len(fichas)} palabras (se esperaban 3)")

    # --- slide 7: otros contextos (ámbito + texto)
    ctxs, etiqueta = [], []
    def slide_titulo(ini):
        return next((s for s in sl if (cajas(s) and sin_tildes(cajas(s)[0][1]).lower().startswith(ini))), None)

    s_ctx = slide_titulo("la palabra en otros contextos") or sl[6]
    s_sa = slide_titulo("sinonimos y antonimos") or sl[7]
    for _, t in cajas(s_ctx)[1:]:
        if len(t) < 45 and not t.endswith(".") and not t.endswith("?"):
            etiqueta.append(quitar_emoji(t))
        else:
            ctxs.append((" · ".join(x for x in etiqueta if x), t))
            etiqueta = []
    if len(ctxs) < 3:
        av.append(f"{unidad}: {len(ctxs)} contextos en el slide 7")
    for f in fichas:
        r = raiz(f["palabra"])
        f["contextos"] = [{"ambito": a, "texto": t} for a, t in ctxs if r in sin_tildes(t.lower())]
        if not f["contextos"]:
            av.append(f"{unidad} {f['palabra']}: sin contextos")

    # --- slide 8: sinónimos y antónimos
    actual, modo = None, None
    por_palabra = {f["palabra"]: f for f in fichas}
    for _, t in cajas(s_sa)[1:]:
        if es_palabra(t) and t in por_palabra:
            actual, modo = por_palabra[t], None
        elif sin_tildes(t).upper().startswith("SINONIMO"):
            modo = "sinonimos"
        elif sin_tildes(t).upper().startswith("ANTONIMO"):
            modo = "antonimos"
        elif actual and modo:
            v = re.sub(r"^[→✕✗×x]\s*", "", t).strip(" .")
            if v:
                actual[modo].append({"texto": v[0].upper() + v[1:], "img": None})
    for f in fichas:
        if len(f["sinonimos"]) != 3 or len(f["antonimos"]) != 3:
            av.append(f"{unidad} {f['palabra']}: sin={len(f['sinonimos'])} ant={len(f['antonimos'])}")
        for campo in ("origen", "definicion"):
            if not f[campo]:
                av.append(f"{unidad} {f['palabra']}: sin {campo}")
    return fichas, av


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("curso", choices=CURSOS)
    ap.add_argument("--salida")
    args = ap.parse_args()
    carpeta, nombre, etapa = CURSOS[args.curso]
    salida = Path(args.salida) if args.salida else base.BASE
    raiz_c = base.PROGRAMA / carpeta
    fichas, incid = [], []
    uds = sorted((p for p in raiz_c.iterdir() if p.is_dir() and re.match(r"UD\s*\d+", p.name)),
                 key=lambda p: int(re.match(r"UD\s*(\d+)", p.name).group(1)))
    for ud in uds:
        unidad = "U" + re.match(r"UD\s*(\d+)", ud.name).group(1)
        pptx = sorted(ud.glob("*.pptx"))
        if not pptx:   # 1º ESO UD1: el power está guardado sin extensión
            pptx = sorted(p for p in ud.iterdir() if p.is_file() and "ntroducci" in p.name
                          and p.suffix.lower() not in (".docx", ".pdf", ".png", ".gdoc", ".gslides"))
        if not pptx:
            incid.append(f"{unidad}: sin pptx")
            continue
        try:
            fs, av = extraer_ud(pptx[0], unidad, args.curso, nombre, etapa, salida / "assets" / "img" / args.curso)
        except Exception as e:
            incid.append(f"{unidad}: ERROR {e}")
            continue
        fichas.extend(fs)
        incid.extend(av)
        print(f"  {unidad} " + ", ".join(f['palabra'] for f in fs))
    (salida / "datos").mkdir(parents=True, exist_ok=True)
    with open(salida / "datos" / f"{args.curso}.json", "w", encoding="utf-8") as fh:
        json.dump(fichas, fh, ensure_ascii=False, indent=1)
    print(f"{args.curso}: {len(fichas)} fichas")
    if incid:
        print("\nINCIDENCIAS:")
        for i in incid:
            print(" -", i)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
