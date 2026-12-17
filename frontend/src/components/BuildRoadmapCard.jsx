import React from "react";
import { ChevronRight, Layers, Shield, Sparkles } from "lucide-react";

const SKILL_ROW_STYLES = {
  Q: "bg-amber-400/25 border-amber-400/70 text-amber-200",
  W: "bg-hextech-cyan/25 border-hextech-cyan/70 text-hextech-cyan",
  E: "bg-sky-500/25 border-sky-400/70 text-sky-200",
  R: "bg-fuchsia-500/30 border-fuchsia-400/70 text-fuchsia-200",
};

const COUNTER_DOT = {
  HEALING: { title: "Anti-Curación", cls: "bg-emerald-400" },
  ANTI_TANK: { title: "Anti-Tanque", cls: "bg-amber-400" },
  VS_AD: { title: "Defensa AD", cls: "bg-orange-400" },
  VS_AP: { title: "Defensa AP", cls: "bg-sky-400" },
  TENACITY: { title: "Tenacidad / CC", cls: "bg-purple-400" },
};

const SOURCE_LABELS = {
  live_meta: "Meta en vivo del parche",
  curated: "Ruta Meta Temporada 2026",
  archetype: "Ruta por arquetipo",
};

export default function BuildRoadmapCard({ roadmap, compact }) {
  if (!roadmap) return null;

  const skillOrder = roadmap.skill_order;
  const levels = skillOrder?.levels_1_to_18 || [];

  return (
    <section className="rounded-2xl border border-hud-border bg-hud-panel/95 p-4 shadow-lg">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hud-border/80 pb-3">
        <div className="flex items-center gap-2.5">
          {roadmap.champion_icon_url && (
            <img
              src={roadmap.champion_icon_url}
              alt={roadmap.champion_name}
              className="h-8 w-8 rounded-lg border border-hextech-gold/60 object-cover"
            />
          )}
          <div>
            <h3 className="flex flex-wrap items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider text-hextech-goldLight">
              <Layers className="h-3.5 w-3.5 text-hextech-gold" />
              <span>Ruta de Build Completa · {roadmap.champion_name}</span>
              {roadmap.opponent_name && (
                <span className="rounded-md border border-rose-400/50 bg-rose-500/15 px-1.5 py-0.5 text-[9px] font-black text-rose-200">
                  Reactiva vs {roadmap.opponent_name}
                </span>
              )}
            </h3>
            <p className="text-[10px] text-slate-400">
              {SOURCE_LABELS[roadmap.source] || "Ruta Meta"} · Rol: {roadmap.role?.toUpperCase()}
            </p>
          </div>
        </div>

        {roadmap.win_rate != null && (
          <div className="flex items-center gap-1.5 rounded-xl border border-emerald-400/40 bg-emerald-500/10 px-2.5 py-1 font-mono text-[11px]">
            <span className="text-[9px] font-bold uppercase text-slate-300">
              {roadmap.rank_tier || "Esmeralda+"}
            </span>
            <span className="font-extrabold text-emerald-300">{roadmap.win_rate.toFixed(1)}% WR</span>
            {roadmap.matches_count > 0 && (
              <span className="text-[10px] text-slate-300">
                ·{" "}
                {roadmap.matches_count >= 1000
                  ? `${(roadmap.matches_count / 1000).toFixed(1)}k`
                  : roadmap.matches_count}{" "}
                juegos
              </span>
            )}
          </div>
        )}
      </div>

      {/* Matchup-specific early build adjustments (e.g. Ahri vs Sylas -> Orbe del Olvido) */}
      {roadmap.matchup_adjustments?.length > 0 && (
        <div className="mt-3 space-y-1 rounded-xl border border-emerald-500/30 bg-emerald-500/[0.07] px-3 py-2 text-[11px] text-emerald-100">
          {roadmap.matchup_adjustments.map((tip, idx) => (
            <div key={idx} className="flex items-start gap-1.5">
              <Sparkles className="mt-0.5 h-3 w-3 shrink-0 text-emerald-300" />
              <span>{tip}</span>
            </div>
          ))}
        </div>
      )}

      <div className="mt-3.5 space-y-4">
        {/* Row 1: Starting Items + Build Order */}
        <div className={`grid gap-4 ${compact ? "grid-cols-1" : "grid-cols-1 md:grid-cols-12"}`}>
          {roadmap.starting_items?.length > 0 && (
            <div className={compact ? "" : "md:col-span-3"}>
              <div className="mb-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                Ítems Iniciales
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                {roadmap.starting_items.map((it, idx) => (
                  <div key={`start-${it.item_id}-${idx}`} className="relative">
                    <img
                      src={it.icon_url}
                      alt={it.name}
                      title={`${it.name} (${it.cost}g)`}
                      className="h-9 w-9 rounded-lg border border-slate-700 object-cover"
                    />
                    {it.count > 1 && (
                      <span className="absolute -bottom-1 -right-1 rounded bg-obsidian px-1 font-mono text-[9px] font-bold text-white">
                        x{it.count}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {roadmap.build_order?.length > 0 && (
            <div className={compact ? "" : "md:col-span-9"}>
              <div className="mb-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                Orden de Compra (Componentes → Core)
              </div>
              <div className="flex flex-wrap items-center gap-1">
                {roadmap.build_order.map((it, idx) => (
                  <React.Fragment key={`ord-${it.item_id}-${idx}`}>
                    <img
                      src={it.icon_url}
                      alt={it.name}
                      title={`${it.name} (${it.cost}g)`}
                      className="h-9 w-9 rounded-lg border border-slate-700 object-cover transition hover:scale-110 hover:border-hextech-gold"
                    />
                    {idx < roadmap.build_order.length - 1 && (
                      <ChevronRight className="h-3.5 w-3.5 text-slate-600" />
                    )}
                  </React.Fragment>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Row 2: Completed Items (Full 6-Item Build) & Situational Items */}
        <div className={`grid gap-4 ${compact ? "grid-cols-1" : "grid-cols-1 md:grid-cols-2"}`}>
          {/* Completed 6 Items */}
          {roadmap.completed_items?.length > 0 && (
            <div className="rounded-xl border border-hextech-gold/25 bg-obsidian/70 p-3">
              <div className="mb-2 flex items-center gap-1.5 text-[10px] font-extrabold uppercase tracking-wider text-hextech-goldLight">
                <Sparkles className="h-3.5 w-3.5 text-hextech-gold" />
                Ítems Completos (Full Build)
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {roadmap.completed_items.map((it, idx) => (
                  <div key={`comp-${it.item_id}-${idx}`} className="group relative">
                    <img
                      src={it.icon_url}
                      alt={it.name}
                      title={`${it.name} (${it.cost}g)`}
                      className={`h-11 w-11 rounded-xl border-2 object-cover transition group-hover:scale-105 ${
                        idx < 3 ? "border-hextech-gold/70" : "border-slate-600"
                      }`}
                    />
                    <span className="absolute -bottom-1.5 left-1/2 -translate-x-1/2 rounded bg-obsidian px-1 font-mono text-[8px] font-bold text-slate-300">
                      #{idx + 1}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Situational Items */}
          {roadmap.situational_items?.length > 0 && (
            <div className="rounded-xl border border-hud-border bg-obsidian/70 p-3">
              <div className="mb-2 flex items-center gap-1.5 text-[10px] font-extrabold uppercase tracking-wider text-hextech-cyan">
                <Shield className="h-3.5 w-3.5 text-hextech-cyan" />
                Ítems Situacionales (Según Partida)
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {roadmap.situational_items.map((it, idx) => {
                  const primaryTag = it.counters?.[0];
                  const dot = primaryTag ? COUNTER_DOT[primaryTag] : null;
                  return (
                    <div key={`sit-${it.item_id}-${idx}`} className="group relative">
                      <img
                        src={it.icon_url}
                        alt={it.name}
                        title={`${it.name} (${it.cost}g)${dot ? ` · ${dot.title}` : ""}`}
                        className="h-10 w-10 rounded-xl border border-slate-700 object-cover transition group-hover:scale-105 group-hover:border-hextech-cyan"
                      />
                      {dot && (
                        <span
                          title={dot.title}
                          className={`absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full border border-obsidian ${dot.cls}`}
                        />
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Row 3: Ability Max Order (Q > W > E) + Levels 1-18 Matrix */}
        {skillOrder && levels.length === 18 && !compact && (
          <div className="rounded-xl border border-hud-border bg-obsidian/75 p-3">
            <div className="flex flex-wrap items-center justify-between gap-4">
              {/* Priority Icons */}
              <div>
                <div className="mb-2 text-[10px] font-extrabold uppercase tracking-wider text-slate-400">
                  Orden de Maxeo
                </div>
                <div className="flex items-center gap-1.5">
                  {skillOrder.spells.map((sp, idx) => (
                    <React.Fragment key={sp.key}>
                      <div className="relative">
                        <img
                          src={sp.icon_url}
                          alt={sp.name}
                          title={`${sp.key}: ${sp.name}`}
                          className="h-10 w-10 rounded-xl border border-slate-600 object-cover"
                        />
                        <span className="absolute -bottom-1 -right-1 rounded bg-obsidian px-1.5 py-0 font-mono text-[10px] font-black text-hextech-goldLight">
                          {sp.key}
                        </span>
                      </div>
                      {idx < skillOrder.spells.length - 1 && (
                        <ChevronRight className="h-4 w-4 text-hextech-gold" />
                      )}
                    </React.Fragment>
                  ))}
                </div>
              </div>

              {/* 1-18 Level Grid */}
              <div className="flex-1 overflow-x-auto">
                <div className="min-w-[460px] space-y-1">
                  {/* Level numbers header */}
                  <div className="grid grid-cols-[24px_repeat(18,minmax(0,1fr))] gap-1 text-center font-mono text-[9px] text-slate-500">
                    <span />
                    {Array.from({ length: 18 }, (_, i) => (
                      <span key={i + 1}>{i + 1}</span>
                    ))}
                  </div>
                  {(["Q", "W", "E", "R"]).map((key) => (
                    <div
                      key={key}
                      className="grid grid-cols-[24px_repeat(18,minmax(0,1fr))] items-center gap-1"
                    >
                      <span className="font-mono text-[10px] font-extrabold text-slate-400">
                        {key}
                      </span>
                      {levels.map((lvKey, lvIdx) => {
                        const active = lvKey === key;
                        return (
                          <div
                            key={lvIdx}
                            className={`flex h-5 items-center justify-center rounded border font-mono text-[9px] font-black ${
                              active
                                ? SKILL_ROW_STYLES[key]
                                : "border-slate-800/80 bg-slate-900/50 text-transparent"
                            }`}
                          >
                            {active ? key : "."}
                          </div>
                        );
                      })}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
