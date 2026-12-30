"""Filme l'application GridGuard pour la vidéo de présentation.

Pilote Edge (Playwright) et enregistre l'écran par le screencast DevTools en 2880 x 1620,
avec un journal horodaté des mouvements de souris, clics, frappes, repères (cues) et
boîtes d'éléments (marks) : le montage s'en sert pour dessiner le curseur, placer les
bruitages et cadrer les zooms.

Usage : python capture.py <dossier_sortie> [app|tools|all]
Attention : planifie des contrôles et saisit un résultat ; lancer scripts\\reset_demo.bat après.
"""
import asyncio
import base64
import json
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from playwright.async_api import async_playwright

OUT = Path(sys.argv[1])
WHAT = sys.argv[2] if len(sys.argv) > 2 else "all"
APP = "http://localhost:3000"
VW, VH, DPR = 1536, 864, 1.875  # 2880 x 1620 pixels réels
# L'émulation Playwright (device_scale_factor) ne change pas la taille du screencast : on force l'échelle au lancement.
LAUNCH_ARGS = [f"--force-device-scale-factor={DPR}"]
# Le screencast n'envoie une image que si la page change : un point invisible animé garantit un flux régulier.
KEEPALIVE = """(() => { const go = () => { if (!document.body || document.getElementById('__ka')) return;
  const s = document.createElement('style'); s.textContent = '@keyframes __ka{from{transform:translateX(0)}to{transform:translateX(-1px)}}';
  const d = document.createElement('div'); d.id = '__ka';
  d.style.cssText = 'position:fixed;right:0;bottom:0;width:2px;height:2px;pointer-events:none;z-index:2147483647;background:#000;opacity:0.004;animation:__ka 1s linear infinite';
  document.head.appendChild(s); document.body.appendChild(d); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go(); })()"""


async def new_context(browser):
    ctx = await browser.new_context(viewport={"width": VW, "height": VH}, locale="fr-FR")
    await ctx.add_init_script(KEEPALIVE)
    return ctx


