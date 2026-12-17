import React from "react";
import { SlidersHorizontal, Coins } from "lucide-react";

const MOCK_PHASES = [
  { id: "lobby", label: "0. Lobby / Historial" },
  { id: "champ_ban", label: "1. Fase de Ban" },
  { id: "champ_pick", label: "2. Draft Pick" },
  { id: "champ_locked", label: "3. Runas + Arranque" },
  { id: "min0", label: "4. Min 0:00" },
  { id: "in_game", label: "5. En Partida" },
];

const SCENARIOS = [
  { id: "jinx_vs_heal", label: "Jinx AD vs Aatrox / Soraka / Syndra / Zed / Malphite" },
  { id: "kaisa_ap_hybrid", label: "Kai'Sa Híbrida (Compras AP → AP MAGE)" },
  { id: "lulu_support", label: "Lulu Soporte (Atlas Mundial → SUPPORT)" },
  { id: "ahri_vs_tanks", label: "Ahri AP vs Ornn / Mundo / Vladimir / Leona" },
  { id: "darius_vs_ap_cc", label: "Darius Bruiser vs Syndra / Lux / Nautilus / Amumu" },
];

const ROLES = [
  { id: "top", label: "Top" },
  { id: "jungle", label: "Jungla" },
  { id: "middle", label: "Mid" },
  { id: "bottom", label: "ADC" },
  { id: "utility", label: "Soporte" },
];

const QUICK_GOLD = [800, 1350, 2200, 3200];

export default function MockControls({
  mockPhase,
  onMockPhaseChange,
  draftRole,
  onDraftRoleChange,
  scenario,
  onScenarioChange,
  mockGold,
  onGoldChange,
  compact,
}) {
  return (
    <div className="space-y-2.5 rounded-2xl border border-hextech-cyan/30 bg-hextech-cyan/[0.05] px-4 py-3">
      {/* Phase selector */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-hextech-cyan">
          <SlidersHorizontal className="h-3.5 w-3.5" />
          Simulador de Fases
        </span>

        <div className="flex flex-wrap gap-1.5">
          {MOCK_PHASES.map((mp) => (
            <button
              key={mp.id}
              type="button"
              onClick={() => onMockPhaseChange(mp.id)}
              className={`rounded-lg border px-2.5 py-1 text-xs font-bold transition ${
                mockPhase === mp.id
                  ? "border-hextech-cyan bg-hextech-cyan/20 text-hextech-cyan"
                  : "border-hud-border bg-obsidian text-slate-400 hover:text-slate-200"
              }`}
            >
              {mp.label}
            </button>
          ))}
        </div>
      </div>

      {/* Sub-controls depending on selected mock phase */}
      {mockPhase === "lobby" ? null : mockPhase === "champ_ban" || mockPhase === "champ_pick" || mockPhase === "champ_locked" ? (
        <div className="flex flex-wrap items-center gap-2 border-t border-hud-border/60 pt-2">
          <span className="text-xs text-slate-400">Tu línea asignada:</span>
          {ROLES.map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => onDraftRoleChange(r.id)}
              className={`rounded-md border px-2.5 py-0.5 text-xs font-semibold ${
                draftRole === r.id
                  ? "border-hextech-gold bg-hextech-gold/20 text-hextech-goldLight"
                  : "border-hud-border bg-obsidian text-slate-400 hover:text-slate-200"
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-hud-border/60 pt-2">
          <select
            value={scenario}
            onChange={(e) => onScenarioChange(e.target.value)}
            className="rounded-lg border border-hud-border bg-obsidian px-2.5 py-1.5 text-xs font-medium text-slate-200 outline-none focus:border-hextech-cyan"
          >
            {SCENARIOS.map((sc) => (
              <option key={sc.id} value={sc.id}>
                {sc.label}
              </option>
            ))}
          </select>

          {mockPhase === "in_game" && (
            <div className="flex flex-wrap items-center gap-2.5">
              <div className="flex items-center gap-1.5 text-xs text-slate-300">
                <Coins className="h-3.5 w-3.5 text-hextech-gold" />
                <span className="font-mono font-semibold text-hextech-goldLight">{mockGold}g</span>
              </div>

              {!compact && (
                <input
                  type="range"
                  min={300}
                  max={3600}
                  step={50}
                  value={mockGold}
                  onChange={(e) => onGoldChange(Number(e.target.value))}
                  className="h-1.5 w-28 cursor-pointer accent-hextech-gold"
                />
              )}

              <div className="flex items-center gap-1">
                {QUICK_GOLD.map((amount) => (
                  <button
                    key={amount}
                    type="button"
                    onClick={() => onGoldChange(amount)}
                    className={`rounded-md border px-2 py-0.5 font-mono text-[11px] font-semibold transition ${
                      mockGold === amount
                        ? "border-hextech-gold bg-hextech-gold/20 text-hextech-goldLight"
                        : "border-hud-border bg-obsidian text-slate-400 hover:border-slate-600 hover:text-slate-200"
                    }`}
                  >
                    {amount}g
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
