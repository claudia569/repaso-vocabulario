# Genera juegos.html (menú de los juegos de vocabulario, separado del repaso).
import re, os
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
idx = open(os.path.join(RAIZ, 'index.html'), encoding='utf-8').read()
css = re.search(r'<style>(.*?)</style>', idx, re.S).group(1)
JUEGOS = [  # (archivo, titulo, detalle, palabras)
 ('Juego_INF3.html', 'Infantil 3 años', 'Con dibujos y voz · 1.er trimestre (U1–U10)', 30),
 ('Juego_INF4.html', 'Infantil 4 años', 'Con dibujos y voz · 1.er trimestre (U1–U10)', 30),
 ('Juego_INF5.html', 'Infantil 5 años', 'Con dibujos y voz · 1.er trimestre (U1–U10)', 30),
 ('Juego_1EP.html',  '1º Primaria', 'Misión Vocabulario · 1.er trimestre (U1–U10)', 30),
 ('Juego_2EP.html',  '2º Primaria', 'Misión Vocabulario · 1.er trimestre (U1–U10)', 30),
 ('Juego_3EP.html',  '3º Primaria', 'Misión Vocabulario · 1.er trimestre (U1–U10)', 30),
 ('Juego_4EP.html',  '4º Primaria', 'Misión Vocabulario · 1.er trimestre (U1–U4 y U8–U10)', 21),
 ('Juego_5EP.html',  '5º Primaria', 'Misión Vocabulario · 1.er trimestre (U1–U10)', 30),
 ('Juego_6EP.html',  '6º Primaria', 'Misión Vocabulario · 1.er trimestre (U1–U10)', 30),
 ('Juego_1ESO.html', '1º ESO',      'Misión Vocabulario · 1.er trimestre (U1–U9)', 27),
 ('Juego_2ESO.html', '2º ESO',      'Misión Vocabulario · 1.er trimestre (U1–U10)', 30),
 ('Juego_1CFGB.html','1º CFGB',     'Misión Vocabulario · 1.er trimestre (U1–U10)', 30),
]
filas = ''.join(f'<a class="etapa" href="{f}"><span><strong>🎮 {t}</strong><small>{d}</small></span><span class="n">{n} palabras</span></a>' for f,t,d,n in JUEGOS)
filas += '<span class="etapa pendiente"><span><strong>Más cursos</strong><small>2º CFGB</small></span><span class="n">en preparación</span></span>'
html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Juegos de vocabulario</title>
<style>{css}</style>
</head>
<body>
<div class="caja">
  <h1>Juegos de vocabulario</h1>
  <p class="sub">Elige tu curso. Cada juego tiene un mapa de unidades, un reto con todas las palabras
     y cuatro minijuegos: barra de precisión, atrapa palabras, globos y carrera.</p>
  {filas}
</div>
</body>
</html>
"""
open(os.path.join(RAIZ, 'juegos.html'), 'w', encoding='utf-8').write(html)
print('juegos.html', len(html), 'bytes')
