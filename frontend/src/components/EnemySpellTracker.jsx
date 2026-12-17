import React, { useState } from "react";
import { Check, Copy, RotateCcw, Sparkles, Timer } from "lucide-react";
import {
  buildChatSpellCallout,
  formatClockTimestamp,
  formatSpellCountdown,
  makeSpellTimerKey,
  sortEnemiesByLane,
} from "../utils/liveTrackers";

const ROLE_SHORT = {
  TOP: "TOP",
  JUNGLE: "JG",
  MIDDLE: "MID",
  BOTTOM: "ADC",
  UTILITY: "SUP",
};

export default function EnemySpellTracker({
  enemies,
  spellTimers,
  nowMs,
  gameTime,
  onToggleSpell,
  onAdjustSpell,
  onResetAll,
  compact,
}) {
  const [copied, setCopied] = useState(false);

  if (!enemies || enemies.length === 0) return null;

  const orderedEnemies = sortEnemiesByLane(enemies);
  const hasAnySpells = orderedEnemies.some((e) => e.summoner_spells?.length > 0);
  if (!hasAnySpells) return null;

  let activeCount = 0;
  orderedEnemies.forEach((enemy) => {
    (enemy.summoner_spells || []).forEach((sp, idx) => {
      const entry = spellTimers[makeSpellTimerKey(enemy, sp, idx)];
      if (entry && entry.expiresAtMs > nowMs) activeCount += 1;
    });
  });

  const handleCopyCallout = async () => {
    const text = buildChatSpellCallout(orderedEnemies, spellTimers, nowMs, gameTime);
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Fallback ignored if clipboard denied
    }
  };

  return (
    <section className="rounded-2xl border border-hud-border bg-hud-panel/90 p-4 shadow-lg">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Timer className="h-4 w-4 text-hextech-cyan" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-200">
            Hechizos Enemigos (CD Tracker)
          </h2>
          {activeCount > 0 && (
            <span className="rounded-full border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 font-mono text-[10px] font-extrabold text-rose-300">
              {activeCount} en CD
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={activeCount === 0}
            onClick={handleCopyCallout}
            title="Copiar tiempos al portapapeles para pegar en el chat de LoL (Ctrl+V)"
            className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-bold transition ${
              activeCount === 0
                ? "cursor-not-allowed border-slate-800 bg-slate-900/50 text-slate-600"
                : copied
                  ? "border-emerald-400/60 bg-emerald-500/20 text-emerald-300"
                  : "border-hextech-cyan/45 bg-hextech-cyan/10 text-hextech-cyan hover:bg-hextech-cyan/20"
            }`}
          >
            {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? "¡Copiado!" : "Copiar al chat"}
          </button>

          {activeCount > 0 && (
            <button
              type="button"
              onClick={onResetAll}
              title="Reiniciar todos los contadores"
              className="inline-flex items-center gap-1 rounded-lg border border-hud-border bg-obsidian/80 px-2 py-1 text-[11px] font-semibold text-slate-400 hover:border-slate-600 hover:text-white"
            >
              <RotateCcw className="h-3 w-3" />
              Reset
            </button>
          )}
        </div>
      </div>

      <div className={`grid gap-2 ${compact ? "grid-cols-1" : "grid-cols-1 sm:grid-cols-2 lg:grid-cols-5"}`}>
        {orderedEnemies.map((enemy) => {
          const roleLabel = ROLE_SHORT[(enemy.position || "").toUpperCase()] || "";
          const hasIonian = enemy.summoner_spells?.some((s) => s.has_ionian_boots);
          const hasInsp = enemy.summoner_spells?.some((s) => s.has_inspiration_tree);

          return (
            <div
              key={enemy.champion_id || enemy.champion_name}
              className="flex flex-col justify-between gap-2 rounded-xl border border-hud-border/80 bg-obsidian/75 p-2.5"
            >
              {/* Champion header */}
              <div className="flex items-center gap-2">
                <img
                  src={enemy.champion_icon_url}
                  alt={enemy.champion_name}
                  className="h-8 w-8 shrink-0 rounded-lg border border-slate-700 object-cover"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-1">
                    <span className="truncate text-xs font-bold text-white">
                      {enemy.champion_name}
                    </span>
                    {roleLabel && (
                      <span className="rounded bg-slate-800 px-1 py-0.5 font-mono text-[9px] font-bold text-slate-400">
                        {roleLabel}
                      </span>
                    )}
                  </div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-1">
                    {hasIonian && (
                      <span
                        title="Botas Jonias (+10 Aceleración de Hechizo)"
                        className="rounded bg-sky-500/15 px-1 text-[9px] font-bold text-sky-300"
                      >
                        Jonias
                      </span>
                    )}
                    {hasInsp && (
                      <span
                        title="Árbol Inspiración detectado (Perspicacia Cósmica +18)"
                        className="inline-flex items-center gap-0.5 rounded bg-cyan-500/15 px-1 text-[9px] font-bold text-cyan-300"
                      >
                        <Sparkles className="h-2.5 w-2.5" />
                        Insp.
                      </span>
                    )}
                    {!hasIonian && !hasInsp && (
                      <span className="text-[9px] text-slate-500">CD base</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Two clickable Summoner Spells */}
              <div className="grid grid-cols-2 gap-1.5">
                {(enemy.summoner_spells || []).map((spell, idx) => {
                  const timerKey = makeSpellTimerKey(enemy, spell, idx);
                  const entry = spellTimers[timerKey];
                  const remSec = entry ? Math.max(0, Math.ceil((entry.expiresAtMs - nowMs) / 1000)) : 0;
                  const isOnCd = remSec > 0;
                  const pct = isOnCd && entry?.totalSec ? Math.min(100, (remSec / entry.totalSec) * 100) : 0;

                  return (
                    <div key={timerKey} className="space-y-1">
                      <button
                        type="button"
                        onClick={() => onToggleSpell(enemy, spell, idx)}
                        onContextMenu={(e) => {
                          e.preventDefault();
                          onAdjustSpell(timerKey, "reset");
                        }}
                        title={
                          isOnCd
                            ? `${enemy.champion_name} ${spell.name}: vuelve al ${formatClockTimestamp(
                                entry.upAtGameTime ?? gameTime + remSec
                              )} · Clic: reiniciar`
                            : `Marcar ${spell.name} usado (${spell.effective_cooldown}s CD)`
                        }
                        className={`group relative flex w-full flex-col items-center justify-center overflow-hidden rounded-lg border p-1.5 transition ${
                          isOnCd
                            ? "border-rose-500/70 bg-rose-950/50"
                            : "border-emerald-500/35 bg-slate-900/90 hover:border-hextech-gold/70 hover:bg-slate-800/90"
                        }`}
                      >
                        <div className="relative">
                          <img
                            src={spell.icon_url}
                            alt={spell.name}
                            className={`h-8 w-8 rounded-md object-cover transition ${
                              isOnCd ? "opacity-30 grayscale" : "opacity-100"
                            }`}
                          />
                          {isOnCd && (
                            <span className="absolute inset-0 flex items-center justify-center font-mono text-xs font-black text-rose-200 drop-shadow-[0_1px_2px_rgba(0,0,0,0.95)]">
                              {formatSpellCountdown(remSec)}
                            </span>
                          )}
                        </div>

                        <span
                          className={`mt-1 font-mono text-[9px] font-extrabold ${
                            isOnCd ? "text-rose-300" : "text-emerald-300"
                          }`}
                        >
                          {isOnCd
                            ? `↑ ${formatClockTimestamp(entry.upAtGameTime ?? gameTime + remSec)}`
                            : `${spell.short_label} · LISTO`}
                        </span>

                        {isOnCd && (
                          <div className="mt-1 h-1 w-full overflow-hidden rounded-full bg-slate-950">
                            <div
                              className="h-full bg-rose-400 transition-all duration-500"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        )}
                      </button>

                      {isOnCd && (
                        <button
                          type="button"
                          onClick={() => onAdjustSpell(timerKey, -15)}
                          title="Restar 15 segundos si hiciste clic tarde"
                          className="w-full rounded border border-slate-800 bg-slate-900/80 py-0.5 font-mono text-[9px] font-bold text-slate-400 hover:border-slate-600 hover:text-slate-200"
                        >
                          -15s
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      <p className="mt-2.5 text-[10px] text-slate-500">
        Haz clic en un hechizo cuando veas que el rival lo gasta para iniciar la cuenta atrás (clic derecho o clic de nuevo para reiniciar).
        Riot no expone el instante exacto de lanzamiento enemigo por reglas de juego limpio; el enfriamiento se ajusta automáticamente por Botas Jonias e Inspiración.
      </p>
    </section>
  );
}
