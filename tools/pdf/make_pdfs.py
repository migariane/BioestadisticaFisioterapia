#!/usr/bin/env python3
"""Genera un PDF por tema a partir del sitio ya renderizado.

Uso:  python tools/pdf/make_pdfs.py slides/_site
Deja los PDF en slides/_site/pdf/, que es donde los enlaza index.html.

Necesita `pip install -r tools/pdf/requirements.txt` y
`playwright install chromium`. Termina con error si falta algún tema, si una
fórmula no se dibuja, si una diapositiva no cabe o si hay enlaces internos rotos.
"""
import asyncio
import functools
import html
import http.server
import os
import sys
import tempfile
import threading
from pathlib import Path

import pypdf
from playwright.async_api import async_playwright

TEMAS = [
    ("Tema1_Estadistica_Descriptiva", "Tema 1. Estadística Descriptiva",
     ["T01_I_Descriptiva", "T01_II_Descriptiva"]),
    ("Tema2_Probabilidad", "Tema 2. Probabilidad y Variables Aleatorias",
     ["T02_I_Probabilidad", "T02_II_Probabilidad"]),
    ("Tema3_Estimacion_IC", "Tema 3. Estimación e Intervalos de Confianza",
     ["T03_Estimacion_IC"]),
    ("Tema4_Contraste_Hipotesis", "Tema 4. Contraste de Hipótesis",
     ["T04_I_Test_Hipotesis", "T04_II_Test_Hipotesis"]),
    ("Tema5_Chi_Cuadrado", "Tema 5. Datos Cualitativos: Chi-cuadrado",
     ["T05_ChiCuadrado"]),
    ("Tema6_Regresion_Correlacion", "Tema 6. Regresión y Correlación",
     ["T06_RegresionCorr"]),
]
PREPARE = (Path(__file__).parent / "prepare_slides.js").read_text(encoding="utf-8")
# Solo para probar sin acceso a la CDN: carpeta del paquete npm mathjax@3.
MATHJAX_DIR = os.environ.get("MATHJAX_DIR")

