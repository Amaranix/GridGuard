"""Découpage des captures réelles en plans : un module de l'application par chapitre.

Les temps sont ceux de la capture (secondes depuis la première image), via les repères (cues)
et les boîtes d'éléments (marks) enregistrés par capture.py.
"""
import render as R
from render import Clip, Still


def app_modules(card, chap):
    A = R.rec("app")
    c, mt = A.c, A.mt
    out = []

    # 01 · Bulletin : l'interface principale
    ch = chap(1)
    out.append(card(1))
    s1_end = min(c("b_alert_in", -1.6), c("bulletin", 13.0))
    out.append(Clip("app", c("bulletin"), s1_end, chapter=ch, trans="slide", xf=0.55,
                    cam=[(c("bulletin", 3.2), (0, 0, 860, 70), 1.0, 1.12, 1.6), (c("bulletin", 7.6), "b_mapbox", 1.1, 1.08)],
                    caps=[(c("bulletin", 0.4), c("bulletin", 3.4), "Bulletin de vigilance", "La situation du réseau de Casablanca, mise à jour en continu"),
                          (c("bulletin", 3.9), c("bulletin", 7.6), "Barre de navigation", "6 écrans · sélecteur de rôle · indicateur « En direct » et horloge simulée"),
                          (c("bulletin", 8.3), None, "Carte des pertes", "Taux de pertes par quartier ; les alertes apparaissent sur la carte")]))
    out.append(Clip("app", c("b_alert_in", -1.6), c("b_hover_red"), chapter=ch, trans="fade", xf=0.4,
                    cam=[(c("b_alert_in", -1.6), "b_feed", 0.0, 1.1, 1.6)],
                    caps=[(c("b_alert_in", -1.2), None, "Alertes en temps réel", "Chaque jour simulé (20 s), la couche speed rescore tous les compteurs")],
                    extra=[(c("b_alert_in"), "ping")]))
    out.append(Clip("app", c("b_hover_red"), c("b_scroll"), chapter=ch, xf=0.4,
                    cam=[(c("b_hover_red"), "b_vig", 0.0, 1.1, 1.6), (c("b_kpi", -0.4), "b_kpi", 0.9, 1.1, 1.6)],
                    caps=[(c("b_hover_red", 0.3), c("b_kpi", -0.3), "Niveaux de vigilance", "Survoler un quartier le met en évidence sur la carte"),
                          (c("b_kpi", 0.2), None, "Indicateurs clés", "Pertes estimées, clients à risque élevé, réussite des contrôles")]))
    out.append(Clip("app", c("b_scroll"), c("b_pause", -0.2), chapter=ch, xf=0.4,
                    cam=[(mt("b_energy"), "b_energy", 0.8, 1.06), (mt("b_prio"), "b_prio", 0.8, 1.06)],
                    caps=[(mt("b_energy", 0.1), mt("b_prio", -0.3), "Énergie injectée et facturée", "L'écart entre les deux courbes mesure les pertes"),
                          (mt("b_prio", 0.2), None, "Priorités de contrôle", "Les clients à visiter en premier, avec leur quartier")]))
    out.append(Clip("app", c("b_pause", -0.2), c("bulletin_end"), chapter=ch, xf=0.4,
                    cam=[(c("b_pause", -0.2), (900, 0, 636, 60), 0.0, 1.12, 1.7)],
                    caps=[(c("b_pause", 0.2), None, "Pause et reprise du direct", "Le flux temps réel peut être suspendu pour analyser une situation")]))

    # 02 · Pipeline
    ch = chap(2)
    out.append(card(2))
    out.append(Clip("app", c("pipeline"), c("p_schema"), chapter=ch, trans="slide", xf=0.55,
                    hl=[(mt("p_counters", 0.6), c("p_schema", -2.4), "p_counters", "Compteurs en direct", False),
                        (c("p_schema", -2.2), c("p_schema"), "p_btn", "Recalcul batch à la demande", False)],
                    caps=[(mt("p_counters", 0.3), None, "Le pipeline en direct", "Débit Kafka, lignes Bronze et Silver, quarantaine, scores Gold")]))
    out.append(Clip("app", c("p_schema"), c("p_dag"), chapter=ch, xf=0.4,
                    cam=[(mt("p_schema", -0.1), "p_schema", 0.9, 1.04)],
                    caps=[(mt("p_schema", 0.2), None, "Du compteur au tableau de bord", "Le chemin des données animé : Kafka, Spark, Delta Lake, API")]))
    out.append(Clip("app", c("p_dag"), c("pipeline_end"), chapter=ch, xf=0.4,
                    cam=[(mt("p_dag", -0.1), "p_dag", 0.9, 1.06)],
                    caps=[(mt("p_dag", 0.2), None, "DAG Airflow gridguard_daily", "L'état de chaque tâche du recalcul batch quotidien")]))

    # 03 · Alertes
    ch = chap(3)
    out.append(card(3))
    out.append(Clip("app", c("alertes"), c("a_district"), chapter=ch, trans="slide", xf=0.55,
                    cam=[(c("a_levels", -0.3), "a_form", 0.9, 1.25, 1.6)],
                    caps=[(c("alertes", 0.8), c("a_levels", -0.2), "Journal des alertes", "Heure, score, client, quartier, tarif et motif de chaque alerte"),
                          (c("a_levels", 0.2), None, "Filtrer par niveau", "Rouge, orange, jaune : un clic pour afficher ou masquer")]))
    out.append(Clip("app", c("a_district"), c("a_reset"), chapter=ch, xf=0.4,
                    cam=[(c("a_district"), "a_form", 0.0, 1.25, 1.6), (c("a_reset", -1.6), "full", 0.8)],
                    caps=[(c("a_district", 0.2), c("a_reset", -1.8), "Par quartier ou par client", "La liste se met à jour à chaque frappe"),
                          (c("a_reset", -1.3), None, "Aucun résultat ?", "Un bouton réinitialise tous les filtres")]))
    out.append(Clip("app", c("a_reset"), c("alertes_end"), chapter=ch, xf=0.4,
                    cam=[(c("a_plan", -0.4), "a_row", 0.9, 1.15, 1.5)],
                    caps=[(c("a_plan", -0.2), None, "Planifier depuis l'alerte", "Le contrôle est ajouté à la tournée en un clic")]))

    # 04 · Contrôles
    ch = chap(4)
    out.append(card(4))
    out.append(Clip("app", c("controles"), c("c_rows"), chapter=ch, trans="slide", xf=0.55,
                    cam=[(c("c_capacity", -0.2), "c_cap", 0.9, 3.0, 1.7), (c("c_rows", -0.9), "full", 0.8)],
                    caps=[(c("controles", 0.8), c("c_capacity", -0.2), "Tournée prioritaire", "Les clients classés par score de risque"),
                          (c("c_capacity", 0.3), None, "Capacité de la semaine", "On saisit le nombre de visites possibles : la tournée s'ajuste")]))
    out.append(Clip("app", c("c_rows"), c("c_district"), chapter=ch, xf=0.4,
                    hl=[(c("c_rows", 0.2), c("c_district", -0.2), "c_rend", None, False)],
                    caps=[(c("c_rows", 0.3), None, "Rendement attendu", "76 % de fraudes trouvées dans les 100 premiers, contre 9 % au hasard")]))
    out.append(Clip("app", c("c_district"), c("controles_end"), chapter=ch, xf=0.4,
                    hl=[(c("c_district", 0.1), c("c_plan", -0.3), "c_minimap", "Où va la tournée", False)],
                    caps=[(c("c_district", 0.3), c("c_plan", -0.3), "Filtrer par quartier", "La mini-carte situe les clients de la tournée"),
                          (c("c_plan", 0.0), None, "Planifier un contrôle", "Le statut passe à « Planifié »")]))

    # 05 · Dossier client
    ch = chap(5)
    out.append(card(5))
    out.append(Clip("app", c("dossier"), c("d_plan"), chapter=ch, trans="slide", xf=0.55,
                    cam=[(c("d_chart", -0.3), "d_chart", 0.9, 1.06), (c("d_reasons", -0.3), "d_reasons", 0.9, 1.06)],
                    caps=[(c("dossier", 0.6), c("d_chart", -0.3), "Dossier client", "Ouvert depuis la tournée : score, quartier, tarif"),
                          (c("d_chart", 0.2), c("d_reasons", -0.3), "180 jours de consommation", "La rupture de consommation saute aux yeux"),
                          (c("d_reasons", 0.2), None, "Pourquoi ce client est signalé", "Les facteurs qui expliquent le score, sans valoir preuve")]))
    out.append(Clip("app", c("d_plan"), c("d_note"), chapter=ch, xf=0.4,
                    cam=[(c("d_plan"), "d_aside", 0.0, 1.05, 1.5)],
                    caps=[(c("d_plan", 0.4), c("d_role", -0.2), "Identité masquée pour l'Analyste", "Planifier est possible ; saisir le résultat est réservé à l'Enquêteur"),
                          (c("d_role", 0.6), None, "Rôle Enquêteur", "Nom, adresse et numéro de compteur deviennent visibles")]))
    out.append(Clip("app", c("d_note"), c("d_note_wait", 1.8), chapter=ch, xf=0.4,
                    cam=[(c("d_note"), "d_aside", 0.0, 1.05, 1.5)],
                    caps=[(c("d_note", 0.2), None, "Note de visite rédigée par IA", "Llama 3.2 tourne en local avec Ollama : aucune donnée ne sort")]))
    out.append(Clip("app", c("d_note_done", -0.6), c("d_result"), chapter=ch, xf=0.35,
                    cam=[(c("d_note_done", -0.6), "d_aside", 0.0, 1.05, 1.5)],
                    caps=[(c("d_note_done", -0.3), None, "Une note prête pour le terrain", "Motif de la visite et points à vérifier sur place")]))
    out.append(Clip("app", c("d_result"), c("dossier_end"), chapter=ch, xf=0.35,
                    cam=[(c("d_result"), "d_aside", 0.0, 1.05, 1.5)],
                    caps=[(c("d_result", 0.3), None, "Résultat du contrôle", "« Fraude confirmée » rejoindra le prochain réentraînement du modèle")]))

    # 06 · Exploration
    ch = chap(6)
    out.append(card(6))
    out.append(Clip("app", c("exploration"), c("e_tariff"), chapter=ch, trans="slide", xf=0.55,
                    caps=[(c("exploration", 0.8), c("e_measures", -0.1), "Cube des pertes", "Quartiers en lignes, mois en colonnes"),
                          (c("e_measures", 0.2), c("e_rows", -0.1), "Trois mesures", "Taux de pertes, énergie perdue ou montant perdu en DH"),
                          (c("e_rows", 0.2), None, "Deux axes", "Analyser par quartier ou par tarif")]))
    out.append(Clip("app", c("e_tariff"), c("e_sql"), chapter=ch, xf=0.4,
                    caps=[(c("e_tariff", 0.2), None, "Filtrer et trier", "Par tarif, puis tri par total ; ligne de totaux incluse")]))
    out.append(Clip("app", c("e_sql"), c("exploration_end"), chapter=ch, xf=0.4,
                    cam=[(mt("e_sql", -0.1), "e_sql", 0.9, 1.08)],
                    caps=[(mt("e_sql", 0.2), None, "La requête Spark SQL générée", "GROUP BY ROLLUP sur la table Gold du cube")]))

    # 07 · Gouvernance
    ch = chap(7)
    out.append(card(7))
    out.append(Clip("app", c("gouvernance"), c("g_catalog"), chapter=ch, trans="slide", xf=0.55,
                    caps=[(c("gouvernance", 0.6), None, "Qualité des données", "Great Expectations : 99,94 % des relevés valides, les rejets vont en quarantaine")]))
    out.append(Clip("app", c("g_catalog"), c("g_access"), chapter=ch, xf=0.4,
                    cam=[(mt("g_catalog", -0.1), "g_catalog", 0.9, 1.04)],
                    caps=[(mt("g_catalog", 0.2), None, "Catalogue et lignage", "Colonnes personnelles signalées ; un clic affiche la lignée d'une table")]))
    out.append(Clip("app", c("g_access"), c("g_erase"), chapter=ch, xf=0.4,
                    cam=[(mt("g_access", -0.1), "g_access", 0.9, 1.08)],
                    caps=[(mt("g_access", 0.2), None, "Accès par rôle", "Changer de rôle déplace la colonne mise en évidence")]))
    out.append(Clip("app", c("g_erase"), c("gouvernance_end"), chapter=ch, xf=0.4,
                    cam=[(mt("g_erase", -0.1), "g_erase", 0.9, 1.04)],
                    caps=[(mt("g_erase", 0.2), None, "Droit à l'effacement", "Article 17 du RGPD et loi 09-08 : réservé au Responsable RGPD")]))
    return out


