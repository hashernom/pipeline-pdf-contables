"use client";

import { useEffect, useRef } from "react";
import { X } from "lucide-react";
import { Kbd } from "@/components/ui/base";

const GRUPOS: { titulo: string; atajos: { teclas: string[]; desc: string }[] }[] = [
  {
    titulo: "Moverse y pestañas",
    atajos: [
      { teclas: ["J", "↓"], desc: "Campo siguiente en Ficha ICA" },
      { teclas: ["K", "↑"], desc: "Campo anterior en Ficha ICA" },
      { teclas: ["1", "2"], desc: "Cambiar entre Ficha ICA y Tabla de tarifas" },
    ],
  },
  {
    titulo: "Decidir en Ficha ICA",
    atajos: [
      { teclas: ["↵"], desc: "Confirmar (si «Sin extracción»: abrir corrección)" },
      { teclas: ["E"], desc: "Corregir valor y cita" },
      { teclas: ["N"], desc: "Marcar como no encontrado" },
      { teclas: ["U"], desc: "Deshacer decisión del campo activo" },
      { teclas: ["Ctrl", "Z"], desc: "Deshacer última decisión (o Cmd + Z)" },
    ],
  },
  {
    titulo: "Editor de corrección",
    atajos: [
      { teclas: ["M"], desc: "Marcar la cita arrastrando en el PDF" },
      { teclas: ["Ctrl", "↵"], desc: "Guardar corrección" },
      { teclas: ["Esc"], desc: "Cancelar marcado o cerrar editor" },
    ],
  },
  {
    titulo: "Visor PDF",
    atajos: [
      { teclas: ["F"], desc: "Volver a enfocar la cita o mención" },
      { teclas: ["[", "]"], desc: "Folio anterior / siguiente" },
      { teclas: ["+", "−"], desc: "Acercar / alejar página" },
      { teclas: ["?"], desc: "Abrir o cerrar esta ayuda" },
    ],
  },
];

export function PanelAtajos({ onCerrar }: { onCerrar: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
    return () => {
      if (d?.open) d.close();
    };
  }, []);

  return (
    <dialog
      ref={ref}
      onClose={onCerrar}
      onClick={(e) => e.target === ref.current && onCerrar()}
      aria-labelledby="titulo-atajos"
      className="m-auto w-[min(680px,calc(100vw-32px))] rounded-md border border-line bg-sheet p-0 text-ink shadow-pop backdrop:bg-ink/25"
    >
      <div className="flex items-center justify-between border-b border-line px-5 py-3">
        <h2 id="titulo-atajos" className="text-[0.9375rem] font-bold">
          Atajos de teclado
        </h2>
        <button
          type="button"
          onClick={onCerrar}
          className="rounded-md p-1 text-ink-2 hover:bg-panel hover:text-ink"
          aria-label="Cerrar"
        >
          <X className="size-4" />
        </button>
      </div>
      <div className="grid gap-x-8 gap-y-5 px-5 py-4 sm:grid-cols-2">
        {GRUPOS.map((g) => (
          <section key={g.titulo}>
            <h3 className="mb-2 text-2xs font-bold text-ink-3">{g.titulo}</h3>
            <dl className="grid gap-1.5">
              {g.atajos.map(({ teclas, desc }) => (
                <div key={desc} className="flex items-center justify-between gap-3 text-[0.8125rem]">
                  <dt className="text-ink-2">{desc}</dt>
                  <dd className="flex shrink-0 items-center gap-1">
                    {teclas.map((t) => (
                      <Kbd key={t}>{t}</Kbd>
                    ))}
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
    </dialog>
  );
}
