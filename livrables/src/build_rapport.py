"""Génère livrables/Rapport_Academique_GridGuard.pdf depuis rapport_academique.html.

Deux passes : la première place les diagrammes Mermaid et repère la page de chaque titre,
figure et tableau ; la seconde écrit ces numéros dans la table des matières et les listes.
Usage : python build_rapport.py   (Edge installé, accès à cdn.jsdelivr.net pour Mermaid)
"""
import io
import re
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfReader

SRC = Path(__file__).with_name("rapport_academique.html")
OUT = Path(__file__).resolve().parents[1] / "Rapport_Academique_GridGuard.pdf"

FILL = """() => {
  const add = (box, text, cls) => { const d = document.createElement('div'); d.className = cls;
    d.innerHTML = '<span class="t"></span><span class="pg">00</span>'; d.querySelector('.t').textContent = text;
    document.getElementById(box).appendChild(d); return text; };
  const toc = [];
  document.querySelectorAll('h1.front, h1.chap, h2[id]').forEach(h => {
    if (['toc','lof','lot','abbr','remerciements','resume','abstract'].includes(h.id)) return;
    const chap = h.classList.contains('chap') ? h.previousElementSibling.textContent.trim() + ' — ' : '';
    toc.push(add('toc-main', chap + h.textContent.trim(), h.tagName === 'H2' ? 'l2' : 'l1'));
  });
  const figs = [], tabs = [];
  document.querySelectorAll('figcaption, .tcap').forEach(c => {
    const t = c.textContent.trim();
    if (t.startsWith('Figure')) figs.push(add('toc-fig', t, 'l2'));
    else if (t.startsWith('Tableau')) tabs.push(add('toc-tab', t, 'l2'));
  });
  return {toc, figs, tabs};
}"""


def squash(s):
    return re.sub(r"\s+", "", s)


def render(page):
    return page.pdf(format="A4", print_background=True, prefer_css_page_size=True)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    page = browser.new_page()
    page.goto(SRC.resolve().as_uri())
    page.wait_for_function("window.MERMAID_DONE !== undefined", timeout=60_000)
    assert page.evaluate("window.MERMAID_DONE") is True, page.evaluate("window.MERMAID_DONE")
    entries = page.evaluate(FILL)
    pages = [squash(pg.extract_text()) for pg in PdfReader(io.BytesIO(render(page))).pages]
    start = next(i for i, t in enumerate(pages) if "Introductiongénérale" in t and "Tabledesmatières" not in t and "Listedes" not in t)

    def page_of(label):
        # chapter entries are searched by their title only; captions and headings by their first 45 characters
        key = squash(label.split(" — ", 1)[-1])[:45]
        hit = next((i for i in range(start, len(pages)) if key in pages[i]), None)
        return "?" if hit is None else str(hit + 1)

    numbers = {k: [page_of(t) for t in v] for k, v in entries.items()}
    missing = [t for k, v in entries.items() for t, n in zip(v, numbers[k]) if n == "?"]
    page.evaluate("""(n) => {
      const put = (box, arr) => document.querySelectorAll('#' + box + ' .pg').forEach((s, i) => s.textContent = arr[i]);
      put('toc-main', n.toc); put('toc-fig', n.figs); put('toc-tab', n.tabs); }""", numbers)
    OUT.write_bytes(render(page))
    total = len(PdfReader(str(OUT)).pages)
    browser.close()

print(f"{OUT.name} : {total} pages, {len(entries['toc'])} titres, {len(entries['figs'])} figures, {len(entries['tabs'])} tableaux")
if missing:
    print("introuvables :", missing)