class Rec:
    def __init__(self, page, cdp, name):
        self.page, self.cdp, self.name = page, cdp, name
        self.dir = OUT / name
        (self.dir / "f").mkdir(parents=True, exist_ok=True)
        self.frames, self.events = [], []
        self.x, self.y = VW / 2, VH / 2
        self.on = False
        self.pool = ThreadPoolExecutor(2)
        cdp.on("Page.screencastFrame", self._frame)

    def _frame(self, p):
        # acquitter tout de suite : le navigateur n'envoie l'image suivante qu'après l'accusé de réception
        asyncio.ensure_future(self._ack(p["sessionId"]))
        if self.on:
            path = self.dir / "f" / f"{len(self.frames):06d}.jpg"
            self.frames.append(p["metadata"]["timestamp"])
            self.pool.submit(path.write_bytes, base64.b64decode(p["data"]))

    async def _ack(self, sid):
        try:
            await self.cdp.send("Page.screencastFrameAck", {"sessionId": sid})
        except Exception:
            pass

    async def start(self):
        self.on = True
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 85, "maxWidth": int(VW * DPR),
                                                     "maxHeight": int(VH * DPR), "everyNthFrame": 1})
        self.log("pos", x=self.x, y=self.y)

    async def stop(self):
        await asyncio.sleep(0.3)
        self.on = False
        await self.cdp.send("Page.stopScreencast")
        self.pool.shutdown(wait=True)
        (self.dir / "index.json").write_text(json.dumps({"frames": self.frames, "events": self.events,
                                                          "scale": DPR}, ensure_ascii=False), encoding="utf-8")
        print(f"[{self.name}] {len(self.frames)} images, {len(self.events)} événements", flush=True)

    def log(self, kind, **kw):
        self.events.append({"t": time.time(), "type": kind, **kw})

    def cue(self, name):
        self.log("cue", name=name)
        print("  cue", name, flush=True)

    async def mark(self, name, loc):
        b = await loc.bounding_box()
        if b:
            self.log("mark", name=name, box=[b["x"], b["y"], b["width"], b["height"]])

    async def wait(self, s):
        await asyncio.sleep(s)

    async def move(self, x, y, dur=None):
        d = math.hypot(x - self.x, y - self.y)
        dur = dur or min(1.0, max(0.38, 0.3 + d / 1600))
        n = max(2, int(dur * 60))
        x0, y0 = self.x, self.y
        for i in range(1, n + 1):
            k = i / n
            e = 4 * k ** 3 if k < 0.5 else 1 - (-2 * k + 2) ** 3 / 2  # ease-in-out cubique
            self.x, self.y = x0 + (x - x0) * e, y0 + (y - y0) * e
            await self.page.mouse.move(self.x, self.y)
            self.log("pos", x=self.x, y=self.y)
            await asyncio.sleep(dur / n)

    async def center(self, loc, dx=0.5, dy=0.5):
        await loc.scroll_into_view_if_needed()
        b = await loc.bounding_box()
        return b["x"] + b["width"] * dx, b["y"] + b["height"] * dy

    async def hover(self, loc, dur=None, **kw):
        await self.move(*(await self.center(loc, **kw)), dur)

    async def click(self, loc, real=True, settle=0.15, **kw):
        await self.hover(loc, **kw)
        await asyncio.sleep(settle)
        self.log("click", x=self.x, y=self.y)
        if real:
            await self.page.mouse.down()
            await asyncio.sleep(0.06)
            await self.page.mouse.up()

    async def select(self, loc, label):
        await self.click(loc, real=False)
        await asyncio.sleep(0.35)
        await loc.select_option(label=label)
        self.log("select", label=label)

    async def type(self, text, delay=0.11):
        for ch in text:
            await self.page.keyboard.type(ch)
            self.log("key")
            await asyncio.sleep(delay)

    async def scroll(self, top, wait=1.1):
        self.log("scroll", top=top)
        await self.page.evaluate("t => window.scrollTo({top: t, behavior: 'smooth'})", top)
        await asyncio.sleep(wait)

    async def scroll_to(self, loc, offset=90, wait=1.1):
        top = await loc.evaluate("(e, o) => e.getBoundingClientRect().top + window.scrollY - o", offset)
        await self.scroll(max(0, top), wait)


async def role(rec, name):
    await rec.select(rec.page.locator("header select"), name)
    await rec.wait(0.9)


async def nav(rec, label):
    await rec.click(rec.page.locator("header nav a", has_text=label))
    await rec.page.wait_for_load_state("networkidle")
    await rec.page.evaluate("window.scrollTo(0, 0)")
    await rec.wait(0.6)


