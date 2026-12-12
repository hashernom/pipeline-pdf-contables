import Link from "next/link";

export default function NoEncontrado() {
  return (
    <main className="grid min-h-dvh place-items-center px-6">
      <div className="max-w-md">
        <p className="cifra text-sm font-bold text-sello">f. —</p>
        <h1 className="mt-2 text-[1.375rem] font-bold text-ink">Esta página no está en el documento.</h1>
        <p className="mt-2 text-[0.8125rem] text-ink-2">
          La dirección no corresponde a ningún acuerdo municipal del ICA. Puede que el documento se haya retirado o que el enlace esté incompleto.
        </p>
        <div className="mt-5 text-[0.8125rem] font-semibold">
          <Link href="/" className="text-rail underline">
            Volver a acuerdos
          </Link>
        </div>
      </div>
    </main>
  );
}
