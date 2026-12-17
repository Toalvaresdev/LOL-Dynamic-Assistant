---
description: Reglas de arquitectura, meta de LoL y entorno Windows/Tauri v2 para LoL Dynamic Build Assistant
---

# LoL Dynamic Build Assistant — Project Rules

## 1. Datos de Parche y Data Dragon (Riot API)
- Antes de hardcodear IDs de ítems o runas, verificar siempre los IDs vigentes contra la caché local (`backend/cache/item_*_es_MX.json` y `backend/cache/runesReforged_*_es_MX.json`) o consultar u.gg/Data Dragon.
- Nunca usar IDs retirados de runas (ej. `8138` Colección de Ojos → usar `8140` Recuerdos Macabros en Dominación slot 2).
- Excluir botas Tier 3 de Proezas de Fuerza (`3168`, `3170–3176`) de las recomendaciones de tienda, pero incluirlas siempre en `UPGRADED_BOOTS_IDS` para que el motor reconozca que el jugador ya tiene botas mejoradas.
- No etiquetar ítems defensivos como `ANTI_TANK` solo porque mencionen "vida máxima" propia; exigir penetración porcentual o daño por vida máxima **del objetivo**.

## 2. Arquetipos, Runas y Motor de Recomendación
- Mantener separados: `AD_CARRY`, `AD_ASSASSIN`, `AD_BRUISER`, `AP_MAGE`, `AP_ASSASSIN`, `TANK` y `ENCHANTER_SUPPORT`.
- **Soportes (`utility`):** Solo asignar `ENCHANTER_SUPPORT` (Aery/Revitalizar) a verdaderos encantadores (Lulu, Soraka, Janna, Nami, Sona, Yuumi, Milio, Karma, Renata, Seraphine). Los magos soporte (Neeko, Lux, Brand, Zyra, Vel'Koz, Xerath, Morgana) deben mantener runas de `AP_MAGE` (Cometa Arcano + Inspiración) conservando *Atlas Mundial* como inicio.
- **Magos de Burst vs Poke:** Magos de burst en Mid (Annie, Ahri, LeBlanc, Vex, Lissandra, Zoe, Fizz, Ekko) priorizan **Electrocutar + Prender**; magos de poke/control priorizan **Cometa Arcano**.
- **Asesinos AD:** Priorizar **Electrocutar** contra equipos frágiles y cambiar a **Conquistador** solo ante `>= 2` tanques pesados; nunca recomendar ítems de tanque puro (*Cota de Espinas*, *Arnés de Protoplasma*) a asesinos o tiradores.
- **Fase de 1er Ítem Núcleo:** Si el jugador tiene `0` ítems completos (sin contar botas), priorizar siempre el 1er ítem Core del campeón (y sus componentes comprables) antes que botas o defensa situacional.
- **Amenazas Enemigas Dinámicas:** Ajustar el daño AD/AP base de cada enemigo según los ítems que realmente arma en partida (evita falsos positivos de AP en campeones reworkeados como Corki AD).
- **Champ Select LCU:** Distinguir entre preselección (*hover*, `championPickIntent`) y bloqueo definitivo (`completed == True` en `actions`) para no salir de `CHAMP_SELECT_PICK` antes de fijar campeón.

## 3. Groq AI Coach y UI
- Si el modelo auto-seleccionado de Groq es de razonamiento (`gpt-oss`, `qwen3`), enviar `reasoning_effort="low"` y `max_completion_tokens >= 200` para evitar respuestas vacías.
- Ocultar el bloque del Coach IA en el frontend si `tactical_tip` coincide con la razón determinística del ítem #1 (nunca duplicar texto).

## 4. Entorno Windows, Scripts `.bat` y Tauri v2
- En `frontend/vite.config.js`, mantener siempre `server.watch.ignored: ["**/src-tauri/**"]` para evitar errores `EBUSY` en Windows durante compilaciones de Cargo.
- En scripts `.bat`, usar etiquetas `goto` en lugar de bloques `if (...) else (...)` cuando haya texto con paréntesis o `PATH` con `Program Files (x86)`, y reutilizar puertos `8000` y `5173` si ya están activos.