ANEXO_CSS = """
@page{size:1105.92pt 622.08pt;margin:42px 50px}
body{font-family:Inter,sans-serif;color:#2d3436;margin:0}
h1{color:#0a3d62;border-bottom:4px solid #1e6fa0;padding-bottom:8px;font-size:32px;margin:0 0 14px}
.c{columns:2;column-gap:36px;column-fill:auto}
h3{color:#1e6fa0;font-size:17px;margin:16px 0 6px;break-after:avoid}
pre{background:#f4f7fb!important;border-left:4px solid #1e6fa0;padding:8px 10px!important;
 margin:0 0 8px!important;font-size:12.5px;line-height:1.35;white-space:pre-wrap!important;
 overflow-wrap:anywhere;overflow:visible!important}
pre code{white-space:pre-wrap!important;font-family:"DejaVu Sans Mono",monospace;overflow:visible!important}
pre code>span{display:inline!important;padding:0!important;text-indent:0!important}
pre a{display:none}
"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


async def print_part(browser, base, part, out, errors):
    """Imprime un HTML de diapositivas y, aparte, el anexo con su código R."""
    page = await browser.new_page(viewport={"width": 1366, "height": 768})
    if MATHJAX_DIR:
        async def local(route):
            name = route.request.url.split("mathjax@3/")[1].split("?")[0]
            await route.fulfill(path=f"{MATHJAX_DIR}/{name}",
                                headers={"access-control-allow-origin": "*"})
        await page.route("**/npm/mathjax@3/**", local)
    await page.goto(f"{base}/{part}.html?print-pdf", wait_until="load", timeout=120_000)
    await page.wait_for_function(
        "document.querySelector('.pdf-page') && window.MathJax?.startup?.promise",
        timeout=120_000)
    await page.evaluate("""async () => {
        await MathJax.startup.promise; await document.fonts.ready;
        document.querySelectorAll('img').forEach(i => {
            i.loading = 'eager';
            if (i.dataset.src) { i.src = i.dataset.src; i.removeAttribute('data-src'); }
        });
        const wait = i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; });
        await Promise.race([Promise.all([...document.images].map(wait)),
                            new Promise(r => setTimeout(r, 30000))]);
    }""")
    await page.wait_for_timeout(2500)
    math_bad = await page.evaluate(
        "[...document.querySelectorAll('.pdf-page span.math')]"
        ".filter(e => !e.querySelector('mjx-container')).length"
        " + document.querySelectorAll('mjx-merror').length")
    if math_bad:
        errors.append(f"{part}: {math_bad} fórmulas sin dibujar")

    info = await page.evaluate(PREPARE, part.replace("_", ""))
    await page.wait_for_timeout(300)
    for kind, *rest in info["log"]:
        if kind == "DESBORDA":
            errors.append(f"{part}: la diapositiva {rest} no cabe en la página")
        elif kind == "img":
            print(f"::warning::{part}: no carga la imagen {rest[2]} ({rest[1]})")
    print(f"{part}: {info['n']} páginas, {len(info['code'])} bloques de código en el anexo",
          flush=True)
    await page.pdf(path=out / f"{part}.pdf", prefer_css_page_size=True,
                   print_background=True, outline=True, tagged=True)

    if info["code"]:
        body, last = [], None
        for block in info["code"]:
            if block["ttl"] != last:
                last = block["ttl"]
                body.append(f"<h3>{html.escape(last)}</h3>")
            body.append(block["html"])
        css = await page.evaluate(
            "[...document.querySelectorAll('head style')].map(e => e.textContent)"
            ".filter(t => t.includes('sourceCode')).join(' ')")
        links = await page.evaluate(
            "[...document.querySelectorAll('link[rel=stylesheet]')].map(e => e.href)"
            ".filter(h => h.includes('highlight') || h.includes('syntax'))")
        annex = await browser.new_page()
        await annex.goto(f"{base}/robots.txt")
        await annex.set_content(
            "<html lang=es><head>"
            + "".join(f'<link rel=stylesheet href="{u}">' for u in links)
            + f"<style>{css}</style><style>{ANEXO_CSS}</style></head><body>"
            + "<h1>Anexo — Código R de las diapositivas</h1><div class=c>"
            + "".join(body) + "</div></body></html>", wait_until="load")
        await annex.pdf(path=out / f"{part}.code.pdf", prefer_css_page_size=True,
                        print_background=True)
        await annex.close()
    await page.close()


def merge(name, title, parts, tmp, dest, errors):
    """Une las partes y sus anexos en el PDF del tema y comprueba los enlaces."""
    writer = pypdf.PdfWriter()
    many = len(parts) > 1
    for k, part in enumerate(parts, 1):
        writer.append(tmp / f"{part}.pdf",
                      outline_item=f"Parte {'I' * k}" if many else "Diapositivas")
    for k, part in enumerate(parts, 1):
        annex = tmp / f"{part}.code.pdf"
        if annex.exists():
            writer.append(annex, import_outline=False,
                          outline_item="Anexo: código R" + (f" (Parte {'I' * k})" if many else ""))
    writer.add_metadata({
        "/Title": f"{title} — Bioestadística para Fisioterapia",
        "/Author": "Miguel Angel Luque-Fernández",
        "/Subject": "Grado en Fisioterapia, Universidad de Granada. CC BY 4.0"})
    writer.root_object[pypdf.generic.NameObject("/Lang")] = pypdf.generic.TextStringObject("es")
    writer.compress_identical_objects()
    target = dest / f"{name}.pdf"
    writer.write(target)

    reader = pypdf.PdfReader(target)
    names, broken = reader.named_destinations, 0
    for page in reader.pages:
        for annot in page.get("/Annots") or []:
            annot = annot.get_object()
            action = annot.get("/A") or {}
            goal = annot.get("/Dest") or action.get("/D")
            if isinstance(goal, str) and goal not in names and goal.lstrip("/") not in names:
                broken += 1
            if "127.0.0.1" in str(action.get("/URI", "")):
                broken += 1
    if broken:
        errors.append(f"{name}: {broken} enlaces rotos")
    print(f"{target.name}: {len(reader.pages)} páginas, {target.stat().st_size / 1e6:.1f} MB")


async def main(site):
    dest = site / "pdf"
    dest.mkdir(exist_ok=True)
    errors = []
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            for _, _, parts in TEMAS:
                for part in parts:
                    await print_part(browser, base, part, tmp, errors)
            await browser.close()
        for name, title, parts in TEMAS:
            merge(name, title, parts, tmp, dest, errors)
    for error in errors:
        print(f"::error::{error}")
    return 1 if errors else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(asyncio.run(main(Path(sys.argv[1]).resolve())))
