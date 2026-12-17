import React from "react";
import { ArrowRight, CheckCircle2, Coins, Sparkles, Clock3, Bot } from "lucide-react";
import { formatGold } from "../api";

const COUNTER_META = {
  HEALING: {
    label: "Anti-Curación",
    cls: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  },
  ANTI_TANK: {
    label: "Anti-Tanque",
    cls: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  },
  VS_AD: {
    label: "Vs AD",
    cls: "border-orange-500/40 bg-orange-500/15 text-orange-300",
  },
  VS_AP: {
    label: "Vs AP",
    cls: "border-sky-500/40 bg-sky-500/15 text-sky-300",
  },
  TENACITY: {
    label: "Tenacidad / CC",
    cls: "border-purple-500/40 bg-purple-500/15 text-purple-300",
  },
};

export default function RecommendationCards({
  recommendations,
  tacticalTip,
  starterPlan,
  showStarterPhase,
  compact,
}) {
  if (!recommendations || recommendations.length === 0) {
    return (
      <section className="rounded-2xl border border-hud-border bg-hud-panel/90 p-6 text-center text-sm text-slate-400">
        Calculando recomendaciones óptimas según el estado actual de la partida...
      </section>
    );
  }

  return (
    <section className="space-y-3">
      {/* Min 0:00 - 1:30 Starter Banner */}
      {showStarterPhase && starterPlan && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-hextech-cyan/40 bg-gradient-to-r from-hextech-cyan/10 via-hud-panel to-hextech-gold/10 p-3.5 shadow-lg">
          <div className="flex flex-wrap items-center gap-3">
            <span className="rounded-lg bg-hextech-cyan/20 px-2.5 py-1 font-mono text-xs font-extrabold text-hextech-cyan">
              MIN 0:00 · ARRANQUE
            </span>
            <div className="flex items-center gap-2">
              {starterPlan.items.map((it, idx) => (
                <div key={`${it.item_id}-${idx}`} className="flex items-center gap-1.5 rounded-lg border border-hud-border bg-obsidian/80 px-2 py-1">
                  <img src={it.icon_url} alt={it.name} className="h-7 w-7 rounded border border-slate-700" />
                  <span className="text-xs font-bold text-white">
                    {it.count > 1 ? `${it.count}× ` : ""}
                    {it.name}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-2.5 rounded-xl border border-hextech-cyan/40 bg-obsidian/80 px-3 py-1.5">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-hextech-cyan font-mono text-sm font-black text-slate-950">
              {starterPlan.level_one_skill.key}
            </span>
            <div className="text-xs">
              <div className="font-bold text-white">Nivel 1: {starterPlan.level_one_skill.spell_name}</div>
              <div className="text-[11px] text-slate-300">{starterPlan.level_one_skill.note}</div>
            </div>
          </div>
        </div>
      )}

      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-hextech-gold" />
          <h2 className="text-xs font-extrabold uppercase tracking-wider text-hextech-goldLight">
            Top 3 Ítems Recomendados Ahora
          </h2>
        </div>
        <span className="text-[11px] text-slate-400">
          Prioridad dinámica por amenazas + oro efectivo
        </span>
      </div>

      <div className={`grid gap-3.5 ${compact ? "grid-cols-1" : "grid-cols-1 lg:grid-cols-3"}`}>
        {recommendations.map((rec) => {
          const isTop1 = rec.rank === 1;
          const hasDiscount = rec.effective_cost < rec.total_cost;

          return (
            <article
              key={`${rec.item_id}-${rec.rank}`}
              className={`relative flex flex-col justify-between rounded-2xl border p-4 transition duration-200 ${
                rec.can_buy_now
                  ? "border-emerald-500/50 bg-gradient-to-b from-emerald-500/[0.09] via-hud-card to-hud-panel shadow-buy"
                  : isTop1
                    ? "border-hextech-gold/50 bg-gradient-to-b from-hextech-gold/[0.08] via-hud-card to-hud-panel shadow-hextech"
                    : "border-hud-border bg-hud-panel/95 hover:border-slate-600"
              }`}
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`rounded-md px-2 py-0.5 font-mono text-[11px] font-extrabold ${
                        isTop1
                          ? "bg-hextech-gold text-obsidian"
                          : "bg-slate-800 text-slate-300"
                      }`}
                    >
                      #{rec.rank}
                    </span>
                    {rec.is_component && (
                      <span className="rounded-md border border-hextech-cyan/35 bg-hextech-cyan/10 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-hextech-cyan">
                        Componente
                      </span>
                    )}
                  </div>

                  {rec.can_buy_now ? (
                    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/50 bg-emerald-500/20 px-2.5 py-0.5 text-[11px] font-extrabold tracking-wide text-emerald-300">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      COMPRAR AHORA
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/40 bg-amber-500/15 px-2.5 py-0.5 font-mono text-[11px] font-bold text-amber-300">
                      <Clock3 className="h-3 w-3" />
                      {rec.status}
                    </span>
                  )}
                </div>

                <div className="mt-3.5 flex items-start gap-3">
                  <div className="relative shrink-0">
                    <img
                      src={rec.icon_url}
                      alt={rec.name}
                      className={`h-14 w-14 rounded-xl border-2 object-cover ${
                        rec.can_buy_now
                          ? "border-emerald-400/80"
                          : isTop1
                            ? "border-hextech-gold/80"
                            : "border-slate-600"
                      }`}
                    />
                    <span className="absolute -bottom-1.5 -right-1.5 rounded-md border border-hud-border bg-obsidian px-1.5 py-0.5 font-mono text-[10px] font-bold text-hextech-goldLight">
                      {Math.round(rec.priority_score)}%
                    </span>
                  </div>

                  <div className="min-w-0 flex-1">
                    <h3 className="truncate text-base font-extrabold text-white" title={rec.name}>
                      {rec.name}
                    </h3>

                    {rec.builds_into && (
                      <div className="mt-0.5 flex items-center gap-1 text-[11px] font-medium text-hextech-cyan">
                        <ArrowRight className="h-3 w-3 shrink-0" />
                        <span className="truncate">Mejora a {rec.builds_into}</span>
                      </div>
                    )}

                    <div className="mt-1.5 flex flex-wrap items-center gap-2">
                      <span className="inline-flex items-center gap-1 font-mono text-sm font-extrabold text-hextech-goldLight">
                        <Coins className="h-3.5 w-3.5 text-hextech-gold" />
                        {formatGold(rec.effective_cost)}g
                      </span>
                      {hasDiscount && (
                        <span className="font-mono text-xs text-slate-500 line-through">
                          {formatGold(rec.total_cost)}g
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap gap-1.5">
                  {rec.counters.map((tag) => {
                    const meta = COUNTER_META[tag] || {
                      label: tag,
                      cls: "border-slate-700 bg-slate-800 text-slate-300",
                    };
                    return (
                      <span
                        key={tag}
                        className={`rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${meta.cls}`}
                      >
                        {meta.label}
                      </span>
                    );
                  })}
                </div>

                {rec.owned_components?.length > 0 && (
                  <div className="mt-2.5 flex items-center gap-1.5 rounded-lg border border-hud-border/80 bg-obsidian/70 px-2.5 py-1.5 text-[11px] text-slate-300">
                    <span className="text-slate-400">Descuento:</span>
                    <div className="flex items-center gap-1">
                      {rec.owned_components.map((comp, idx) => (
                        <img
                          key={`${comp.item_id}-${idx}`}
                          src={comp.icon_url}
                          alt={comp.name}
                          title={`Ya tienes: ${comp.name} (-${comp.gold_value}g)`}
                          className="h-5 w-5 rounded border border-hextech-gold/50 object-cover"
                        />
                      ))}
                    </div>
                    <span className="truncate font-medium text-hextech-goldLight">
                      {rec.owned_components.map((c) => c.name).join(", ")}
                    </span>
                  </div>
                )}
              </div>

              <div className="mt-3.5 space-y-2">
                <div className="rounded-xl border border-hud-border/90 bg-obsidian/80 px-3 py-2 text-xs leading-relaxed text-slate-200">
                  {rec.reason}
                </div>

                {/* Groq AI Tactical Coach Quote under Item #1 (hidden if identical to deterministic reason) */}
                {isTop1 && tacticalTip && tacticalTip.trim() !== rec.reason.trim() && (
                  <div className="flex items-start gap-2 rounded-xl border border-hextech-cyan/35 bg-hextech-cyan/[0.08] px-3 py-2 text-xs text-hextech-goldLight">
                    <Bot className="mt-0.5 h-3.5 w-3.5 shrink-0 text-hextech-cyan" />
                    <span className="italic leading-snug">“{tacticalTip}”</span>
                  </div>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
