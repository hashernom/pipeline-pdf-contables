import { Pagina } from "@/components/ui/base";
import { BandejaLocal } from "@/components/portada/bandeja-local";
import { EstadoMotor } from "@/components/portada/estado-motor";
import { SubidaPdf } from "@/components/portada/subida-pdf";

export default function Portada() {
  return (
    <div className="min-h-dvh bg-paper text-ink">
      <header className="border-b border-rail-2 bg-rail text-rail-ink">
        <div className="mx-auto flex w-full max-w-[1240px] flex-wrap items-baseline justify-between gap-x-6 gap-y-2 px-6 py-5 lg:px-8">
          <div>
            <h1 className="text-[1.375rem] font-extrabold tracking-[-0.02em] text-white">
              Folio · Acuerdos ICA
            </h1>
            <p className="mt-1 text-[0.8125rem] text-rail-muted">
              Ningún dato sin su cita y su folio
            </p>
          </div>
          <p className="text-xs text-rail-muted">
            Revisión verificada de acuerdos municipales de industria y comercio
          </p>
        </div>
      </header>

      <main>
        <Pagina>
          <div className="grid grid-cols-1 gap-6">
            <EstadoMotor />
            <SubidaPdf />
            <BandejaLocal />
          </div>
        </Pagina>
      </main>
    </div>
  );
}
