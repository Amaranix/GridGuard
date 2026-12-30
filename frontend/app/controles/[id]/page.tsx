import { Suspense } from "react";
import { Dossier } from "./Dossier";

// cacheComponents: the route param is request data, so it is read inside a Suspense boundary.
export default function Page(props: PageProps<"/controles/[id]">) {
  return (
    <Suspense fallback={<div className="h-[60vh] animate-pulse bg-band" aria-label="Chargement du dossier" />}>
      <DossierFromParams params={props.params} />
    </Suspense>
  );
}

async function DossierFromParams({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Dossier id={decodeURIComponent(id)} />;
}