async def app(browser):
    ctx = await new_context(browser)
    page = await ctx.new_page()
    cdp = await ctx.new_cdp_session(page)
    rec = Rec(page, cdp, "app")
    S = page.locator

    await page.goto(APP + "/")
    await page.get_by_text("Pipeline en direct").wait_for(timeout=120_000)
    await S("header select").select_option("Analyste")
    print("attente des alertes temps réel…", flush=True)
    await page.wait_for_function(
        """() => [...document.querySelectorAll('ul[aria-label="Alertes les plus récentes"] li')]
                 .some(li => /il y a \\d+ s|à l.instant/.test(li.innerText))""", timeout=420_000, polling=1000)
    await rec.wait(4)
    await rec.start()

    # ---------- 1. Bulletin ----------
    rec.cue("bulletin")
    await rec.mark("b_map", S('section[aria-labelledby="carte-titre"]'))
    await rec.mark("b_mapbox", S('section[aria-labelledby="carte-titre"] div.border-2'))
    await rec.mark("b_vig", S('section[aria-labelledby="vig-titre"]'))
    await rec.mark("b_kpi", S('section[aria-label="Indicateurs"]'))
    await rec.mark("b_feed", S('section[aria-labelledby="alertes-titre"]'))
    await rec.mark("b_header", S("header"))
    await rec.wait(2.5)
    feed = S('ul[aria-label="Alertes les plus récentes"] li a').first
    first = await feed.inner_text()
    rec.cue("b_wait_alert")
    for _ in range(150):  # un paquet d'alertes arrive à chaque jour simulé (≈ 20 s)
        if await feed.inner_text() != first:
            break
        await asyncio.sleep(0.2)
    rec.cue("b_alert_in")
    await rec.wait(3.5)
    reds = S('section[aria-labelledby="vig-titre"] ul button')
    rec.cue("b_hover_red")
    for i in range(min(3, await reds.count())):
        await rec.hover(reds.nth(i))
        await rec.wait(1.3)
    rec.cue("b_kpi")
    await rec.hover(S('section[aria-label="Indicateurs"]'), dx=0.3, dy=0.35)
    await rec.wait(2.2)
    rec.cue("b_scroll")
    await rec.scroll_to(S('section[aria-labelledby="energie-titre"]'), offset=80, wait=1.4)
    await rec.mark("b_energy", S('section[aria-labelledby="energie-titre"]'))
    await rec.wait(2.0)
    await rec.scroll_to(S('section[aria-labelledby="prio-titre"]'), offset=380, wait=1.4)
    await rec.mark("b_prio", S('section[aria-labelledby="prio-titre"]'))
    rows = S('section[aria-labelledby="prio-titre"] tbody tr')
    rec.cue("b_prio")
    for i in range(3):
        await rec.hover(rows.nth(i), dx=0.3)
        await rec.wait(0.9)
    await rec.scroll(0, wait=1.3)
    rec.cue("b_pause")
    await rec.mark("b_pausebtn", S("header button", has_text="Pause"))
    await rec.click(S("header button", has_text="Pause"))
    await rec.wait(2.0)
    await rec.click(S("header button", has_text="Reprendre"))
    await rec.wait(1.2)
    rec.cue("bulletin_end")

    # ---------- 2. Pipeline ----------
    rec.cue("pipeline")
    await nav(rec, "Pipeline")
    await rec.mark("p_counters", S("main dl").first)
    await rec.mark("p_btn", page.get_by_role("button", name="Lancer le recalcul batch"))
    await rec.hover(S("main dl").first, dx=0.25, dy=0.6)
    await rec.wait(2.5)
    await rec.hover(S("main dl").first, dx=0.6, dy=0.6)
    await rec.wait(1.5)
    rec.cue("p_schema")
    await rec.scroll_to(S('section[aria-labelledby="schema-titre"]'), offset=80, wait=1.3)
    await rec.mark("p_schema", S('section[aria-labelledby="schema-titre"]'))
    await rec.move(VW * 0.55, VH * 0.6)
    await rec.wait(5.0)
    rec.cue("p_dag")
    await rec.scroll_to(S('section[aria-labelledby="speed-titre"]'), offset=80, wait=1.3)
    await rec.mark("p_layers", S('section[aria-labelledby="speed-titre"]').locator(".."))
    await rec.mark("p_dag", S('section[aria-labelledby="dag-titre"]'))
    await rec.hover(S('section[aria-labelledby="dag-titre"] ol li').first)
    await rec.wait(1.0)
    await rec.hover(S('section[aria-labelledby="dag-titre"] ol li').last)
    await rec.wait(2.0)
    rec.cue("pipeline_end")

    # ---------- 3. Alertes ----------
    rec.cue("alertes")
    await nav(rec, "Alertes")
    await S("tbody tr td a").first.wait_for()  # pas la ligne squelette du chargement
    await rec.mark("a_form", S('form[aria-label="Filtrer les alertes"]'))
    await rec.mark("a_table", S("table").first)
    await rec.wait(1.5)
    rec.cue("a_levels")
    await rec.click(page.get_by_role("button", name="Orange", exact=True))
    await rec.wait(0.8)
    await rec.click(page.get_by_role("button", name="Jaune", exact=True))
    await rec.wait(1.5)
    district = (await S("tbody tr").first.locator("td").nth(3).inner_text()).strip()
    cid = (await S("tbody tr").first.locator("td").nth(2).inner_text()).strip()
    rec.cue("a_district")
    await rec.select(S('form[aria-label="Filtrer les alertes"] select'), district)
    await rec.wait(1.6)
    rec.cue("a_client")
    await rec.click(S('input[type="search"]'))
    await rec.type(cid[:4])
    await rec.wait(1.2)
    await rec.type("ZZ")
    await rec.wait(1.4)
    rec.cue("a_reset")
    await rec.mark("a_empty", page.get_by_text("Aucune alerte avec ces filtres"))
    await rec.click(page.get_by_role("button", name="Réinitialiser les filtres"))
    await rec.wait(1.6)
    rec.cue("a_plan")
    btn = S("tbody tr").first.get_by_role("button", name="Planifier le contrôle")
    await rec.mark("a_row", S("tbody tr").first)
    await rec.click(btn)
    rec.log("success")
    await rec.wait(2.0)
    rec.cue("alertes_end")

    # ---------- 4. Contrôles ----------
    rec.cue("controles")
    await nav(rec, "Contrôles")
    await S("tbody tr td a").first.wait_for()  # pas la ligne squelette du chargement
    await rec.mark("c_rend", S('section[aria-labelledby="rend-titre"]'))
    await rec.mark("c_list", S('section[aria-labelledby="liste-titre"]'))
    await rec.wait(1.2)
    rec.cue("c_capacity")
    cap = page.get_by_label("Contrôles possibles cette semaine")
    await rec.mark("c_cap", cap)
    await rec.click(cap)
    await page.keyboard.press("Control+A")
    await rec.type("20", delay=0.25)
    await rec.wait(2.2)
    rec.cue("c_rows")
    await rec.mark("c_minimap", S('section[aria-labelledby="mini-carte"]'))
    rows = S('section[aria-labelledby="liste-titre"] tbody tr')
    for i in (0, 1, 3):
        await rec.hover(rows.nth(i), dx=0.35)
        await rec.wait(1.1)
    rec.cue("c_district")
    sel = S('section[aria-labelledby="liste-titre"] select')
    await rec.select(sel, "Sidi Moumen")
    await rec.wait(2.0)
    await rec.select(sel, "Tous les quartiers")
    await rec.wait(1.3)
    rec.cue("c_plan")
    for i in range(1, 6):  # le client a pu être planifié depuis la page Alertes
        b = rows.nth(i).get_by_role("button", name="Planifier", exact=True)
        if await b.count():
            await rec.click(b)
            rec.log("success")
            break
    await rec.wait(1.6)
    rec.cue("controles_end")

    # ---------- 5. Dossier client ----------
    rec.cue("dossier")
    await rec.click(rows.nth(0).locator("a"))
    await page.get_by_text("Pourquoi ce client est signalé").wait_for()
    await page.evaluate("window.scrollTo(0, 0)")
    await rec.wait(3.0)
    await rec.mark("d_head", S("main h1").first)
    await rec.mark("d_chart", S('section[aria-labelledby="conso-titre"]'))
    await rec.mark("d_reasons", S('section[aria-labelledby="raisons-titre"]'))
    await rec.mark("d_id", S('section[aria-labelledby="id-titre"]'))
    await rec.mark("d_aside", S('aside[aria-label="Identité et décision"]'))
    rec.cue("d_chart")
    await rec.hover(S('section[aria-labelledby="conso-titre"]'), dx=0.75, dy=0.55)
    await rec.wait(2.5)
    rec.cue("d_reasons")
    await rec.hover(S('section[aria-labelledby="raisons-titre"] li').first, dx=0.3)
    await rec.wait(2.5)
    rec.cue("d_plan")
    await rec.mark("d_decision", S('section[aria-labelledby="decision-titre"]'))
    plan = page.get_by_role("button", name="Planifier le contrôle")
    if await plan.count():
        await rec.click(plan)
        rec.log("success")
    await rec.wait(2.5)
    rec.cue("d_role")
    await role(rec, "Enquêteur")
    await rec.wait(2.0)
    await rec.mark("d_id2", S('section[aria-labelledby="id-titre"]'))
    rec.cue("d_note")
    await rec.mark("d_note", S('section[aria-labelledby="note-titre"]'))
    await rec.click(page.get_by_role("button", name="Rédiger la note pour l'enquêteur"))
    await rec.wait(1.0)
    rec.cue("d_note_wait")
    await page.get_by_role("button", name="Rédaction en cours…").wait_for(state="detached", timeout=300_000)
    rec.cue("d_note_done")
    rec.log("success")
    await rec.mark("d_note2", S('section[aria-labelledby="note-titre"]'))
    await rec.wait(4.5)
    rec.cue("d_result")
    await rec.click(page.get_by_role("button", name="Fraude confirmée"))
    rec.log("success")
    await rec.wait(2.5)
    await rec.mark("d_decision2", S('section[aria-labelledby="decision-titre"]'))
    rec.cue("dossier_end")
    await role(rec, "Analyste")

    # ---------- 6. Exploration ----------
    rec.cue("exploration")
    await nav(rec, "Exploration")
    await rec.wait(2.0)
    await rec.mark("e_form", S('form[aria-label="Paramètres du cube"]'))
    await rec.mark("e_table", S('section[aria-labelledby="bandes-titre"]'))
    rec.cue("e_measures")
    await rec.click(page.get_by_role("button", name="Énergie perdue"))
    await rec.wait(1.6)
    await rec.click(page.get_by_role("button", name="Montant perdu"))
    await rec.wait(1.8)
    rec.cue("e_rows")
    await rec.click(page.get_by_role("button", name="Tarif", exact=True))
    await rec.wait(1.8)
    await rec.click(page.get_by_role("button", name="Quartier", exact=True))
    await rec.wait(1.2)
    rec.cue("e_tariff")
    await rec.select(S('form[aria-label="Paramètres du cube"] select'), "Résidentiel social")
    await rec.wait(1.8)
    rec.cue("e_sort")
    await rec.click(S('button[aria-label^="Trier par total"]'))
    await rec.wait(1.8)
    rec.cue("e_sql")
    await rec.scroll_to(S('section[aria-labelledby="sql-titre"]'), offset=300, wait=1.4)
    await rec.mark("e_sql", S('section[aria-labelledby="sql-titre"]'))
    await rec.hover(S('section[aria-labelledby="sql-titre"] pre'), dx=0.4)
    await rec.wait(2.5)
    rec.cue("exploration_end")

    # ---------- 7. Gouvernance ----------
    rec.cue("gouvernance")
    await nav(rec, "Gouvernance")
    await rec.wait(1.2)
    await rec.mark("g_nav", S('nav[aria-label="Sections"]'))
    await rec.mark("g_quality", S("#qualite"))
    await rec.hover(S("#qualite tbody tr").nth(2), dx=0.5)
    await rec.wait(2.2)
    rec.cue("g_catalog")
    await rec.click(S('nav[aria-label="Sections"] a', has_text="Catalogue et lignage"))
    await rec.scroll_to(S("#catalogue"), offset=70, wait=1.3)
    await rec.mark("g_catalog", S("#catalogue"))
    await rec.wait(1.0)
    await rec.click(S("#catalogue button", has_text="silver.readings").first)
    await rec.wait(2.8)
    rec.cue("g_catalog_clear")
    await rec.click(S("#catalogue").get_by_role("button", name="Effacer la sélection"))
    await rec.wait(1.0)
    rec.cue("g_access")
    await rec.click(S('nav[aria-label="Sections"] a', has_text="Accès par rôle"))
    await rec.scroll_to(S("#acces"), offset=200, wait=1.3)
    await rec.mark("g_access", S("#acces"))
    await rec.wait(1.0)
    await role(rec, "Enquêteur")
    await rec.wait(1.0)
    await role(rec, "Responsable RGPD")
    await rec.wait(1.4)
    rec.cue("g_erase")
    await rec.scroll_to(S("#effacement"), offset=90, wait=1.4)
    await rec.mark("g_erase", S("#effacement"))
    await rec.hover(S("#effacement").get_by_role("button", name="Exécuter l'effacement"))
    await rec.wait(2.0)
    await rec.scroll(await page.evaluate("document.body.scrollHeight"), wait=1.5)
    await rec.mark("g_journal", page.get_by_text("Journal des effacements"))
    await rec.wait(2.0)
    rec.cue("gouvernance_end")
    await role(rec, "Analyste")
    await rec.stop()
    await ctx.close()


