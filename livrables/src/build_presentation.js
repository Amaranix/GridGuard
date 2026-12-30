// Génère livrables/Presentation_GridGuard.pptx (16 diapositives).
// Usage : node build_presentation.js <dossier node_modules contenant pptxgenjs> <chemin apply_theme.js>
const path = require("path");
const pptxgen = require(path.join(process.argv[2], "pptxgenjs"));
const { applyTheme } = require(process.argv[3]);

const IMG = path.join(__dirname, "img");
const OUT = path.join(__dirname, "..", "Presentation_GridGuard.pptx");
const THEME = {
  name: "GridGuard EMSI", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "1C2321", lt1: "FFFFFF", dk2: "17212B", lt2: "EFF5F1", accent1: "0B8A3E", accent2: "E8742A",
            accent3: "B3261E", accent4: "F2C230", accent5: "1D5FA8", accent6: "8C99A5", hlink: "1D5FA8", folHlink: "5B6662" },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.author = "AMRANI Ismail, LAMZOURI Ishak";
pres.company = "EMSI Centre";
pres.title = "GridGuard : détection de la fraude électrique";
const C = pres.SchemeColor;

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "CONTENU", background: { color: C.background1 },
  objects: [
    { image: { x: 11.75, y: 6.88, w: 1.15, h: 0.52, path: path.join(IMG, "emsi.png") } },
    { text: { text: "GridGuard · Module Processus Décisionnel BigData · EMSI Centre 5IIR AI/DATA",
              options: { x: 0.6, y: 6.98, w: 8, h: 0.3, fontSize: 10, color: C.accent6, margin: 0 } } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontSize: 32, bold: true,
                                color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 11.0, y: 6.98, w: 0.6, h: 0.3, fontSize: 10, color: C.accent6, align: "right" },
});
pres.defineSlideMaster({
  title: "SOMBRE", background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.3, w: 11.7, h: 1.4, fontSize: 54, bold: true,
                                color: C.background1, align: "left", margin: 0 }, text: "" } },
  ],
});

// ---------- helpers ----------
const card = (s, x, y, w, h, fill, name) =>
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || C.background2 },
    line: { color: fill || C.background2 }, objectName: name || "carte" });
