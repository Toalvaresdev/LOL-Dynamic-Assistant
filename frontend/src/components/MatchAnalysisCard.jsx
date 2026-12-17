import React from "react";
import { Compass, Crosshair, ShieldAlert, Trophy, Users } from "lucide-react";

const TEAM_STATE_STYLES = {
  VENTAJA: "border-emerald-500/45 bg-emerald-500/15 text-emerald-300",
  PAREJO: "border-amber-500/45 bg-amber-500/15 text-amber-300",
  REMONTADA: "border-rose-500/45 bg-rose-500/15 text-rose-300",
};

export default function MatchAnalysisCard({ analysis, compact }) {
  if (!analysis) return null;

  const stateCls =
    TEAM_STATE_STYLES[analysis.team_state] ||
    "border-slate-600 bg-slate-800 text-slate-200";

  return (
    <section className="rounded-2xl border border-hud-border bg-hud-panel/90 p-4 shadow-lg">
      {/* Header: Stage + Team State + Kills Scoreboard */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hud-border/80 pb-3">
        <div className="flex items-center gap-2">
          <Compass className="h-4 w-4 text-hextech-gold" />
          <h2 className="text-xs font-extrabold uppercase tracking-wider text-hextech-goldLight">
            Lectura Global · {analysis.game_stage_label}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-md border border-hud-border bg-obsidian px-2 py-0.5 font-mono text-[11px] font-bold text-slate-200">
            Kills {analysis.ally_kills} - {analysis.enemy_kills}
          </span>
          <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-extrabold ${stateCls}`}>
            {analysis.team_state}
          </span>
        </div>
      </div>

      {/* Matchup Grid: Strong Against vs Danger From */}
      <div className={`mt-3 grid gap-3 ${compact ? "grid-cols-1" : "grid-cols-1 md:grid-cols-2"}`}>
        {/* Fuertes contra */}
        <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/[0.05] p-3">
          <div className="mb-2 flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-emerald-300">
            <Crosshair className="h-3.5 w-3.5" />
            Más fuertes contra (Objetivos)
          </div>
          {analysis.strong_against?.length > 0 ? (
            <div className="space-y-1.5">
              {analysis.strong_against.map((target) => (
                <div
                  key={target.champion_name}
                  className="flex items-center justify-between gap-2 rounded-lg border border-emerald-500/20 bg-obsidian/70 px-2.5 py-1.5"
                >
                  <div className="flex items-center gap-2">
                    <img
                      src={target.champion_icon_url}
                      alt={target.champion_name}
                      className="h-7 w-7 rounded-md border border-emerald-500/50 object-cover"
                    />
                    <div>
                      <div className="text-xs font-bold text-white">{target.champion_name}</div>
                      <div className="text-[10px] text-emerald-200/80">{target.reason}</div>
                    </div>
                  </div>
                  <span className="font-mono text-[11px] font-semibold text-slate-300">
                    {target.kda}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400">Ningún rival muy rezagado aún; busca picks aislados.</p>
          )}
        </div>

        {/* Peligro principal */}
        <div className="rounded-xl border border-rose-500/25 bg-rose-500/[0.05] p-3">
          <div className="mb-2 flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-rose-300">
            <ShieldAlert className="h-3.5 w-3.5" />
            Amenazas a neutralizar
          </div>
          {analysis.danger_from?.length > 0 ? (
            <div className="space-y-1.5">
              {analysis.danger_from.map((danger) => (
                <div
                  key={danger.champion_name}
                  className="flex items-center justify-between gap-2 rounded-lg border border-rose-500/20 bg-obsidian/70 px-2.5 py-1.5"
                >
                  <div className="flex items-center gap-2">
                    <img
                      src={danger.champion_icon_url}
                      alt={danger.champion_name}
                      className="h-7 w-7 rounded-md border border-rose-500/50 object-cover"
                    />
                    <div>
                      <div className="text-xs font-bold text-white">{danger.champion_name}</div>
                      <div className="text-[10px] text-rose-200/85">{danger.reason}</div>
                    </div>
                  </div>
                  <span className="font-mono text-[11px] font-semibold text-rose-200">
                    {danger.kda}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400">Sin carry enemigo descontrolado por ahora.</p>
          )}
        </div>
      </div>

      {/* Win Condition + Build Focus + Strongest Ally */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-hud-border bg-obsidian/80 px-3 py-2.5 text-xs">
        <div className="flex items-start gap-2 text-slate-200">
          <Trophy className="mt-0.5 h-3.5 w-3.5 shrink-0 text-hextech-gold" />
          <div>
            <span className="font-bold text-hextech-goldLight">Plan ahora: </span>
            <span>{analysis.win_condition}</span>
          </div>
        </div>
        {analysis.strongest_ally && (
          <span className="inline-flex shrink-0 items-center gap-1 rounded-md border border-hextech-cyan/35 bg-hextech-cyan/10 px-2 py-0.5 text-[11px] font-semibold text-hextech-cyan">
            <Users className="h-3 w-3" />
            Aliado fuerte: {analysis.strongest_ally}
          </span>
        )}
      </div>
    </section>
  );
}
