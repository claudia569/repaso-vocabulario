# -*- coding: utf-8 -*-
"""
Extrae el contenido de los powers tipo A (VOCABULARIO) del programa 1 y lo vuelca
a JSON + imágenes, para alimentar el HTML de repaso.

v2 (01/12/2026): las slides ya NO se buscan por posición, sino por la etiqueta de
subtítulo que lleva cada una, porque los powers tienen tres estructuras:
    11 slides  Infantil U1-U2 y 1º EP (la original)
     9 slides  INF4 / INF5 de U3 a U10
     8 slides  INF3 de U3 a U10 (sin slide de sonidos)

Etiquetas que se usan:
    'PALABRA QUE APRENDEMOS HOY'            -> palabra + imagen "Dibujo"
    'SONIDOS DE LA PALABRA'                 -> articulemas (solo para validar)
    'SÍLABAS DE LA PALABRA'                 -> tabla de sílabas
    'TEXTO DONDE APARECE LA PALABRA'        -> texto de contexto (se guarda, no se pinta)
    'INSTRUCCIÓN ACTIVA'                    -> definición
    'SINÓNIMOS Y ANTÓNIMOS'                 -> 3 sinónimos + 3 antónimos con pictograma
    'LOS NIÑOS Y NIÑAS HACEN UNA FRASE'     -> frase modelo (la que lleva imagen)

Uso:  python extraer_pptx.py [--salida CARPETA]
      (sin --salida escribe en la carpeta del proyecto: datos/ y assets/img/)
"""
import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation

sys.path.insert(0, str(Path(__file__).parent))
from fonemas import fonemas as derivar_fonemas

CANDIDATOS_PROYECTO = [
    Path(r"\\?\G:\.shortcut-targets-by-id\1FwB3-rIG22pDSF0ETJ35GQnI5eUW8T2d\Programa Mejora Competencia Lectora - Claude Code"),
    Path(r"C:\Users\santi\Mi unidad\Programa Mejora Competencia Lectora - Claude Code"),
]
PROYECTO = next((p for p in CANDIDATOS_PROYECTO if p.exists()), CANDIDATOS_PROYECTO[0])
BASE = Path(__file__).resolve().parent.parent
PROGRAMA = PROYECTO / "1. Programa de Vocabulario" / "Unidades por curso"

# Carpeta del curso -> (código de curso, etapa, nombre legible)
CURSOS = {
    "INF 3 UNIDADES VOCABULARIO Y LECTURA": ("INF3", "infantil", "Infantil 3 años"),
    "INF 4 UNIDADES VOCABULARIO Y LECTURA": ("INF4", "infantil", "Infantil 4 años"),
    "INF 5 UNIDADES VOCABULARIO Y LECTURA": ("INF5", "infantil", "Infantil 5 años"),
    "1º EP UNIDADES VOCABULARIO Y LECTURA": ("1EP", "primaria", "1º Primaria"),
    "5º EP UNIDADES VOCABULARIO Y LECTURA": ("5EP", "primaria", "5º Primaria"),
}

# Frontera x (EMU) entre la columna de sinónimos y la de antónimos
X_MEDIO = 4_660_825


def texto(shape):
    if not shape.has_text_frame:
        return ""
    partes = []
    for p in shape.text_frame.paragraphs:
        t = "".join(r.text for r in p.runs)
        if t.strip():
            partes.append(t.strip())
    return "\n".join(partes)


