import React from "react";
import { Activity } from "lucide-react";

const AXES = [
  { key: "ad_threat", label: "Daño AD", short: "AD", color: "#F97316", bar: "bg-orange-500" },
  { key: "ap_threat", label: "Daño AP", short: "AP", color: "#38BDF8", bar: "bg-sky-400" },
  { key: "healing_threat", label: "Curación", short: "CURA", color: "#10B981", bar: "bg-emerald-400" },
  { key: "tank_threat", label: "Tanques", short: "TANK", color: "#EAB308", bar: "bg-yellow-400" },
  { key: "cc_threat", label: "Control (CC)", short: "CC", color: "#A855F7", bar: "bg-purple-400" },
];

function polarPoint(cx, cy, radius, angleDeg) {
  const rad = ((angleDeg - 90) * Math.PI) / 180;
  return {
    x: cx + radius * Math.cos(rad),
    y: cy + radius * Math.sin(rad),
  };
}

function PentagonRadar({ threat }) {
  const size = 210;
  const cx = size / 2;
  const cy = size / 2 + 4;
  const maxR = 72;
  const rings = [0.25, 0.5, 0.75, 1.0];

  const dataPoints = AXES.map((axis, idx) => {
    const val = Math.min(10, Math.max(0, Number(threat?.[axis.key] ?? 0)));
    const ratio = val / 10;
    const angle = idx * 72;
    return {
      ...axis,
      val,
      pt: polarPoint(cx, cy, maxR * ratio, angle),
      outer: polarPoint(cx, cy, maxR, angle),
      labelPt: polarPoint(cx, cy, maxR + 22, angle),
    };
  });

  const polygonPath = dataPoints.map((d) => `${d.pt.x.toFixed(1)},${d.pt.y.toFixed(1)}`).join(" ");

  return (
    <svg viewBox={`0 0 ${size} ${size}`} className="mx-auto h-48 w-48 select-none overflow-visible">
      <defs>
        <linearGradient id="threatFill" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#0AC8B9" stopOpacity="0.45" />
          <stop offset="100%" stopColor="#C8AA6E" stopOpacity="0.35" />
        </linearGradient>
      </defs>

      {/* Concentric pentagon grid rings */}
      {rings.map((r) => {
        const pts = AXES.map((_, idx) => {
          const p = polarPoint(cx, cy, maxR * r, idx * 72);
          return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
        }).join(" ");
        return (
          <polygon
            key={r}
            points={pts}
            fill="none"
            stroke="#1F2C47"
            strokeWidth={r === 1 ? "1.3" : "0.9"}
          />
        );
      })}

      {/* Axis spokes */}
      {dataPoints.map((d) => (
        <line
          key={d.key}
          x1={cx}
          y1={cy}
          x2={d.outer.x}
          y2={d.outer.y}
          stroke="#1F2C47"
          strokeWidth="1"
        />
      ))}

      {/* Active threat polygon */}
      <polygon
        points={polygonPath}
        fill="url(#threatFill)"
        stroke="#0AC8B9"
        strokeWidth="2"
        strokeLinejoin="round"
      />

      {/* Vertices & labels */}
      {dataPoints.map((d) => (
        <g key={d.key}>
          <circle
            cx={d.pt.x}
            cy={d.pt.y}
            r="3.8"
            fill={d.color}
            stroke="#070B14"
            strokeWidth="1.5"
          />
          <text
            x={d.labelPt.x}
            y={d.labelPt.y}
            textAnchor="middle"
            dominantBaseline="middle"
            className="fill-slate-300 font-mono text-[10px] font-bold"
          >
            {d.short}
          </text>
        </g>
      ))}
    </svg>
  );
}

export default function ThreatRadar({ threat, compact }) {
  if (!threat) return null;

  return (
    <section className="rounded-2xl border border-hud-border bg-hud-panel/90 p-4 shadow-lg">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-hextech-cyan" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-200">
            Amenaza Enemiga
          </h2>
        </div>
        <span className="rounded-md border border-rose-500/35 bg-rose-500/10 px-2 py-0.5 text-[11px] font-bold text-rose-300">
          Dominante: {threat.dominant_threat}
        </span>
      </div>

      <div className={`grid items-center gap-4 ${compact ? "grid-cols-1" : "grid-cols-1 sm:grid-cols-12"}`}>
        {!compact && (
          <div className="sm:col-span-5">
            <PentagonRadar threat={threat} />
          </div>
        )}

        <div className={`space-y-2.5 ${compact ? "" : "sm:col-span-7"}`}>
          {AXES.map((axis) => {
            const val = Number(threat[axis.key] ?? 0);
            const pct = Math.min(100, Math.max(0, val * 10));
            const isCritical = val >= 7.0;

            return (
              <div key={axis.key}>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-300">{axis.label}</span>
                  <span
                    className={`font-mono font-bold tabular-nums ${
                      isCritical ? "text-rose-300" : "text-slate-200"
                    }`}
                  >
                    {val.toFixed(1)}
                    <span className="text-[10px] font-normal text-slate-500">/10</span>
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-obsidian">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${axis.bar}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
