import type { Metadata } from "next";
import { Suspense } from "react";
import { Hoja, Pagina } from "@/components/ui/base";
import { VistaDocumento } from "@/components/documento/vista-documento";

export const metadata: Metadata = {
  title: "Revisión de acuerdo",
};

function CargandoDocumento() {
  return (
    <div className="min-h-dvh bg-paper text-ink">
      <header className="border-b border-rail-2 bg-rail text-rail-ink">
        <div className="mx-auto flex w-full max-w-[1240px] items-center justify-between gap-4 px-6 py-3 lg:px-8">
          <span className="text-sm font-extrabold tracking-[-0.02em] text-white">Folio</span>
        </div>
      </header>
      <Pagina>
        <Hoja className="p-6">
          <div className="space-y-3" aria-label="Cargando documento">
            <div className="h-5 w-64 animate-pulse rounded-sm bg-panel" />
            <div className="h-3.5 w-96 animate-pulse rounded-sm bg-panel" />
            <div className="mt-4 h-24 w-full animate-pulse rounded-md bg-paper" />
          </div>
        </Hoja>
      </Pagina>
    </div>
  );
}

async function ContenidoDocumento({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <VistaDocumento docId={id} />;
}

export default function PaginaDocumento({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Suspense fallback={<CargandoDocumento />}>
      <ContenidoDocumento params={params} />
    </Suspense>
  );
}