def limpiar(s):
    s = s.replace("\u00a0", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def pictures(slide):
    return [sh for sh in slide.shapes if sh.shape_type == 13]


def textos_slide(slide):
    return [limpiar(texto(sh)).upper() for sh in slide.shapes
            if sh.has_text_frame and limpiar(texto(sh))]


def slides_con(slides, etiqueta):
    et = etiqueta.upper()
    return [s for s in slides if any(et in t for t in textos_slide(s))]


def guardar_img(shape, destino):
    """Guarda la imagen de un shape, aplanada a RGB y reescalada a un máximo."""
    blob = shape.image.blob
    im = Image.open(io.BytesIO(blob))
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        fondo = Image.new("RGB", im.size, (255, 255, 255))
        fondo.paste(im, (0, 0), im)
        im = fondo
    else:
        im = im.convert("RGB")
    im.thumbnail((520, 520), Image.LANCZOS)
    destino.parent.mkdir(parents=True, exist_ok=True)
    im.save(destino, "WEBP", quality=82, method=6)
    return destino.name


def extraer_silabas(slide):
    for sh in slide.shapes:
        if not sh.has_table:
            continue
        celdas = []
        for fila in sh.table.rows:
            for c in fila.cells:
                celdas.append(limpiar(c.text))
        # la fila de palmadas trae emojis; la de sílabas, texto
        return [c for c in celdas if c and not any(ord(ch) > 0x2000 for ch in c)]
    return []


def extraer_tipoA(ruta, curso, unidad, salida_img):
    prs = Presentation(str(ruta))
    slides = list(prs.slides)
    n = len(slides)
    if n < 8:
        return None, f"solo {n} slides"

    ficha = {"curso": curso, "unidad": unidad, "archivo": ruta.name, "slides": n}

    # --- slide 1: palabra + dibujo -----------------------------------------
    s1 = slides[0]
    cajas = [sh for sh in s1.shapes if sh.has_text_frame and limpiar(texto(sh))]
    wb = max(cajas, key=lambda sh: sh.top or 0)       # el word-box es la de abajo
    palabra = limpiar(texto(wb))
    ficha["palabra"] = palabra
    slug = re.sub(r"[^A-Za-z0-9]+", "", palabra.upper().translate(
        str.maketrans("ÁÉÍÓÚÜÑ", "AEIOUUN")))
    prefijo = f"{curso}_{unidad}_{slug}"

    pics = pictures(s1)
    ficha["img_dibujo"] = guardar_img(pics[0], salida_img / f"{prefijo}_dibujo.webp") if pics else None

    # --- sonidos (articulemas): solo para validar las reglas ---------------
    son = slides_con(slides, "SONIDOS DE LA PALABRA")
    seq = derivar_fonemas(palabra)
    ficha["fonemas"] = seq
    ficha["fonemas_img"] = []
    if son:
        pf = sorted(pictures(son[0]), key=lambda s: s.left or 0)
        ficha["fonemas_pptx"] = len(pf)
        ficha["fonemas_ok"] = (len(seq) == ficha["fonemas_pptx"])
        # las bocas tal como están en el power (con la letra real: J, V, Z…)
        ficha["fonemas_img"] = [guardar_img(p, salida_img / f"{prefijo}_fon{i+1}.webp")
                                for i, p in enumerate(pf)]
    else:                       # INF3 U3-U10: ya no hay slide de sonidos
        ficha["fonemas_pptx"] = None
        ficha["fonemas_ok"] = True

    # --- sílabas ------------------------------------------------------------
    sil = slides_con(slides, "SÍLABAS DE LA PALABRA")
    ficha["silabas"] = extraer_silabas(sil[0]) if sil else []

    # --- texto donde aparece la palabra (nuevo; no se pinta aún) -----------
    ctx = slides_con(slides, "TEXTO DONDE APARECE LA PALABRA")
    ficha["contexto"] = ""
    if ctx:
        for sh in ctx[0].shapes:
            if sh.has_text_frame:
                t = limpiar(texto(sh).replace("\n", " "))
                if t and t.upper() not in (palabra.upper(), "TEXTO DONDE APARECE LA PALABRA"):
                    ficha["contexto"] = t
                    break

    # --- definición ---------------------------------------------------------
    defi = ""
    dsl = slides_con(slides, "INSTRUCCIÓN ACTIVA")
    if dsl:
        cand = [sh for sh in dsl[0].shapes
                if sh.has_text_frame and limpiar(texto(sh))
                and (sh.width or 0) > 4_000_000 and (sh.top or 0) > 400_000]
        for sh in sorted(cand, key=lambda s: s.top or 0):
            t = limpiar(texto(sh).replace("\n", " "))
            if t.upper() in (palabra.upper(), "INSTRUCCIÓN ACTIVA"):
                continue
            defi = t
            break
    ficha["definicion"] = defi

    # --- sinónimos y antónimos ---------------------------------------------
    sa = slides_con(slides, "SINÓNIMOS Y ANTÓNIMOS")
    ficha["sinonimos"], ficha["antonimos"] = [], []
    if sa:
        s9 = sa[-1]
        etiquetas = [sh for sh in s9.shapes
                     if sh.has_text_frame and limpiar(texto(sh))
                     and 300_000 < (sh.width or 0) < 1_600_000
                     and (sh.top or 0) > 1_800_000]
        etiquetas.sort(key=lambda s: s.left or 0)
        sin_txt = [limpiar(texto(s)) for s in etiquetas if (s.left or 0) < X_MEDIO]
        ant_txt = [limpiar(texto(s)) for s in etiquetas if (s.left or 0) >= X_MEDIO]

        pics9 = sorted(pictures(s9), key=lambda s: s.left or 0)
        sin_pics = [p for p in pics9 if (p.left or 0) < X_MEDIO]
        ant_pics = [p for p in pics9 if (p.left or 0) >= X_MEDIO]

        def pareja(txts, pcs, tipo):
            out = []
            for i, t in enumerate(txts):
                img = None
                if i < len(pcs):
                    img = guardar_img(pcs[i], salida_img / f"{prefijo}_{tipo}{i+1}.webp")
                out.append({"texto": t, "img": img})
            return out

        ficha["sinonimos"] = pareja(sin_txt, sin_pics, "sin")
        ficha["antonimos"] = pareja(ant_txt, ant_pics, "ant")

    # --- frase modelo: la slide «hacen una frase» que lleva imagen ---------
    frase, img_frase = "", None
    fr = [s for s in slides_con(slides, "LOS NIÑOS Y NIÑAS HACEN UNA FRASE") if pictures(s)]
    if fr:
        s = fr[-1]
        for sh in s.shapes:
            if not (sh.has_text_frame and limpiar(texto(sh)) and (sh.top or 0) > 700_000):
                continue
            t = limpiar(texto(sh).replace("\n", " "))
            if t.upper() == palabra.upper() or "NIÑOS Y NIÑAS" in t.upper():
                continue
            frase = t
            break
        img_frase = guardar_img(pictures(s)[0], salida_img / f"{prefijo}_frase.webp")
    ficha["frase"] = frase
    ficha["img_frase"] = img_frase

    return ficha, None


def main():
    global BASE
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", help="carpeta donde escribir datos/ y assets/img/ (por defecto, el proyecto)")
    args = ap.parse_args()
    if args.salida:
        BASE = Path(args.salida)
    print(f"Origen: {PROGRAMA}\nSalida: {BASE}")

    resultados, incidencias = {}, []
    for carpeta, (codigo, etapa, nombre) in CURSOS.items():
        raiz = PROGRAMA / carpeta
        if not raiz.is_dir():
            continue
        fichas = []
        for uni in sorted(raiz.iterdir(), key=lambda p: (len(p.name), p.name)):
            if not uni.is_dir():
                continue
            m = re.match(r"U(\d+)", uni.name)
            unidad = f"U{m.group(1)}" if m else uni.name
            for f in sorted(uni.glob("*.pptx")):
                # ojo: filtrar por "DIA" a secas se come palabras como ME-DIA-NO
                if "RECUPERACION" in f.name.upper() or re.search(r"_DIA[1-4]_", f.name.upper()):
                    continue
                salida_img = BASE / "assets" / "img" / codigo
                try:
                    ficha, err = extraer_tipoA(f, codigo, unidad, salida_img)
                except Exception as e:
                    incidencias.append(f"{f.name}: ERROR {e}")
                    continue
                if err:
                    incidencias.append(f"{f.name}: {err}")
                    continue
                ficha["etapa"] = etapa
                ficha["curso_nombre"] = nombre
                fichas.append(ficha)
                avisos = []
                if not ficha["fonemas_ok"]:
                    avisos.append(f"fonemas regla={len(ficha['fonemas'])} vs pptx={ficha['fonemas_pptx']}")
                if len(ficha["sinonimos"]) != 3 or len(ficha["antonimos"]) != 3:
                    avisos.append(f"sin={len(ficha['sinonimos'])} ant={len(ficha['antonimos'])}")
                if not ficha["definicion"]:
                    avisos.append("sin definición")
                if not ficha["frase"] or set(ficha["frase"]) <= set("_ ."):
                    avisos.append("frase vacía/hueco")
                if not ficha["img_frase"]:
                    avisos.append("sin imagen de frase")
                if not ficha["img_dibujo"]:
                    avisos.append("sin dibujo")
                if not ficha["silabas"]:
                    avisos.append("sin sílabas")
                if avisos:
                    incidencias.append(f"{codigo} {unidad} {ficha['palabra']}: " + "; ".join(avisos))
                print(f"  {codigo} {unidad} {ficha['palabra']:<14} ({ficha['slides']} sl)"
                      f"{' !' if avisos else ''}")
        resultados[codigo] = fichas

    (BASE / "datos").mkdir(parents=True, exist_ok=True)
    for codigo, fichas in resultados.items():
        if not fichas:
            continue      # no machacar un json existente con una lista vacía (5EP)
        with open(BASE / "datos" / f"{codigo}.json", "w", encoding="utf-8") as fh:
            json.dump(fichas, fh, ensure_ascii=False, indent=1)
        print(f"{codigo}: {len(fichas)} fichas")

    if incidencias:
        print("\nINCIDENCIAS:")
        for i in incidencias:
            print(" -", i)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
