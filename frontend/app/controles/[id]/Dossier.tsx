"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { ConsumptionChart } from "@/components/ConsumptionChart";
import { Button, PageHead, SectionTitle, Vigilance } from "@/components/ui";
import { useLive } from "@/lib/live";
import { ACCESS, CUSTOMER_BY_ID, DISTRICT_BY_ID, type CustomerFile } from "@/lib/data";
import { scoreLevel } from "@/lib/vigilance";
import { dec2 } from "@/lib/format";

export function Dossier({ id }: { id: string }) {
  const live = useLive();
  const reduce = useReducedMotion();
  const [file, setFile] = useState<CustomerFile | null>(null);
  const [missing, setMissing] = useState(false);
  const [brief, setBrief] = useState<{ state: "idle" | "loading" | "done" | "error"; text: string }>({ state: "idle", text: "" });
  const { mode, api, role } = live;

  // The full file comes from the API: real 180-day series, expected profile, and the identity only if the role may read it.
  useEffect(() => {
    if (mode !== "api") return;
    let off = false;
    api(`/api/customers/${id}`).then(async (r) => {
      if (off) return;
      if (r.ok) setFile(await r.json());
      else setMissing(true);
    });
    return () => {
      off = true;
    };
  }, [id, mode, api, role]);

  const askBrief = async () => {
    setBrief({ state: "loading", text: "" });
    const r = await api(`/api/customers/${id}/brief`).catch(() => null);
    const body = await r?.json().catch(() => null);
    setBrief(r?.ok ? { state: "done", text: body.text } : { state: "error", text: body?.detail ?? "Service indisponible." });
  };

  const c = CUSTOMER_BY_ID[id] ?? file;

  if (mode === "api" && !c && !missing)
    return <div className="py-16 text-center text-muted" aria-live="polite">Chargement du dossier…</div>;

  if (!c)
    return (
      <div className="py-16 text-center">
        <h1 className="font-display text-[30px] font-bold uppercase">Client introuvable</h1>
        <p className="mt-2 text-muted">Aucun client scoré ne porte l&apos;identifiant {id}.</p>
        <Link href="/controles" className="mt-4 inline-block font-semibold text-ink">Retour à la tournée</Link>
      </div>
    );

  const erasedAt = live.erased[c.id];
  if (erasedAt)
    return (
      <div className="py-16 text-center">
        <h1 className="font-display text-[30px] font-bold uppercase">Données effacées</h1>
        <p className="mx-auto mt-2 max-w-[56ch] text-muted">
          Ce client a exercé son droit à l&apos;effacement le {new Date(erasedAt).toLocaleString("fr-FR")}. Ses relevés, son identité et ses scores ont
          été supprimés de Bronze, Silver et Gold, puis purgés de l&apos;historique Delta.
        </p>
        <Link href="/gouvernance" className="mt-4 inline-block font-semibold text-ink">Voir le journal RGPD</Link>
      </div>
    );

  const d = DISTRICT_BY_ID[c.district];
  const identity = file?.firstName ? file : null;
  const canSeeIdentity = (mode === "demo" || Boolean(identity)) && ACCESS.find((a) => a.resource === "Identité et adresse")!.rights[live.role] !== "aucun";
  const canRecord = ACCESS.find((a) => a.resource === "Résultats de contrôle")!.rights[live.role] === "écriture";
  const result = live.results[c.id];
  const planned = live.planned[c.id];

  return (
    <>
      <nav aria-label="Fil d'Ariane" className="mb-3 text-[14px]">
        <Link href="/controles" className="text-muted">Contrôles</Link> <span className="text-muted">/</span> <span className="num font-semibold">{c.id}</span>
      </nav>
      <PageHead
        title={`Dossier ${c.id}`}
        issued={`${d.name} · ${c.tariff} · ${mode === "api" ? `score ${c.source === "speed" ? "temps réel (couche speed)" : "du recalcul batch"}${file ? ` au ${new Date(file.asOf).toLocaleDateString("fr-FR")}` : ""}` : `compteur ${c.meter}`}`}
      >
        <Vigilance level={scoreLevel(c.score)}>
          Score <span className="num">{dec2(c.score)}</span>
        </Vigilance>
      </PageHead>

      <div className="grid gap-x-10 gap-y-8 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="min-w-0 space-y-9">
          <section aria-labelledby="conso-titre">
            <SectionTitle id="conso-titre" aside="180 derniers jours · silver.readings">Consommation</SectionTitle>
            <ConsumptionChart customer={c} file={file} />
          </section>

          <section aria-labelledby="raisons-titre">
            <SectionTitle id="raisons-titre" aside="Contribution de chaque feature au score">Pourquoi ce client est signalé</SectionTitle>
            <ol className="space-y-4">
              {c.reasons.map((r, i) => (
                <li key={r.label} className="grid grid-cols-[minmax(0,1fr)_64px] items-center gap-x-4 gap-y-1.5">
                  <span className="text-[15px] font-medium">{r.label}</span>
                  <span className="num text-right font-semibold">+{dec2(r.weight)}</span>
                  <div className="col-span-2 h-2.5 bg-band" aria-hidden="true">
                    <motion.div
                      className="h-full bg-vig-orange"
                      initial={{ width: 0 }}
                      animate={{ width: `${Math.min(100, (r.weight / 0.6) * 100)}%` }}
                      transition={reduce ? { duration: 0 } : { duration: 0.8, delay: 0.2 + i * 0.12, ease: [0.16, 1, 0.3, 1] }}
                    />
                  </div>
                </li>
              ))}
            </ol>
            <p className="mt-4 max-w-[70ch] text-[14px] text-muted">
              Les contributions viennent du modèle {mode === "api" ? `gridguard-fraud v${file?.modelVersion ?? "…"}` : "gbt-fraud v7"} (MLflow). Elles expliquent le score, elles ne prouvent pas une fraude :
              seul le contrôle terrain tranche.
            </p>
          </section>
        </div>

        <aside className="space-y-6" aria-label="Identité et décision">
          <section aria-labelledby="id-titre" className="border-y-2 border-ink py-4">
            <SectionTitle id="id-titre" aside={`Rôle : ${live.role}`}>Identité</SectionTitle>
            {canSeeIdentity ? (
              <dl className="grid grid-cols-[110px_1fr] gap-y-2 text-[15px]">
                <dt className="text-muted">Nom</dt>
                <dd className="font-semibold">{(identity ?? c).firstName} {(identity ?? c).lastName}</dd>
                <dt className="text-muted">Adresse</dt>
                <dd>{(identity ?? c).street}, {d.name}, Casablanca</dd>
                <dt className="text-muted">Compteur</dt>
                <dd className="num">{(identity ?? c).meter}</dd>
              </dl>
            ) : (
              <div>
                <p className="num font-display text-[22px] font-bold tracking-[0.06em]">●●●●●● ●●●●●●●</p>
                <p className="mt-2 text-[14px] text-muted">
                  Identité pseudonymisée. Seuls les rôles Enquêteur et Responsable RGPD peuvent la lire. Pour la démonstration, changez de rôle
                  dans la barre du haut (sur grand écran).
                </p>
              </div>
            )}
            <p className="mt-3 text-[12px] text-muted">Identité synthétique, générée pour la démonstration.</p>
          </section>

          {mode === "api" && (
            <section aria-labelledby="note-titre" className="space-y-3">
              <SectionTitle id="note-titre" aside="Ollama · modèle local, sans nom ni adresse">Note de visite</SectionTitle>
              {brief.state === "done" || brief.state === "error" ? (
                <p className={`whitespace-pre-line text-[15px] leading-relaxed ${brief.state === "error" ? "text-vig-red" : ""}`} aria-live="polite">{brief.text}</p>
              ) : (
                <Button variant="ghost" className="w-full" onClick={askBrief} disabled={brief.state === "loading"}>
                  {brief.state === "loading" ? "Rédaction en cours…" : "Rédiger la note pour l'enquêteur"}
                </Button>
              )}
            </section>
          )}

          <section aria-labelledby="decision-titre" className="space-y-3">
            <SectionTitle id="decision-titre">Décision</SectionTitle>
            <Button className="w-full" onClick={() => live.plan(c.id)} disabled={Boolean(planned)}>
              {planned ? `Contrôle planifié à ${new Date(planned).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}` : "Planifier le contrôle"}
            </Button>
            <div className="grid grid-cols-2 gap-2">
              <Button variant="danger" disabled={!canRecord || !planned || Boolean(result)} onClick={() => live.record(c.id, "fraude")}>
                Fraude confirmée
              </Button>
              <Button variant="ghost" disabled={!canRecord || !planned || Boolean(result)} onClick={() => live.record(c.id, "conforme")}>
                Conforme
              </Button>
            </div>
            <p className="text-[13px] text-muted" aria-live="polite">
              {result
                ? `Résultat enregistré : ${result === "fraude" ? "fraude confirmée" : "installation conforme"}. Il rejoindra le prochain réentraînement du modèle.`
                : !planned
                  ? "Planifiez le contrôle avant d'en saisir le résultat."
                  : canRecord
                    ? "Saisissez le résultat après la visite : il alimente la boucle de réentraînement."
                    : "Seul le rôle Enquêteur peut saisir un résultat de contrôle."}
            </p>
          </section>
        </aside>
      </div>
    </>
  );
}