def erase_stills(chap):
    ch = chap(7)
    return [
        Still("tuto/effacement_en_cours.png", 5.0, chapter=ch, xf=0.45,
              cam=[(0.0, (0.0, 0.0, 1.0, 1.0)), (1.2, (0.26, 0.0, 0.74, 0.62), 1.4)],
              caps=[(0.3, None, "Effacement en 6 étapes", "Demande vérifiée, puis suppression couche par couche : Bronze, Silver, Gold")]),
        Still("tuto/effacement_fini.png", 5.0, chapter=ch, xf=0.45,
              cam=[(0.0, (0.0, 0.0, 1.0, 1.0)), (1.2, (0.26, 0.36, 0.74, 0.46), 1.4)],
              caps=[(0.3, None, "Historique Delta purgé", "VACUUM sur 12 tables, puis consignation au journal des effacements")]),
        Still("tuto/effacement_dossier.png", 4.5, chapter=ch, xf=0.45,
              cam=[(0.0, (0.1, 0.0, 0.8, 0.62))],
              caps=[(0.3, None, "« Données effacées »", "Le client a disparu des alertes, de la tournée et des scores")]),
    ]


def tools(card, chap):
    ch = chap(8)
    out = [card(8),
           Still("slides/architecture.png", 15.0, chapter=ch, trans="slide", xf=0.55,
                 cam=[(3.6, (0.0, 0.04, 0.44, 0.92)), (7.4, (0.43, 0.04, 0.27, 0.92)), (11.2, (0.73, 0.04, 0.27, 0.92))],
                 caps=[(0.4, 3.6, "Architecture Lambda", "Une couche temps réel et une couche batch, servies par une même API"),
                       (4.2, 7.4, "Ingestion", "Simulateur de compteurs et CDC Debezium sur PostgreSQL vers Apache Kafka"),
                       (8.0, 11.2, "Traitement", "Spark Streaming et Spark batch orchestré par Airflow ; Delta Lake sur MinIO"),
                       (11.8, None, "Service et MLOps", "FastAPI, tableau de bord Next.js, MLflow, Prometheus et Grafana")])]
    a = R.rec("airflow")
    click = a.clicks[0][0]
    out.append(Clip("airflow", a.len - 5.2, a.len - 0.2, chapter=ch, xf=0.4,
                    cam=[(a.len - 5.2, (15, 250, 700, 340), 0.0, 1.12, 1.7), (a.len - 3.4, (400, 470, 1090, 220), 1.1)],
                    caps=[(a.len - 4.9, None, "Apache Airflow · DAG gridguard_daily", "Silver, features, scoring, cube et maintenance ; 4 DAG au total")]))
    m = R.rec("mlflow")
    out.append(Clip("mlflow", 0.3, min(m.len, 5.3), chapter=ch, xf=0.4,
                    cam=[(0.3, (0, 120, 1536, 300), 0.0, 1.05, 1.5)],
                    caps=[(0.5, None, "MLflow", "Registre de modèles : la version « champion » est celle servie en production")]))
    mi = R.rec("minio")
    out.append(Clip("minio", max(0.3, mi.clicks[0][0] - 1.0), mi.len - 0.3, speed=1.3, chapter=ch, xf=0.4,
                    caps=[(mi.clicks[0][0] - 0.7, None, "Lakehouse Delta Lake sur MinIO", "Couches Bronze, Silver et Gold, journal de transactions _delta_log")]))
    g = R.rec("grafana")
    out.append(Clip("grafana", 0.2, g.len - 0.3, chapter=ch, xf=0.4, cursor=False,
                    cam=[(0.2, (0, 30, 1536, 300), 0.0, 1.0, 1.6), (3.0, (0, 420, 1536, 420), 2.5, 1.0, 1.6)],
                    caps=[(0.4, None, "Supervision Prometheus et Grafana", "Débit Kafka, volumétrie du lakehouse, qualité, modèle champion")]))
    out.append(Clip("apidocs", 0.2, R.rec("apidocs").len - 0.2, chapter=ch, xf=0.4,
                    caps=[(0.4, None, "API REST FastAPI", "Documentée en OpenAPI : snapshot, flux SSE, contrôles, RGPD, batch")]))
    return out


def modules(card, chap):
    out = []
    if (R.REC / "app" / "index.json").exists():
        out += app_modules(card, chap)
        out += erase_stills(chap)
    out += tools(card, chap)
    out[0].section = ("modules", 2)
    return out
