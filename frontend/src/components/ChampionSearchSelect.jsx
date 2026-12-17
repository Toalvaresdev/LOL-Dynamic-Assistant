import React, { useEffect, useMemo, useRef, useState } from "react";
import { Search, X } from "lucide-react";

function normalizeText(value) {
  return (value || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]/g, "");
}

/**
 * Fast searchable combobox with champion portraits for all 173 League champions.
 */
export default function ChampionSearchSelect({
  champions = [],
  value = "",
  onChange,
  placeholder = "Buscar campeón...",
  allowEmpty = false,
  emptyLabel = "Sin rival específico",
  valueField = "id", // "id" | "name"
  accent = "gold", // "gold" | "rose"
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const containerRef = useRef(null);
  const inputRef = useRef(null);

  const selectedChamp = useMemo(() => {
    if (!value) return null;
    const normVal = normalizeText(value);
    return (
      champions.find(
        (c) => normalizeText(c[valueField]) === normVal || normalizeText(c.name) === normVal
      ) || null
    );
  }, [champions, value, valueField]);

  const filtered = useMemo(() => {
    const q = normalizeText(query);
    if (!q) return champions.slice(0, 24);
    return champions
      .filter(
        (c) => normalizeText(c.name).includes(q) || normalizeText(c.id).includes(q)
      )
      .slice(0, 20);
  }, [champions, query]);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
        setQuery("");
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const borderFocus =
    accent === "rose"
      ? "border-rose-500/50 focus-within:border-rose-400"
      : "border-hud-border focus-within:border-hextech-gold";

  const handleSelect = (champ) => {
    onChange(champ ? champ[valueField] : "");
    setOpen(false);
    setQuery("");
  };

  const handleKeyDown = (e) => {
    if (e.key === "Escape") {
      setOpen(false);
      setQuery("");
      inputRef.current?.blur();
    } else if (e.key === "Enter" && filtered.length > 0) {
      e.preventDefault();
      handleSelect(filtered[0]);
    }
  };

  return (
    <div ref={containerRef} className="relative w-48 sm:w-52">
      <div
        className={`flex items-center gap-2 rounded-xl border bg-obsidian px-2.5 py-1.5 transition ${borderFocus}`}
        onClick={() => {
          setOpen(true);
          inputRef.current?.focus();
        }}
      >
        {selectedChamp?.icon_url && !open ? (
          <img
            src={selectedChamp.icon_url}
            alt={selectedChamp.name}
            className="h-5 w-5 shrink-0 rounded-md border border-slate-700 object-cover"
          />
        ) : (
          <Search className="h-3.5 w-3.5 shrink-0 text-slate-400" />
        )}

        <input
          ref={inputRef}
          type="text"
          value={open ? query : selectedChamp?.name || value || ""}
          onFocus={() => {
            setOpen(true);
            setQuery("");
          }}
          onChange={(e) => {
            setQuery(e.target.value);
            if (!open) setOpen(true);
          }}
          onKeyDown={handleKeyDown}
          placeholder={selectedChamp ? selectedChamp.name : placeholder}
          className="w-full min-w-0 bg-transparent text-xs font-bold text-white placeholder-slate-400 outline-none"
        />

        {allowEmpty && value && (
          <button
            type="button"
            title="Quitar rival"
            onClick={(e) => {
              e.stopPropagation();
              handleSelect(null);
            }}
            className="shrink-0 rounded p-0.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-3 w-3" />
          </button>
        )}
      </div>

      {open && (
        <div className="absolute left-0 right-0 z-50 mt-1.5 max-h-64 overflow-y-auto rounded-xl border border-hud-border bg-hud-panel/95 p-1 shadow-2xl backdrop-blur-md">
          {allowEmpty && (
            <button
              type="button"
              onClick={() => handleSelect(null)}
              className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-semibold text-slate-400 transition hover:bg-obsidian hover:text-white"
            >
              {emptyLabel}
            </button>
          )}

          {filtered.length > 0 ? (
            filtered.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => handleSelect(c)}
                className={`flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left transition hover:bg-obsidian ${
                  selectedChamp?.id === c.id ? "bg-hextech-gold/15 text-hextech-goldLight" : "text-slate-200"
                }`}
              >
                <img
                  src={c.icon_url}
                  alt={c.name}
                  className="h-6 w-6 shrink-0 rounded-md border border-slate-700 object-cover"
                />
                <span className="truncate text-xs font-bold">{c.name}</span>
              </button>
            ))
          ) : (
            <div className="px-3 py-2 text-center text-xs text-slate-500">
              Sin resultados para “{query}”
            </div>
          )}
        </div>
      )}
    </div>
  );
}
