import React from "react";
import { AlertTriangle, Bot, Shield, ShoppingBag, Swords, Zap } from "lucide-react";

const DIFF_STYLES = {
  FAVORABLE: "border-emerald-400/50 bg-emerald-500/15 text-emerald-300",
  PAREJO: "border-amber-400/50 bg-amber-500/15 text-amber-200",
  DIFÍCIL: "border-rose-400/50 bg-rose-500/15 text-rose-300",
};

function formatMatchesCompact(n) {
  if (!n || n <= 0) return "";
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`;
  return String(n);
}

export default function MatchupGuideCard({ guide, compact }) {
  if (!guide) return null;

  const diffStyle = DIFF_STYLES[guide.difficulty] || DIFF_STYLES.PAREJO;

  return (
    <section className="rounded-2xl border border-hextech-cyan/35 bg-gradient-to-br from-hud-panel/95 via-hud-panel/95 to-hextech-cyan/[0.06] p-4 shadow-lg">
      {/* Header: My Champion vs Opponent + Difficulty + Emerald+ Real WR */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hud-border/80 pb-3">
        <div className="flex items-center gap-2.5">
          <div className="flex items-center -space-x-2">
            {guide.my_champion_icon_url && (
              <img
                src={guide.my_champion_icon_url}
                alt={guide.my_champion}
                className="h-9 w-9 rounded-xl border-2 border-hextech-cyan object-cover"
              />
            )}
            {guide.opponent_icon_url && (
              <img
                src={guide.opponent_icon_url}
                alt={guide.opponent_champion}
                className="h-9 w-9 rounded-xl border-2 border-rose-400/80 object-cover"
              />
            )}
          </div>

          <div>
            <div className="flex flex-wrap items-center gap-1.5">
              <h3 className="text-xs font-extrabold uppercase tracking-wider text-white">
                Cómo jugarle: {guide.my_champion}{" "}
                <span className="text-rose-400">VS</span> {guide.opponent_champion}
              </h3>
              <span className={`rounded-md border px-1.5 py-0.5 font-mono text-[9px] font-black ${diffStyle}`}>
                {guide.difficulty}
              </span>
            </div>
            <p className="mt-0.5 flex items-center gap-1.5 text-[10px] text-slate-400">
              {guide.source === "groq_ai" ? (
                <span className="inline-flex items-center gap-1 text-hextech-cyan">
                  <Bot className="h-3 w-3" />
                  Coach IA 1v1
                </span>
              ) : (
                <span>Motor táctico 1v1</span>
              )}
              <span>· Rol: {(guide.role || "mid").toUpperCase()}</span>
            </p>
          </div>
        </div>

        {guide.win_rate != null && (
          <div className="flex items-center gap-1.5 rounded-xl border border-hextech-gold/40 bg-obsidian/80 px-2.5 py-1 font-mono text-[11px]">
            <span className="text-[9px] font-bold uppercase text-slate-400">Esmeralda+</span>
            <span
              className={`font-extrabold ${
                guide.win_rate >= 51
                  ? "text-emerald-300"
                  : guide.win_rate <= 48.5
                    ? "text-rose-300"
                    : "text-hextech-goldLight"
              }`}
            >
              {guide.win_rate.toFixed(1)}% WR
            </span>
            {guide.matches_count > 0 && (
              <span className="text-[10px] text-slate-400">
                · {formatMatchesCompact(guide.matches_count)} juegos
              </span>
            )}
          </div>
        )}
      </div>

      {/* 4 Crisp Tactical 1v1 Cards */}
      <div className={`mt-3 grid gap-2.5 ${compact ? "grid-cols-1" : "grid-cols-1 sm:grid-cols-2"}`}>
        {guide.lane_plan && (
          <div className="rounded-xl border border-hud-border/80 bg-obsidian/75 p-2.5">
            <div className="mb-1 flex items-center gap-1.5 text-[10px] font-extrabold uppercase tracking-wider text-hextech-cyan">
              <Swords className="h-3.5 w-3.5" />
              Plan de Línea (Niv. 1–5)
            </div>
            <p className="text-xs leading-snug text-slate-200">{guide.lane_plan}</p>
          </div>
        )}

        {guide.key_ability_tip && (
          <div className="rounded-xl border border-hud-border/80 bg-obsidian/75 p-2.5">
            <div className="mb-1 flex items-center gap-1.5 text-[10px] font-extrabold uppercase tracking-wider text-hextech-goldLight">
              <Zap className="h-3.5 w-3.5 text-hextech-gold" />
              Habilidad Clave
            </div>
            <p className="text-xs leading-snug text-slate-200">{guide.key_ability_tip}</p>
          </div>
        )}

        {guide.item_timing_tip && (
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/[0.06] p-2.5">
            <div className="mb-1 flex items-center gap-1.5 text-[10px] font-extrabold uppercase tracking-wider text-emerald-300">
              <ShoppingBag className="h-3.5 w-3.5" />
              Ajuste de Build Reactiva
            </div>
            <p className="text-xs leading-snug text-emerald-100">{guide.item_timing_tip}</p>
          </div>
        )}

        {guide.power_spike_warning && (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/[0.06] p-2.5">
            <div className="mb-1 flex items-center gap-1.5 text-[10px] font-extrabold uppercase tracking-wider text-rose-300">
              <AlertTriangle className="h-3.5 w-3.5" />
              Pico de Peligro del Rival
            </div>
            <p className="text-xs leading-snug text-rose-100">{guide.power_spike_warning}</p>
          </div>
        )}
      </div>
    </section>
  );
}