async def tool(browser, name, url, login=None, before=None, actions=None, hold=6.0):
    ctx = await new_context(browser)
    page = await ctx.new_page()
    cdp = await ctx.new_cdp_session(page)
    rec = Rec(page, cdp, name)
    if login:
        await login(page)
    await page.goto(url)
    await page.wait_for_load_state("networkidle")
    if before:
        await before(page)
    await rec.start()
    rec.cue(name)
    if actions:
        await actions(rec, page)
    await rec.wait(hold)
    rec.cue(name + "_end")
    await rec.stop()
    await ctx.close()


async def tools(browser):
    async def airflow_login(page):
        await page.goto("http://localhost:8081/login/")
        await page.fill("#username", "admin")
        await page.fill("#password", "admin")
        await page.click("input[type=submit], button[type=submit]")
        await page.wait_for_load_state("networkidle")

    async def airflow_actions(rec, page):
        await rec.wait(1.5)
        await rec.hover(page.get_by_role("link", name="gridguard_daily").first)
        await rec.wait(0.8)
        await rec.click(page.get_by_role("link", name="gridguard_daily").first)
        await page.wait_for_load_state("networkidle")
        await rec.wait(2.0)
        g = page.get_by_role("tab", name="Graph")
        if await g.count():
            await rec.click(g.first)
        else:
            await page.goto("http://localhost:8081/dags/gridguard_daily/grid?tab=graph")
        await rec.wait(3.0)

    async def mlflow_before(page):
        await page.wait_for_timeout(4000)
        close = page.get_by_role("button", name="Close")
        if await close.count():
            await close.first.click()
        await page.wait_for_timeout(1200)

    async def mlflow_actions(rec, page):
        await rec.wait(1.5)
        champ = page.get_by_text("champion").first
        if await champ.count():
            await rec.hover(champ)
        await rec.wait(2.0)

    async def minio_login(page):
        await page.goto("http://localhost:9001/login")
        await page.fill("#accessKey", "gridguard")
        await page.fill("#secretKey", "gridguard-secret")
        await page.click("button[type=submit]")
        await page.wait_for_timeout(3000)

    async def minio_actions(rec, page):
        await rec.wait(1.5)
        for name in ("silver", "readings", "_delta_log"):
            item = page.get_by_text(name, exact=True).first
            try:
                await item.wait_for(timeout=8000)
                await rec.click(item)
                await page.wait_for_timeout(1800)
            except Exception as e:
                print("minio", name, e)
                break

    async def api_actions(rec, page):
        await rec.wait(1.5)
        await rec.scroll(500, wait=1.5)

    await tool(browser, "airflow", "http://localhost:8081/home", login=airflow_login, actions=airflow_actions, hold=2.5)
    await tool(browser, "mlflow", "http://localhost:5000/#/models/gridguard-fraud", before=mlflow_before, actions=mlflow_actions, hold=2.5)
    await tool(browser, "grafana", "http://localhost:3001/d/gridguard?orgId=1&kiosk",
               before=lambda p: p.wait_for_timeout(9000), hold=7.0)
    await tool(browser, "minio", "http://localhost:9001/browser/lakehouse", login=minio_login,
               before=lambda p: p.wait_for_timeout(3000), actions=minio_actions, hold=2.0)
    await tool(browser, "apidocs", "http://localhost:8000/docs", before=lambda p: p.wait_for_timeout(2000), actions=api_actions, hold=2.0)


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge", args=LAUNCH_ARGS)
        if WHAT in ("app", "all"):
            await app(browser)
        if WHAT in ("tools", "all"):
            await tools(browser)
        await browser.close()


asyncio.run(main())
