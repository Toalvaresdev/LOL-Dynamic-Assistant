import React from "react";
import { FlaskConical, Radio, ServerCrash, RefreshCw } from "lucide-react";

export default function WaitingState({ backendError, onSwitchToMock, onRetry }) {
  return (
    <div className="mx-auto mt-8 max-w-xl rounded-2xl border border-hud-border bg-hud-panel/90 p-8 text-center shadow-xl">
      <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl border border-hud-border bg-obsidian">
        {backendError ? (
          <ServerCrash className="h-8 w-8 text-rose-400" />
        ) : (
          <Radio className="h-8 w-8 animate-pulse text-amber-400" />
        )}
      </div>

      <h2 className="mt-5 text-xl font-bold text-white">
        {backendError
          ? "No se pudo conectar con el Backend Local"
          : "Esperando partida de League of Legends..."}
      </h2>

      <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-slate-400">
        {backendError ? (
          <>
            Asegúrate de tener corriendo el servidor FastAPI en{" "}
            <code className="rounded bg-obsidian px-1.5 py-0.5 font-mono text-xs text-hextech-cyan">
              http://127.0.0.1:8000
            </code>
            . Reintentando automáticamente cada 2 segundos.
          </>
        ) : (
          <>
            El asistente consulta automáticamente la Live Client Data API en{" "}
            <code className="rounded bg-obsidian px-1.5 py-0.5 font-mono text-xs text-slate-300">
              127.0.0.1:2999
            </code>{" "}
            cada 2.5s. Apenas entres a la pantalla de carga o a la Grieta del Invocador, el
            dashboard se activará solo.
          </>
        )}
      </p>

      <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
        <button
          type="button"
          onClick={onSwitchToMock}
          className="inline-flex items-center gap-2 rounded-xl border border-hextech-cyan/50 bg-hextech-cyan/15 px-4 py-2.5 text-sm font-bold text-hextech-cyan transition hover:bg-hextech-cyan/25"
        >
          <FlaskConical className="h-4 w-4" />
          Probar en Modo Simulación
        </button>

        {backendError && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-2 rounded-xl border border-hud-border bg-obsidian px-4 py-2.5 text-sm font-semibold text-slate-200 transition hover:border-slate-600"
          >
            <RefreshCw className="h-4 w-4" />
            Reintentar ahora
          </button>
        )}
      </div>
    </div>
  );
}
