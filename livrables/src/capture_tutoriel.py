"""Captures d'écran du tutoriel (livrables/src/img/tuto/). Pilote Edge avec Playwright.

Usage : python capture_tutoriel.py   (pile lancée, alertes en cours d'arrivée)
Attention : ce script planifie un contrôle, saisit un résultat et EFFACE un client (RGPD).
Lancer scripts\\reset_demo.bat ensuite pour remettre les contrôles à zéro.
"""
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).parent / "img" / "tuto"
OUT.mkdir(parents=True, exist_ok=True)
APP = "http://localhost:3000"
ONLY = set(sys.argv[1:])  # noms de captures à refaire, vide = toutes


def want(name):
    return not ONLY or name in ONLY


def shot(target, name, **kw):
    target.screenshot(path=str(OUT / f"{name}.png"), **kw)
    print("capture", name, flush=True)


def ready(page, path="/"):
    page.goto(APP + path)
    page.get_by_text("Pipeline en direct").wait_for(timeout=60_000)
    page.wait_for_timeout(1500)


def role(page, r):
    page.locator("header select").select_option(r)
    page.wait_for_timeout(800)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.25, locale="fr-FR")

    # 1. Bulletin : attendre que des alertes soient arrivées
    ready(page)
    # une alerte fraîche (« il y a 12 s ») : la couche speed a fini de démarrer
    page.wait_for_timeout(45_000)  # laisser passer un paquet de plus et les compteurs se remplir
    if want("bulletin"):
        shot(page, "bulletin")
    if want("bulletin_priorites"):
        shot(page.locator("#prio-titre").locator("xpath=ancestor::section[1]"), "bulletin_priorites")

    # 2. Pipeline
    if want("pipeline"):
        ready(page, "/pipeline")
        page.wait_for_timeout(3000)
        shot(page, "pipeline")
        shot(page.locator("#dag-titre").locator("xpath=ancestor::section[1]"), "pipeline_dag")

    # 3. Alertes, avec un filtre sur le niveau rouge
    if want("alertes"):
        ready(page, "/alertes")
        page.locator("tbody tr").first.wait_for()
        shot(page, "alertes")
        page.get_by_role("button", name="Orange").click()
        page.get_by_role("button", name="Jaune").click()
        page.wait_for_timeout(1200)
        shot(page, "alertes_filtre")

    # 4. Contrôles : capacité de 20
    ready(page, "/controles")
    first = page.locator("tbody a[href^='/controles/']").first.inner_text()
    if want("controles"):
        page.get_by_label("Contrôles possibles cette semaine").fill("20")
        page.wait_for_timeout(1200)
        shot(page, "controles")

    # 5. Dossier du n° 1, en Analyste puis en Enquêteur
    if want("dossier_analyste") or want("dossier_enqueteur") or want("dossier_resultat"):
        page.locator(f"a[href='/controles/{first}']").first.click()
        page.get_by_text("Pourquoi ce client est signalé").wait_for()
        page.wait_for_timeout(2500)
        shot(page, "dossier_analyste")
        role(page, "Enquêteur")
        page.get_by_role("button", name="Rédiger la note pour l'enquêteur").click()
        page.get_by_role("button", name="Rédaction en cours…").wait_for(state="detached", timeout=180_000)
        page.get_by_role("button", name="Planifier le contrôle").click()
        page.wait_for_timeout(1200)
        aside = page.get_by_label("Identité et décision")
        shot(aside, "dossier_enqueteur")
        page.get_by_role("button", name="Fraude confirmée").click()
        page.wait_for_timeout(1500)
        shot(aside.locator("#decision-titre").locator("xpath=ancestor::section[1]"), "dossier_resultat")
        print("client du dossier :", first)

    # 6. Exploration : montant perdu
    if want("exploration"):
        ready(page, "/exploration")
        page.get_by_role("button", name="Montant perdu").click()
        page.wait_for_timeout(1500)
        shot(page, "exploration")

    # 7. Gouvernance : qualité, lignage, accès
    ready(page, "/gouvernance")
    if want("qualite"):
        shot(page.locator("#qualite"), "qualite")
    if want("lignage"):
        page.locator("#catalogue button", has_text="silver.readings").first.click()
        page.wait_for_timeout(1000)
        shot(page.locator("#catalogue"), "lignage")
    if want("acces"):
        role(page, "Enquêteur")
        shot(page.locator("#acces"), "acces")

    # 8. Effacement RGPD (définitif)
    if want("effacement"):
        ready(page, "/gouvernance")
        sec = page.locator("#effacement")
        sec.scroll_into_view_if_needed()
        shot(sec, "effacement_refuse")
        role(page, "Responsable RGPD")
        target = sec.locator("input").input_value()
        sec.get_by_role("button", name="Exécuter l'effacement").click()
        page.wait_for_timeout(6000)
        shot(sec, "effacement_en_cours")
        sec.get_by_text("Vérifier le dossier du client").wait_for(timeout=240_000)
        page.wait_for_timeout(1500)
        shot(sec, "effacement_fini")
        sec.get_by_text("Vérifier le dossier du client").click()
        page.get_by_text("Données effacées").wait_for()
        shot(page, "effacement_dossier")
        print("client effacé :", target)

    # 9. Outils
    if want("airflow"):
        page.goto("http://localhost:8081/login/")
        page.fill("#username", "admin")
        page.fill("#password", "admin")
        page.click("input[type=submit], button[type=submit]")
        page.goto("http://localhost:8081/home")
        page.wait_for_timeout(3000)
        shot(page, "airflow")
    if want("mlflow"):
        page.goto("http://localhost:5000/#/models/gridguard-fraud")
        page.wait_for_timeout(5000)
        close = page.get_by_role("button", name="Close")
        if close.count():
            close.first.click()  # annonce « new Model Registry UI »
        page.wait_for_timeout(1500)
        shot(page, "mlflow")
    if want("grafana"):
        page.goto("http://localhost:3001/d/gridguard?orgId=1&kiosk")
        page.wait_for_timeout(10000)
        shot(page, "grafana")
    if want("minio"):
        page.goto("http://localhost:9001/login")
        page.fill("#accessKey", "gridguard")
        page.fill("#secretKey", "gridguard-secret")
        page.click("button[type=submit]")
        page.wait_for_timeout(3000)
        page.goto("http://localhost:9001/browser/lakehouse")
        page.wait_for_timeout(4000)
        shot(page, "minio")

    browser.close()