const txt = (s, text, o) => s.addText(text, { isTextBox: true, margin: 0, fontSize: 14, color: C.text1, valign: "top", ...o });
const dot = (s, x, y, n, fill) => { // motif : numéro dans un cercle vert
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color: fill || C.accent1 }, line: { color: fill || C.accent1 }, objectName: "pastille" });
  txt(s, String(n), { x, y, w: 0.5, h: 0.5, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle" });
};
const stat = (s, x, y, w, big, label, color) => {
  txt(s, big, { x, y, w, h: 0.75, fontSize: 40, bold: true, color: color || C.accent1 });
  txt(s, label, { x, y: y + 0.78, w, h: 0.6, fontSize: 13, color: C.text1 });
};
const img = (s, file, x, y, w, h, alt) => s.addImage({ path: path.join(IMG, file), x, y, w, h, altText: alt });
const slide = (section, title, notes) => {
  const s = pres.addSlide({ masterName: "CONTENU", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
  return s;
};
const tableOpts = (o) => ({ fontSize: 13, color: C.text1, border: { type: "solid", pt: 0.75, color: "D3DAD6" }, margin: 0.06, valign: "middle", ...o });
const head = (cells) => cells.map((t) => ({ text: t, options: { bold: true, fill: { color: C.background2 } } }));

// =========================================================== 1. Titre
pres.addSection({ title: "Ouverture" });
{
  const s = pres.addSlide({ masterName: "SOMBRE", sectionTitle: "Ouverture" });
  card(s, 0.8, 0.6, 2.9, 1.3, C.background1, "fond logo");
  img(s, "emsi.png", 0.9, 0.67, 2.7, 1.21, "Logo EMSI");
  txt(s, "MODULE PROCESSUS DÉCISIONNEL BIGDATA · 5IIR AI/DATA · GROUPE G3", { x: 0.8, y: 2.0, w: 11.7, h: 0.35, fontSize: 14, bold: true, color: C.accent4, charSpacing: 2 });
  s.addText("GridGuard", { placeholder: "title" });
  txt(s, "Une plateforme Big Data qui dit aux équipes de contrôle quels compteurs visiter en priorité pour trouver la fraude électrique",
    { x: 0.8, y: 3.75, w: 10.5, h: 0.95, fontSize: 20, color: C.background1 });
  const band = [C.accent1, C.accent4, C.accent2, C.accent3];
  band.forEach((c, i) => s.addShape(pres.shapes.RECTANGLE, { x: 0.8 + i * 0.55, y: 4.95, w: 0.55, h: 0.1, fill: { color: c }, line: { color: c }, objectName: "vigilance" }));
  txt(s, "Réalisé par  AMRANI Ismail · LAMZOURI Ishak", { x: 0.8, y: 5.55, w: 7, h: 0.4, fontSize: 16, color: C.background1, bold: true });
  txt(s, "Encadré par  Mme Fadwa FATHI", { x: 0.8, y: 5.95, w: 7, h: 0.4, fontSize: 16, color: C.background1 });
  txt(s, "EMSI Centre · Année universitaire 2026 – 2027", { x: 0.8, y: 6.6, w: 7, h: 0.35, fontSize: 13, color: C.accent6 });
  s.addNotes("Présentation du binôme et du sujet : détection des pertes non techniques sur un réseau basse tension marocain.");
}

// =========================================================== 2. Contexte
pres.addSection({ title: "Contexte et objectifs" });
{
  const s = slide("Contexte et objectifs", "Le problème : l'électricité consommée mais jamais facturée",
    "Pertes non techniques : branchements illicites, compteurs trafiqués. Le contrôle au hasard est inefficace. D'où un problème de classement, mesuré par la précision des k premiers.");
  [["≈ 1 Md DH", "coût annuel estimé du vol d'électricité pour l'ONEE", C.accent3],
   ["8,6 %", "seulement des contrôles au hasard trouvent une fraude (jeu SGCC)", C.accent2],
   ["½ journée", "mobilisée par une équipe pour un seul contrôle sur place", C.accent1]].forEach(([b, l, c], i) => {
    card(s, 0.6, 1.5 + i * 1.75, 4.6, 1.55);
    stat(s, 0.85, 1.62 + i * 1.75, 4.2, b, l, c);
  });
  card(s, 5.6, 1.5, 7.1, 2.3, C.text2, "question");
  txt(s, "La question décisionnelle", { x: 5.9, y: 1.7, w: 6.5, h: 0.4, fontSize: 14, bold: true, color: C.accent4 });
  txt(s, "« Avec N visites cette semaine, quels compteurs contrôler pour trouver le plus de fraudes, et quels quartiers surveiller ? »",
    { x: 5.9, y: 2.15, w: 6.5, h: 1.5, fontSize: 20, italic: true, color: C.background1 });
  txt(s, [
    { text: "Classer, pas classifier : ", options: { bold: true } }, { text: "l'indicateur clé est la précision des k premiers clients.", options: { breakLine: true } },
    { text: "Voir ", options: { bold: true } }, { text: "où se concentrent les pertes (quartier, mois, tarif).", options: { breakLine: true } },
    { text: "Réagir ", options: { bold: true } }, { text: "en quelques secondes quand un compteur change de comportement.", options: { breakLine: true } },
    { text: "Apprendre ", options: { bold: true } }, { text: "des résultats des contrôles pour améliorer le modèle." },
  ], { x: 5.6, y: 4.1, w: 7.1, h: 2.5, fontSize: 16, paraSpaceAfter: 8 });
}

// =========================================================== 3. Exigences
{
  const s = slide("Contexte et objectifs", "Huit exigences du cahier des charges, huit réponses",
    "Chaque exigence du module a une réponse concrète et démontrable dans la plateforme.");
  const items = [
    ["Flux ou CDC", "Kafka + Debezium sur PostgreSQL"], ["Lakehouse et qualité", "Delta Lake médaillon, Great Expectations"],
    ["Analyse OLAP", "Cube Spark SQL quartier × mois × tarif"], ["Machine learning", "3 modèles Spark MLlib comparés"],
    ["Orchestration", "4 DAG Airflow, pool et reprises"], ["MLOps", "MLflow : suivi, registre, alias champion"],
    ["Visualisation", "Application Next.js 6 écrans, Grafana"], ["Gouvernance", "RBAC, pseudonymisation, effacement RGPD"],
  ];
  items.forEach(([t, d], i) => {
    const x = 0.6 + (i % 4) * 3.07, y = 1.5 + Math.floor(i / 4) * 2.65;
    card(s, x, y, 2.85, 2.4);
    dot(s, x + 0.25, y + 0.25, i + 1);
    txt(s, t, { x: x + 0.25, y: y + 0.95, w: 2.4, h: 0.45, fontSize: 17, bold: true, color: C.text2 });
    txt(s, d, { x: x + 0.25, y: y + 1.45, w: 2.4, h: 0.85, fontSize: 14 });
  });
}

// =========================================================== 4. Architecture
pres.addSection({ title: "Architecture et technologies" });
{
  const s = slide("Architecture et technologies", "Une architecture Lambda en trois couches",
    "Lambda plutôt que Kappa : historique fourni en fichier, profil long par client, réentraînement sur la vue complète. Duplication de logique évitée par une bibliothèque de features partagée.");
  card(s, 0.6, 1.45, 8.6, 4.2, C.background1, "cadre");
  img(s, "slides/architecture.png", 0.65, 1.5, 8.5, 3.96, "Architecture Lambda de GridGuard");
  [["Batch", "Airflow recalcule chaque nuit Silver, features, scores et cube sur tout l'historique."],
   ["Speed", "Spark Structured Streaming rescore 42 368 clients à chaque journée de relevés."],
   ["Service", "FastAPI fusionne les deux vues : le score le plus récent l'emporte."]].forEach(([t, d], i) => {
    card(s, 9.5, 1.45 + i * 1.45, 3.2, 1.3);
    txt(s, t, { x: 9.7, y: 1.55 + i * 1.45, w: 2.9, h: 0.35, fontSize: 16, bold: true, color: C.accent1 });
    txt(s, d, { x: 9.7, y: 1.9 + i * 1.45, w: 2.9, h: 0.8, fontSize: 13 });
  });
  txt(s, "Pourquoi Lambda : l'historique arrive en fichier, le profil d'un client se calcule sur 3 ans, et une bibliothèque de features unique évite la double logique.",
    { x: 0.6, y: 5.85, w: 12.1, h: 0.7, fontSize: 15, italic: true, color: C.text2 });
}

// =========================================================== 5. Technologies
{
  const s = slide("Architecture et technologies", "Une pile 100 % open source, 16 services Docker",
    "Chaque choix est justifié dans le chapitre 2 du rapport. Contrainte forte : tout tient dans 8 Go de mémoire Docker.");
  const groups = [
    ["Ingestion", "Apache Kafka 3.8 (KRaft)\nDebezium 2.7 (CDC, WAL)"],
    ["Stockage", "MinIO (compatible S3)\nDelta Lake 3.2 (ACID, time travel)"],
    ["Qualité et calcul", "Great Expectations 1.3\nApache Spark 3.5 (SQL, Streaming, MLlib)"],
    ["Orchestration et MLOps", "Apache Airflow 2.10\nMLflow 2.17 (registre, alias)"],
    ["Service et restitution", "FastAPI + delta-rs, SSE\nNext.js 16, Prometheus, Grafana 11"],
    ["IA locale et déploiement", "Ollama, Llama 3.2 3B\nDocker Compose, 16 services"],
  ];
  groups.forEach(([t, d], i) => {
    const x = 0.6 + (i % 3) * 4.1, y = 1.5 + Math.floor(i / 3) * 2.6;
    card(s, x, y, 3.85, 2.35);
    dot(s, x + 0.25, y + 0.25, i + 1, [C.accent1, C.accent5, C.accent1, C.accent5, C.accent1, C.accent5][i]);
    txt(s, t, { x: x + 0.9, y: y + 0.28, w: 2.8, h: 0.45, fontSize: 17, bold: true, color: C.text2, valign: "middle" });
    txt(s, d, { x: x + 0.25, y: y + 1.0, w: 3.4, h: 1.2, fontSize: 15, paraSpaceAfter: 4 });
  });
}

// =========================================================== 6. Ingestion
pres.addSection({ title: "Réalisation" });
{
  const s = slide("Réalisation", "Trois voies d'entrée vers un lakehouse médaillon",
    "SGCC : 42 372 compteurs, 1 034 jours, 8,6 % de fraudeurs, transposé dans 16 quartiers de Casablanca. Debezium lit le WAL : insertions, mises à jour et suppressions deviennent des événements.");
  [["Batch", "SGCC (CSV 175 Mo) : 30,1 M relevés réels déposés en Bronze, partitionnés par mois"],
   ["Flux", "Simulateur → Kafka : ≈ 2 000 relevés/s, une journée simulée toutes les 20 s"],
   ["CDC", "PostgreSQL → Debezium : clients, contrôles et suppressions RGPD en temps réel"]].forEach(([t, d], i) => {
    card(s, 0.6, 1.5 + i * 1.7, 4.3, 1.5);
    dot(s, 0.8, 1.68 + i * 1.7, i + 1);
    txt(s, t, { x: 1.45, y: 1.7 + i * 1.7, w: 3.2, h: 0.45, fontSize: 17, bold: true, color: C.text2, valign: "middle" });
    txt(s, d, { x: 0.8, y: 2.25 + i * 1.7, w: 3.9, h: 0.7, fontSize: 13 });
  });
  card(s, 5.2, 1.5, 7.5, 4.85, C.background1, "cadre");
  img(s, "slides/medallion.png", 5.25, 1.6, 7.4, 3.78, "Flux Bronze, Silver, Gold");
  txt(s, "Bronze : brut, en ajout seul · Silver : validé, pseudonymisé · Gold : features, scores, alertes, cube",
    { x: 5.2, y: 5.55, w: 7.5, h: 0.7, fontSize: 14, italic: true, color: C.text2 });
}

// =========================================================== 7. Qualité
{
  const s = slide("Réalisation", "Une porte qualité avant toute écriture en Silver",
    "Gravité bloquante : quarantaine. Gravité alerte : mesurée sans bloquer. Plus de 5 % d'échecs bloquants arrête le DAG. Leçon : l'unicité était bloquante et 6,2 M doublons Kafka ont arrêté le pipeline ; c'est devenu une alerte avec dédoublonnage.");
  const rows = [
    head(["Attente Great Expectations", "Gravité", "Échecs", "Résultat"]),
    ["meter_id, reading_date non nuls", "bloquante", "0", "réussie"],
    ["kWh entre 0 et 500", "bloquante", "29 590", "quarantaine"],
    ["Unicité (compteur, jour)", "alerte", "12,3 M", "dédoublonnés"],
    ["customer_hash connu", "alerte", "73", "compteurs effacés"],
    ["customer_id ^C-[0-9A-F]{6}$", "bloquante", "0", "réussie"],
    ["Moyenne kWh entre 3 et 25", "alerte", "—", "réussie"],
  ];
  s.addTable(rows, tableOpts({ x: 0.6, y: 1.5, w: 7.6, colW: [3.5, 1.3, 1.1, 1.7], rowH: 0.5 }));
  txt(s, "Dernier lot : 45 991 727 relevés et 42 371 clients contrôlés", { x: 0.6, y: 5.2, w: 7.6, h: 0.4, fontSize: 13, italic: true, color: C.accent6 });
  card(s, 8.6, 1.5, 4.1, 4.85);
  stat(s, 8.9, 1.7, 3.6, "99,94 %", "des relevés passent les règles bloquantes");
  stat(s, 8.9, 3.25, 3.6, "29 663", "lignes en quarantaine, avec leur motif", C.accent2);
  stat(s, 8.9, 4.8, 3.6, "> 5 %", "d'échecs bloquants : le DAG s'arrête", C.accent3);
}

// =========================================================== 8. Cube
{
  const s = slide("Réalisation", "Le cube des pertes : où et quand perd-on de l'énergie ?",
    "GROUP BY CUBE calcule tous les sous-totaux en une passe ; grouping_id distingue les niveaux. L'écart est mesuré : injecté moins facturé, pas saisi à la main.");
  const d = [["Hay Mohammadi", 19.6], ["Sidi Moumen", 19.6], ["Ben M'Sick", 16.4], ["Sidi Bernoussi", 15.5], ["Sbata", 15.5], ["Moulay Rachid", 15.3],
             ["Aïn Sebaâ", 14.0], ["Al Fida", 13.4], ["Hay Hassani", 12.6], ["Oulfa", 11.4], ["Aïn Chock", 11.3], ["Mers Sultan", 10.2],
             ["Sidi Belyout", 9.6], ["Anfa", 8.5], ["Bourgogne", 8.4], ["Maârif", 7.3]].reverse();
  s.addChart(pres.charts.BAR, [{ name: "Taux de pertes (%)", labels: d.map((r) => r[0]), values: d.map((r) => r[1]) }], {
    x: 0.6, y: 1.4, w: 6.6, h: 5.3, barDir: "bar", chartColors: [HEX.accent3], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.0", dataLabelFontSize: 10, dataLabelColor: HEX.dk1, showLegend: false,
    showTitle: true, title: "Taux de pertes par quartier, % (pertes techniques comprises)", titleFontSize: 13, titleColor: HEX.dk1, titleFontFace: "+mn-lt",
    catAxisLabelFontSize: 10, catAxisLabelColor: HEX.dk1, catAxisLabelFontFace: "+mn-lt", valAxisHidden: true,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, dataLabelFontFace: "+mn-lt", barGapWidthPct: 40,
  });
  card(s, 7.6, 1.5, 5.1, 2.45, C.text2, "code");
  txt(s, "SELECT district_id, month, tariff,\n  SUM(injected) - SUM(billed) AS lost_kwh,\n  grouping_id(...) AS grouping_level\nFROM daily\nGROUP BY CUBE (district_id, month, tariff)",
    { x: 7.85, y: 1.7, w: 4.7, h: 2.1, fontFace: "Courier New", fontSize: 13, color: C.background1 });
  txt(s, [
    { text: "3 dimensions : ", options: { bold: true } }, { text: "quartier, mois, tarif", options: { breakLine: true } },
    { text: "4 mesures : ", options: { bold: true } }, { text: "MWh injectés, facturés, perdus, dirhams", options: { breakLine: true } },
    { text: "2 788 cellules ", options: { bold: true } }, { text: "avec tous les sous-totaux", options: { breakLine: true } },
    { text: "L'est populaire perd 2 à 3 fois plus que le centre-ouest." },
  ], { x: 7.6, y: 4.2, w: 5.1, h: 2.4, fontSize: 15, paraSpaceAfter: 6 });
}

// =========================================================== 9. Airflow
{
  const s = slide("Réalisation", "Orchestration Airflow sous contrainte de 8 Go",
    "Chaque tâche est un conteneur Spark éphémère. Trois mécanismes nés des tests : pool à une place, pause de la couche speed, garde skip_if_late contre le rattrapage au démarrage de Docker.");
  card(s, 0.6, 1.45, 12.1, 1.55, C.background1, "cadre");
  img(s, "slides/dag.png", 0.7, 1.5, 11.9, 1.28, "DAG gridguard_daily");
  [["Pool spark à une place", "Un seul job Spark batch à la fois ; l'effacement RGPD passe dans un autre pool et n'attend jamais."],
   ["Pause de la couche speed", "Le batch suspend streaming et simulateur puis les relance, même en cas d'échec (all_done)."],
   ["Pas de rattrapage", "skip_if_late ignore une exécution qui démarre plus d'une heure après son créneau."]].forEach(([t, d], i) => {
    card(s, 0.6 + i * 3.0, 3.3, 2.8, 3.2);
    dot(s, 0.8 + i * 3.0, 3.5, i + 1);
    txt(s, t, { x: 0.8 + i * 3.0, y: 4.1, w: 2.4, h: 0.7, fontSize: 16, bold: true, color: C.text2 });
    txt(s, d, { x: 0.8 + i * 3.0, y: 4.85, w: 2.4, h: 1.55, fontSize: 13 });
  });
  s.addTable([head(["Tâche (DAG quotidien)", "Durée"]), ["silver_quality_gate", "15 min 10"], ["gold_features", "6 min 24"],
    ["gold_score", "2 min 19"], ["gold_loss_cube", "2 min 41"], ["ingest_sgcc (bootstrap)", "8 min 50"]],
    tableOpts({ x: 9.7, y: 3.3, w: 3.0, colW: [1.95, 1.05], rowH: 0.5, fontSize: 12 }));
}

// =========================================================== 10. ML
pres.addSection({ title: "Modèle et temps réel" });
{
  const s = slide("Modèle et temps réel", "Le modèle trouve 76 fraudeurs dans ses 100 premiers clients",
    "Trois modèles MLlib, jeu de test de 8 342 clients. Sélection par AUC PR (classe rare). L'alias champion est résolu au chargement : promotion sans redéploiement. v1 sans profil long : AUC 0,712, 50 % au top 100.");
  s.addChart(pres.charts.BAR, [{ name: "Précision top 100 (%)", labels: ["GBT (champion)", "Random Forest", "Régression log.", "Hasard"], values: [76, 67, 55, 8.6] }], {
    x: 0.6, y: 1.4, w: 6.3, h: 3.4, barDir: "col", chartColors: [HEX.accent1, HEX.accent2, HEX.accent6, HEX.accent3], showValue: true,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "General\" %\"", dataLabelFontSize: 13, dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt", showLegend: false,
    showTitle: true, title: "Part de fraudeurs parmi les 100 clients les mieux classés", titleFontSize: 13, titleColor: HEX.dk1, titleFontFace: "+mn-lt",
    catAxisLabelFontSize: 12, catAxisLabelColor: HEX.dk1, catAxisLabelFontFace: "+mn-lt", valAxisHidden: true, valAxisMaxVal: 90,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, barGapWidthPct: 50,
  });
  s.addTable([head(["Modèle", "AUC ROC", "AUC PR", "Top 1 000"]),
    [{ text: "GBT", options: { bold: true, color: C.accent1 } }, { text: "0,800", options: { bold: true } }, { text: "0,383", options: { bold: true } }, "33,6 %"],
    ["Random Forest", "0,779", "0,329", "31,1 %"], ["Régression log.", "0,730", "0,267", "25,8 %"], ["Hasard", "0,500", "0,086", "8,6 %"]],
    tableOpts({ x: 7.3, y: 1.5, w: 5.4, colW: [1.95, 1.15, 1.15, 1.15], rowH: 0.48, align: "left" }));
  card(s, 7.3, 4.1, 5.4, 0.85, C.text2, "gain");
  txt(s, [{ text: "× 8,8 ", options: { bold: true, fontSize: 24, color: C.accent4 } }, { text: "fraudes trouvées à effort de contrôle égal", options: { fontSize: 15, color: C.background1 } }],
    { x: 7.5, y: 4.15, w: 5.1, h: 0.75, valign: "middle" });
  card(s, 0.6, 5.1, 12.1, 1.55, C.background1, "cadre");
  img(s, "slides/ml_chain.png", 1.2, 5.12, 8.4, 1.53, "Chaîne d'entraînement et de promotion");
  txt(s, "Les résultats saisis par les enquêteurs remplacent les étiquettes SGCC au réentraînement du dimanche.",
    { x: 9.8, y: 5.3, w: 2.9, h: 1.2, fontSize: 13, italic: true, color: C.text2 });
}

// =========================================================== 11. Temps réel
{
  const s = slide("Modèle et temps réel", "Du relevé à l'alerte en quelques secondes",
    "La couche speed garde une fenêtre de 372 jours en mémoire (60 Mo), calcule les features avec la même bibliothèque que le batch, et publie au plus 12 alertes par journée. L'API pousse les alertes en SSE.");
  card(s, 0.6, 1.45, 7.6, 5.2, C.background1, "cadre");
  img(s, "slides/speed_seq.png", 0.65, 1.6, 7.5, 3.46, "Séquence de scoring temps réel");
  txt(s, "Une requête Spark Structured Streaming sur 4 topics, déclenchée toutes les 3 s, avec point de reprise dans MinIO.",
    { x: 0.6, y: 5.35, w: 7.6, h: 0.8, fontSize: 14, italic: true, color: C.text2 });
  [["5 – 10 s", "pour rescorer les 42 368 clients d'une journée"], ["≈ 2 000/s", "relevés reçus par la couche speed"],
   ["219 ms", "pour charger l'écran principal depuis l'API"], ["SSE", "alertes poussées au navigateur sans rechargement"]].forEach(([b, l], i) => {
    card(s, 8.6, 1.45 + i * 1.32, 4.1, 1.18);
    txt(s, b, { x: 8.85, y: 1.53 + i * 1.32, w: 3.6, h: 0.55, fontSize: 28, bold: true, color: C.accent1 });
    txt(s, l, { x: 8.85, y: 2.1 + i * 1.32, w: 3.6, h: 0.45, fontSize: 13 });
  });
}

// =========================================================== 12. Restitution
pres.addSection({ title: "Restitution, sécurité, résultats" });
{
  const s = slide("Restitution, sécurité, résultats", "Un « bulletin météo des pertes » pour les métiers",
    "Six écrans : Bulletin, Pipeline, Alertes, Contrôles, Exploration, Gouvernance. Couleurs de vigilance constantes. Démonstration en direct après la présentation.");
  img(s, "tuto/bulletin.png", 0.6, 1.45, 5.95, 3.72, "Écran Bulletin");
  img(s, "tuto/controles.png", 6.75, 1.45, 5.95, 3.72, "Écran Contrôles");
  txt(s, "Bulletin : carte des pertes du mois, vigilance par quartier, alertes en direct", { x: 0.6, y: 5.25, w: 5.95, h: 0.45, fontSize: 12, italic: true, color: C.accent6 });
  txt(s, "Contrôles : tournée priorisée et rendement attendu comparé au hasard", { x: 6.75, y: 5.25, w: 5.95, h: 0.45, fontSize: 12, italic: true, color: C.accent6 });
  ["Bulletin", "Pipeline", "Alertes", "Contrôles", "Exploration", "Gouvernance"].forEach((t, i) => {
    card(s, 0.6 + i * 2.03, 5.9, 1.85, 0.6, i === 0 || i === 3 ? C.accent1 : C.background2, "écran");
    txt(s, t, { x: 0.6 + i * 2.03, y: 5.9, w: 1.85, h: 0.6, fontSize: 14, bold: true, align: "center", valign: "middle",
      color: i === 0 || i === 3 ? C.background1 : C.text2 });
  });
}

// =========================================================== 13. Sécurité
{
  const s = slide("Restitution, sécurité, résultats", "Sécurité et RGPD : du rôle à l'effacement effectif",
    "Loi 09-08 (CNDP) et RGPD. Matrice appliquée côté serveur. Effacement : PostgreSQL, propagation CDC, DELETE sur 12 tables, VACUUM 0 h pour empêcher le time travel. Limites assumées : en-tête X-Role, secrets en clair, pas de TLS.");
  const y = (t) => ({ text: t, options: { bold: true, color: C.accent1 } });
  const n = (t) => ({ text: t, options: { color: C.accent6 } });
  s.addTable([head(["Ressource", "Analyste", "Enquêteur", "Data eng.", "RGPD"]),
    ["Scores et raisons", "lecture", "lecture", "lecture", "lecture"],
    ["Identité, adresse", n("—"), "lecture", n("—"), "lecture"],
    ["Résultat de contrôle", "lecture", y("écriture"), n("—"), "lecture"],
    ["Tables Bronze", n("—"), n("—"), y("écriture"), "lecture"],
    ["Effacement", n("—"), n("—"), n("—"), y("écriture")]],
    tableOpts({ x: 0.6, y: 1.5, w: 6.9, colW: [2.1, 1.2, 1.2, 1.2, 1.2], rowH: 0.5 }));
  txt(s, [
    { text: "SHA-256 salé ", options: { bold: true } }, { text: "dès Silver, identités isolées", options: { breakLine: true } },
    { text: "Requêtes paramétrées, ", options: { bold: true } }, { text: "entrées validées", options: { breakLine: true } },
    { text: "LLM local : ", options: { bold: true } }, { text: "aucune donnée ne sort" },
  ], { x: 0.6, y: 4.75, w: 6.9, h: 1.3, fontSize: 15, paraSpaceAfter: 6 });
  txt(s, "Limites assumées : rôle par en-tête (SSO en production), secrets en clair, pas de TLS.",
    { x: 0.6, y: 6.1, w: 6.9, h: 0.5, fontSize: 12, italic: true, color: C.accent3 });
  card(s, 7.9, 1.5, 4.8, 5.1);
  txt(s, "Droit à l'effacement, de bout en bout", { x: 8.15, y: 1.65, w: 4.3, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
  ["Suppression dans PostgreSQL", "Propagation par Debezium (op = d)", "DELETE dans 12 tables Delta", "VACUUM 0 h : historique purgé"].forEach((t, i) => {
    dot(s, 8.15, 2.3 + i * 0.75, i + 1);
    txt(s, t, { x: 8.8, y: 2.3 + i * 0.75, w: 3.7, h: 0.5, fontSize: 15, valign: "middle" });
  });
  stat(s, 8.15, 5.3, 4.3, "71 s", "pour une personne, flux en marche");
}

// =========================================================== 14. Tests
{
  const s = slide("Restitution, sécurité, résultats", "Tests et résultats mesurés",
    "12 tests fonctionnels de bout en bout, tous conformes. 11 tests de sécurité : 10 exécutés contre l'API, 1 vérifié par revue de code. Les tests d'endurance ont révélé les problèmes de mémoire et de concurrence corrigés.");
  [["12 / 12", "tests fonctionnels de bout en bout conformes"], ["11 / 11", "tests de sécurité et d'accès conformes (403, 400, 404)"],
   ["0,80", "AUC ROC du modèle champion"], ["99,94 %", "des relevés passent la porte qualité"]].forEach(([b, l], i) => {
    card(s, 0.6 + i * 3.07, 1.5, 2.85, 1.75);
    stat(s, 0.8 + i * 3.07, 1.62, 2.5, b, l);
  });
  s.addTable([head(["Problème rencontré", "Cause", "Correction"]),
    ["Pipeline arrêté par 6,2 M doublons", "Kafka livre « au moins une fois »", "Unicité en alerte, dédoublonnage"],
    ["Conteneurs tués, DNS en échec", "Batch et speed dans 8 Go", "Pool à 1 place, pause speed"],
    ["Conflit pendant un effacement", "Streaming écrit en même temps", "DELETE mois par mois, reprise"],
    ["Recalcul au démarrage de Docker", "Rattrapage Airflow", "Tâche skip_if_late"]],
    tableOpts({ x: 0.6, y: 3.55, w: 12.1, colW: [4.2, 3.9, 4.0], rowH: 0.55, fontSize: 14 }));
}

// =========================================================== 15. Conclusion
pres.addSection({ title: "Conclusion" });
{
  const s = pres.addSlide({ masterName: "SOMBRE", sectionTitle: "Conclusion" });
  txt(s, "Conclusion et perspectives", { x: 0.8, y: 0.6, w: 11.7, h: 0.9, fontSize: 40, bold: true, color: C.background1 });
  txt(s, "Bilan", { x: 0.8, y: 1.8, w: 5.5, h: 0.45, fontSize: 20, bold: true, color: C.accent4 });
  txt(s, [
    { text: "Chaîne complète : flux et CDC, lakehouse, qualité, cube, ML, MLOps, restitution", options: { bullet: true, breakLine: true } },
    { text: "Gain mesuré : 8,8 fois plus de fraudes à effort égal", options: { bullet: true, breakLine: true } },
    { text: "Effacement RGPD effectif dans toutes les couches", options: { bullet: true, breakLine: true } },
    { text: "16 services tenus dans 8 Go grâce à l'orchestration", options: { bullet: true } },
  ], { x: 0.8, y: 2.35, w: 5.6, h: 3.8, fontSize: 17, color: C.background1, paraSpaceAfter: 10 });
  txt(s, "Perspectives", { x: 7.0, y: 1.8, w: 5.5, h: 0.45, fontSize: 20, bold: true, color: C.accent4 });
  txt(s, [
    { text: "Données réelles d'un distributeur marocain", options: { bullet: true, breakLine: true } },
    { text: "Modèle profond sur la série brute, détection d'anomalies", options: { bullet: true, breakLine: true } },
    { text: "Spark sur Kubernetes, état de streaming distribué", options: { bullet: true, breakLine: true } },
    { text: "SSO, secrets externalisés, TLS, journal d'accès", options: { bullet: true } },
  ], { x: 7.0, y: 2.35, w: 5.6, h: 3.8, fontSize: 17, color: C.background1, paraSpaceAfter: 10 });
  s.addNotes("Bilan en une phrase : la plateforme répond à la question décisionnelle avec un gain mesuré, et couvre toutes les exigences du module.");
}

// =========================================================== 16. Merci
{
  const s = pres.addSlide({ masterName: "SOMBRE", sectionTitle: "Conclusion" });
  s.addText("Merci de votre attention", { placeholder: "title" });
  txt(s, "Questions · Démonstration en direct de GridGuard", { x: 0.8, y: 3.75, w: 11, h: 0.6, fontSize: 22, color: C.accent4 });
  txt(s, "AMRANI Ismail · LAMZOURI Ishak — 5IIR AI/DATA G3, EMSI Centre", { x: 0.8, y: 4.5, w: 11, h: 0.5, fontSize: 16, color: C.background1 });
  txt(s, "Encadré par Mme Fadwa FATHI", { x: 0.8, y: 4.95, w: 11, h: 0.4, fontSize: 14, color: C.accent6 });
  card(s, 0.8, 5.6, 2.6, 1.15, C.background1, "fond logo");
  img(s, "emsi.png", 0.9, 5.66, 2.4, 1.07, "Logo EMSI");
  s.addNotes("Enchaîner sur la démonstration : Bulletin, alerte en direct, dossier client par rôle, saisie d'un résultat, effacement RGPD.");
}

pres.writeFile({ fileName: OUT }).then(async () => { await applyTheme(OUT, THEME); console.log("écrit", OUT); });
