import React, { useMemo, useRef, useState } from "react";
import Papa from "papaparse";

/* ================== Helpers généraux ================== */

function parseIntSafe(v, fallback = 0) {
  if (v === null || v === undefined || v === "") return fallback;
  const n = Number(String(v).replace(/[^0-9.-]/g, ""));
  return Number.isFinite(n) ? n : fallback;
}

function parseFloatSafe(v, fallback = null) {
  if (v === null || v === undefined || v === "") return fallback;
  const n = Number(String(v).replace(/[^0-9.-]/g, ""));
  return Number.isFinite(n) ? n : fallback;
}

function parseDateAny(s) {
  if (!s) return null;
  const txt = String(s).trim();
  // YYYY-MM-DD
  if (/^\d{4}-\d{2}-\d{2}$/.test(txt)) return new Date(txt + "T00:00:00");
  // DD/MM/YYYY
  if (/^\d{2}\/\d{2}\/\d{4}$/.test(txt)) {
    const [d, m, y] = txt.split("/").map(Number);
    return new Date(y, m - 1, d);
  }
  const d = new Date(txt);
  return isNaN(d) ? null : d;
}

function parseTimeAny(s) {
  if (s === null || s === undefined || s === "") return { h: 0, m: 0 };
  const t = String(s).trim().toLowerCase().replace("h", ":");
  if (/^\d{1,2}$/.test(t)) return { h: Number(t), m: 0 };
  const m = t.match(/^(\d{1,2}):(\d{2})$/);
  if (m) return { h: Number(m[1]), m: Number(m[2]) };
  return { h: 0, m: 0 };
}

function sameDay(a, b) {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

function hhmm(d) {
  return d.toTimeString().slice(0, 5);
}

function addDays(d, n) {
  const x = new Date(d);
  x.setDate(x.getDate() + n);
  return x;
}

function formatFR(d) {
  return d.toLocaleDateString("fr-FR", {
    weekday: "long",
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
}

function toDateInputValue(d) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function pad2(n) {
  return String(n).padStart(2, "0");
}

function getDaysOfMonth(year, month0) {
  const days = [];
  const d = new Date(year, month0, 1);
  while (d.getMonth() === month0) {
    days.push(new Date(d));
    d.setDate(d.getDate() + 1);
  }
  return days;
}

/* ================== Colonnes optionnelles ================== */

const OPTIONAL_COLS = [
  {
    id: "ipp",
    label: "IPP",
    accessor: (e) => e.ipp || "—",
  },
  {
    id: "codeActe",
    label: "Code acte",
    accessor: (e) => e.codeActe || "—",
  },
  {
    id: "secteur",
    label: "Secteur",
    accessor: (e) => e.secteur || "—",
  },
  {
    id: "distance",
    label: "Distance",
    accessor: (e) =>
      e.distance != null ? `${e.distance.toFixed(1)} km` : "—",
  },
  {
    id: "specialite",
    label: "Spécialité acte",
    accessor: (e) => e.specialite || "—",
  },
  {
    id: "uf_med",
    label: "UF médicale",
    accessor: (e) => e.uf_med || "—",
  },
  {
    id: "uf_hosp",
    label: "UF d'hospitalisation",
    accessor: (e) => e.uf_hosp || "—",
  },
  {
    id: "ville",
    label: "Ville",
    accessor: (e) => e.ville || "—",
  },
  {
    id: "lit",
    label: "N° lit",
    accessor: (e) => e.lit || "—",
  },
  {
    id: "chambre",
    label: "N° chambre",
    accessor: (e) => e.chambre || "—",
  },
];

const OPTIONAL_COLS_MAP = OPTIONAL_COLS.reduce((acc, col) => {
  acc[col.id] = col;
  return acc;
}, {});

/* ================== App principale ================== */

export default function App() {
  const [tab, setTab] = useState("real"); // "real" | "optimized"
  const [rows, setRows] = useState([]);

  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const [period, setPeriod] = useState(null); // { year, month }
  const [currentDay, setCurrentDay] = useState(today);
  const [query, setQuery] = useState("");

  // Construction des événements à partir des lignes CSV
  const events = useMemo(() => {
    return rows
      .map((r, i) => {
        const jour =
          parseDateAny(r.DateRDV || r.date || r.Date || r.Jour) || null;
        if (!jour) return null;

        const { h, m } = parseTimeAny(r.HeureRDV || r.heure || r.Heure);

        const start = new Date(jour);
        start.setHours(h, m, 0, 0);

        const dur = parseIntSafe(r.Durée ?? r.duree ?? r.Duration, 20);
        const end = new Date(start.getTime() + dur * 60000);

        const advance = parseIntSafe(
          r.temps_avance_requis ?? r.CheckIn ?? r["Temps_avance"],
          0
        );

        const distance = parseFloatSafe(r.distance ?? r.Distance, null);

        // Colonnes ajoutées par hospital_planner (planning optimisé)
        let optStart = null;
        let optEnd = null;
        const jourApres = parseDateAny(r.DateRDV_apres);
        if (jourApres) {
          const t = parseTimeAny(r.HeureRDV_apres);
          optStart = new Date(jourApres);
          optStart.setHours(t.h, t.m, 0, 0);
          const durOpt = parseIntSafe(r.dur_eff, dur);
          optEnd = new Date(optStart.getTime() + durOpt * 60000);
        }
        const optimise = String(r.Optimise).toLowerCase() === "true";
        const decalage = parseIntSafe(r.Nb_jours_decalage, 0);

        return {
          id:
            r.id_rdv ??
            r.ID ??
            r.Id ??
            `${start.getTime()}-${r.IPP ?? i}`,
          nom: r.Nom || r.nom || "",
          prenom: r.Prénom || r.Prenom || r.prenom || "",
          civilite: r.Civilite || "",
          dateNaiss: r.DateNaiss || "",
          ipp: r.IPP || "",
          secteur:
            r.Libellé_du_secteur || r.secteur || r.Salle || "(Secteur inconnu)",
          typeActe: r.Type_acte || "",
          codeActe: r.Code_acte || "",
          libelleLongActe: r.Libellé_long_acte || "",
          specialite: r["Spécialité_de_lacte"] || "",
          uf_med: r.UF_Médicale || "",
          uf_dem: r.UF_demandeuse || "",
          uf_real: r.UF_réalisatrice || "",
          uf_hosp: r.UF_dHospitalisation || "",
          uf_hosp_lib: r.UF_et_Libellé_dHospitalisation || "",
          uf_med_lib: r.UF_et_Libellé_Médicale || "",
          lit: r["Numéro_de_lit"] || "",
          chambre: r["Numéro_de_chambre"] || "",
          ville: r.Ville || "",
          codePostal: r.CodePostal || "",
          distance,
          start,
          end,
          dur,
          advance,
          optStart,
          optEnd,
          optimise,
          decalage,
          raw: r,
        };
      })
      .filter(Boolean);
  }, [rows]);

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", padding: 20 }}>
      <h1 style={{ marginBottom: 8 }}>Outil de planning (commande entreprise)</h1>

      {/* Onglets */}
      <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
        <button
          onClick={() => setTab("real")}
          style={{
            padding: "6px 12px",
            borderRadius: 6,
            border: "1px solid #ccc",
            background: tab === "real" ? "#dbeafe" : "white",
          }}
        >
          Planning réel (CSV)
        </button>
        <button
          onClick={() => setTab("optimized")}
          style={{
            padding: "6px 12px",
            borderRadius: 6,
            border: "1px solid #ccc",
            background: tab === "optimized" ? "#dbeafe" : "white",
          }}
        >
          Planning optimisé
        </button>
      </div>

      {tab === "real" && (
        <PlanningReel
          rows={rows}
          setRows={setRows}
          events={events}
          period={period}
          setPeriod={setPeriod}
          currentDay={currentDay}
          setCurrentDay={setCurrentDay}
          query={query}
          setQuery={setQuery}
          today={today}
        />
      )}

      {tab === "optimized" && (
        <PlanningOptimise
          baseEvents={events}
          period={period}
          currentDay={currentDay}
          query={query}
        />
      )}
    </div>
  );
}

/* ================== Onglet 1 : Planning réel ================== */

function PlanningReel({
  rows,
  setRows,
  events,
  period,
  setPeriod,
  currentDay,
  setCurrentDay,
  query,
  setQuery,
  today,
}) {
  const [selected, setSelected] = useState(null);
  const fileRef = useRef(null);

  // Colonnes optionnelles visibles
  const [visibleCols, setVisibleCols] = useState([
    "codeActe",
    "secteur",
    "distance",
  ]);

  const toggleCol = (id) => {
    setVisibleCols((prev) =>
      prev.includes(id) ? prev.filter((c) => c !== id) : [...prev, id]
    );
  };

  // Saisie période MM/AAAA
  const handlePeriodText = (txt) => {
    const value = txt.trim();
    const match = /^(\d{2})\/(\d{4})$/.exec(value);

    if (!match) {
      setPeriod(null);
      return;
    }

    const month = Number(match[1]);
    const year = Number(match[2]);

    if (month < 1 || month > 12) {
      alert("Mois invalide (doit être entre 01 et 12).");
      return;
    }

    const month0 = month - 1;
    const d0 = new Date(year, month0, 1);
    d0.setHours(0, 0, 0, 0);

    setPeriod({ year, month: month0 });
    setCurrentDay(d0);
  };

  // Import CSV (pas bloqué si period null)
  const handleCSV = (file) => {
    Papa.parse(file, {
      header: true,
      skipEmptyLines: true,
      complete: ({ data }) => {
        const arr = Array.isArray(data) ? data : [];
        setRows(arr);

        if (!period) {
          console.log(
            "CSV importé. Choisissez une période (MM/AAAA) pour afficher le mois."
          );
          return;
        }

        const d0 = new Date(period.year, period.month, 1);
        d0.setHours(0, 0, 0, 0);
        setCurrentDay(d0);
      },
    });
  };

  const daysInMonth = useMemo(() => {
    if (!period) return [];
    return getDaysOfMonth(period.year, period.month);
  }, [period]);

  // Filtrer events sur la période + jour + recherche
  const dayEvents = useMemo(() => {
    const q = query.trim().toLowerCase();

    return events
      .filter((e) => {
        if (!period) return false;
        return (
          e.start.getFullYear() === period.year &&
          e.start.getMonth() === period.month
        );
      })
      .filter((e) => sameDay(e.start, currentDay))
      .filter((e) => {
        if (!q) return true;
        const blob = [
          e.nom,
          e.prenom,
          e.ipp,
          e.secteur,
          e.typeActe,
          e.codeActe,
          e.specialite,
          e.uf_med,
          e.uf_hosp,
          e.ville,
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        return blob.includes(q);
      })
      .sort((a, b) => a.start - b.start);
  }, [events, period, currentDay, query]);

  const monthInputValue = period
    ? `${pad2(period.month + 1)}/${period.year}`
    : "";

  return (
    <div>
      {/* Choix période */}
      <div
        style={{
          padding: 12,
          borderRadius: 8,
          border: "1px solid #e5e7eb",
          background: "#f9fafb",
          marginBottom: 12,
        }}
      >
        <div style={{ marginBottom: 6, fontWeight: 600 }}>
          1️⃣ Choisissez une période (format : MM/AAAA)
        </div>

        <input
          type="text"
          placeholder="Exemple : 03/2023"
          defaultValue={monthInputValue}
          onChange={(e) => handlePeriodText(e.target.value)}
          style={{
            padding: 6,
            borderRadius: 6,
            border: "1px solid #ccc",
            minWidth: 120,
          }}
        />

        {!period && (
          <div style={{ marginTop: 6, color: "#4b5563", fontSize: 13 }}>
            ℹ️ Importez d'abord un CSV, puis tapez le mois que vous voulez visualiser
            (par exemple 03/2023). Vous pourrez changer de mois ensuite sans
            réimporter le fichier.
          </div>
        )}
      </div>

      {/* Barre d'actions + import */}
      <div
        style={{
          display: "flex",
          gap: 8,
          alignItems: "center",
          flexWrap: "wrap",
          margin: "12px 0",
        }}
      >
        <button onClick={() => setCurrentDay((d) => addDays(d, -1))}>
          ⬅️ Jour précédent
        </button>
        <strong style={{ minWidth: 260 }}>
          {period ? formatFR(currentDay) : "Aucun jour sélectionné"}
        </strong>
        <button onClick={() => setCurrentDay((d) => addDays(d, 1))}>
          Jour suivant ➡️
        </button>

        <input
          type="date"
          value={period ? toDateInputValue(currentDay) : ""}
          onChange={(e) => {
            const v = e.target.value;
            if (v) {
              const d = new Date(v + "T00:00:00");
              if (!isNaN(d)) setCurrentDay(d);
            }
          }}
          style={{
            padding: 6,
            borderRadius: 6,
            border: "1px solid #ccc",
            minWidth: 160,
          }}
        />

        <input
          type="text"
          placeholder="Rechercher (nom, IPP, acte, UF...)"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          style={{
            flex: 1,
            minWidth: 200,
            padding: 6,
            border: "1px solid #ccc",
            borderRadius: 6,
          }}
        />

        <input
          ref={fileRef}
          type="file"
          accept=".csv"
          style={{ display: "none" }}
          onChange={(e) =>
            e.target.files?.[0] && handleCSV(e.target.files[0])
          }
        />
        <button onClick={() => fileRef.current?.click()}>
          📄 Importer CSV
        </button>
      </div>

      {/* Menu des colonnes optionnelles */}
      <details
        style={{
          marginBottom: 12,
          padding: 8,
          borderRadius: 8,
          border: "1px solid #e5e7eb",
          background: "#f9fafb",
        }}
      >
        <summary style={{ cursor: "pointer", fontWeight: 600 }}>
          Colonnes supplémentaires à afficher
        </summary>
        <div
          style={{
            marginTop: 8,
            display: "flex",
            flexWrap: "wrap",
            gap: 12,
          }}
        >
          {OPTIONAL_COLS.map((col) => (
            <label key={col.id} style={{ fontSize: 13 }}>
              <input
                type="checkbox"
                checked={visibleCols.includes(col.id)}
                onChange={() => toggleCol(col.id)}
                style={{ marginRight: 4 }}
              />
              {col.label}
            </label>
          ))}
        </div>
      </details>

      {/* Mini calendrier type macOS */}
      {period && (
        <MonthCalendar
          period={period}
          daysInMonth={daysInMonth}
          currentDay={currentDay}
          onSelectDay={setCurrentDay}
          events={events}
        />
      )}

      {/* Tableau du jour */}
      {period && rows.length > 0 ? (
        dayEvents.length === 0 ? (
          <div style={{ color: "#666", padding: "12px 0" }}>
            Aucun RDV pour ce jour dans la période sélectionnée.
          </div>
        ) : (
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr style={{ background: "#f6f7f9" }}>
                <th style={th}>Heure</th>
                <th style={th}>Nom</th>
                <th style={th}>Prénom</th>
                <th style={th}>Durée</th>
                {visibleCols.map((id) => (
                  <th key={id} style={th}>
                    {OPTIONAL_COLS_MAP[id].label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dayEvents.map((e) => {
                const arrivee = new Date(
                  e.start.getTime() - e.advance * 60000
                );
                return (
                  <tr
                    key={e.id}
                    onClick={() => setSelected(e)}
                    style={{ cursor: "pointer" }}
                  >
                    <td style={td}>
                      {hhmm(e.start)}–{hhmm(e.end)}
                    </td>
                    <td style={td}>{e.nom || "—"}</td>
                    <td style={td}>{e.prenom || "—"}</td>
                    <td style={td}>{e.dur} min</td>
                    {visibleCols.map((id) => (
                      <td key={id} style={td}>
                        {OPTIONAL_COLS_MAP[id].accessor(e)}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        )
      ) : (
        <div style={{ color: "#666", padding: "12px 0" }}>
          Importez un CSV et choisissez une période pour voir le détail par
          jour.
        </div>
      )}

      {/* Détails RDV */}
      {selected && (
        <div style={panel}>
          <h3>Détails du rendez-vous (réel)</h3>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 8,
            }}
          >
            <Field label="Nom" value={selected.nom || "—"} />
            <Field label="Prénom" value={selected.prenom || "—"} />
            <Field label="Civilité" value={selected.civilite || "—"} />
            <Field label="Date de naissance" value={selected.dateNaiss || "—"} />
            <Field label="IPP" value={selected.ipp || "—"} />
            <Field label="Secteur" value={selected.secteur} />
            <Field label="Type d'acte" value={selected.typeActe || "—"} />
            <Field label="Code acte" value={selected.codeActe || "—"} />
            <Field
              label="Libellé long acte"
              value={selected.libelleLongActe || "—"}
            />
            <Field label="Spécialité" value={selected.specialite || "—"} />
            <Field label="UF médicale" value={selected.uf_med || "—"} />
            <Field
              label="UF d'hospitalisation"
              value={selected.uf_hosp_lib || selected.uf_hosp || "—"}
            />
            <Field label="UF réalisatrice" value={selected.uf_real || "—"} />
            <Field label="Ville" value={selected.ville || "—"} />
            <Field label="Code postal" value={selected.codePostal || "—"} />
            <Field label="N° chambre" value={selected.chambre || "—"} />
            <Field label="N° lit" value={selected.lit || "—"} />
            <Field
              label="Distance"
              value={
                selected.distance != null
                  ? `${selected.distance.toFixed(1)} km`
                  : "—"
              }
            />
            <Field
              label="Plage horaire"
              value={`${formatFR(selected.start)} ${hhmm(
                selected.start
              )}–${hhmm(selected.end)} (${selected.dur} min)`}
            />
          </div>
          <div style={{ marginTop: 8 }}>
            <button onClick={() => setSelected(null)}>Fermer</button>
          </div>
        </div>
      )}
    </div>
  );
}

/* ================== Mini calendrier type macOS ================== */

function MonthCalendar({ period, daysInMonth, currentDay, onSelectDay, events }) {
  if (!period) return null;

  const firstOfMonth = new Date(period.year, period.month, 1);
  const day = firstOfMonth.getDay(); // 0=dim,1=lun,...
  const offset = day === 0 ? 6 : day - 1;

  const startDisplay = new Date(period.year, period.month, 1 - offset);
  startDisplay.setHours(0, 0, 0, 0);

  const cells = [];
  for (let i = 0; i < 42; i++) {
    const d = new Date(startDisplay);
    d.setDate(startDisplay.getDate() + i);
    d.setHours(0, 0, 0, 0);
    cells.push(d);
  }

  const counts = {};
  events.forEach((e) => {
    if (
      e.start.getFullYear() === period.year &&
      e.start.getMonth() === period.month
    ) {
      const key = e.start.toDateString();
      counts[key] = (counts[key] || 0) + 1;
    }
  });

  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const dayHeaders = ["L", "M", "M", "J", "V", "S", "D"];

  return (
    <div style={{ marginBottom: 16 }}>
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(7, 1fr)",
          gap: 0,
          background: "#e5e5e5",
          borderRadius: 8,
          padding: 6,
          paddingBottom: 0,
        }}
      >
        {dayHeaders.map((h) => (
          <div
            key={h}
            style={{
              textAlign: "center",
              fontSize: 12,
              fontWeight: 600,
              paddingBottom: 4,
            }}
          >
            {h}
          </div>
        ))}
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(7, 1fr)",
          gap: 0,
          background: "#e5e5e5",
          borderRadius: 8,
          padding: 6,
          paddingTop: 4,
        }}
      >
        {cells.map((d) => {
          const inMonth = d.getMonth() === period.month;
          const isSelected = sameDay(d, currentDay);
          const isToday = sameDay(d, today);
          const nb = counts[d.toDateString()] || 0;

          let color = "#111827";
          if (!inMonth) color = "#9ca3af";
          if (isToday && inMonth && !isSelected) color = "#b91c1c";

          return (
            <button
              key={d.toISOString()}
              onClick={() => onSelectDay(d)}
              style={{
                border: "none",
                background: "transparent",
                padding: 4,
                cursor: "pointer",
                textAlign: "center",
              }}
            >
              <div
                style={{
                  width: 28,
                  height: 28,
                  margin: "0 auto",
                  borderRadius: "999px",
                  lineHeight: "28px",
                  fontSize: 12,
                  fontWeight: inMonth ? 600 : 400,
                  backgroundColor: isSelected ? "#111827" : "transparent",
                  color: isSelected ? "#ffffff" : color,
                }}
              >
                {d.getDate()}
              </div>
              {nb > 0 && inMonth && (
                <div
                  style={{
                    marginTop: 2,
                    fontSize: 10,
                    color: "#16a34a",
                  }}
                >
                  {nb} RDV
                </div>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}

/* ================== Onglet 2 : Planning optimisé ================== */

function PlanningOptimise({ baseEvents, period, currentDay, query }) {
  const [selected, setSelected] = useState(null);

  // Le planning optimisé vient du CSV produit par hospital_planner
  // (colonnes DateRDV_apres / HeureRDV_apres) ; sans ces colonnes, rien à afficher.
  const hasOptimizedColumns = baseEvents.some((e) => e.optStart);

  const optimizedEvents = useMemo(() => {
    return baseEvents
      .filter((e) => e.optStart)
      .map((e) => ({
        ...e,
        origStart: e.start,
        start: e.optStart,
        end: e.optEnd,
        dur: Math.round((e.optEnd - e.optStart) / 60000),
      }))
      .sort((a, b) => a.start - b.start);
  }, [baseEvents]);

  const stats = useMemo(() => {
    const opt = optimizedEvents.filter((e) => e.optimise);
    const daysBefore = new Map();
    const daysAfter = new Map();
    for (const e of opt) {
      if (!daysBefore.has(e.ipp)) daysBefore.set(e.ipp, new Set());
      if (!daysAfter.has(e.ipp)) daysAfter.set(e.ipp, new Set());
      daysBefore.get(e.ipp).add(toDateInputValue(e.origStart));
      daysAfter.get(e.ipp).add(toDateInputValue(e.start));
    }
    let saved = 0;
    for (const [ipp, set] of daysBefore) saved += set.size - daysAfter.get(ipp).size;
    return {
      optimises: opt.length,
      decales: opt.filter((e) => e.decalage !== 0).length,
      patients: daysBefore.size,
      saved,
    };
  }, [optimizedEvents]);

  const dayEvents = useMemo(() => {
    const q = query.trim().toLowerCase();

    return optimizedEvents
      .filter((e) => {
        if (!period) return false;
        return (
          e.start.getFullYear() === period.year &&
          e.start.getMonth() === period.month
        );
      })
      .filter((e) => sameDay(e.start, currentDay))
      .filter((e) => {
        if (!q) return true;
        const blob = [
          e.nom,
          e.prenom,
          e.ipp,
          e.secteur,
          e.typeActe,
          e.codeActe,
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        return blob.includes(q);
      })
      .sort((a, b) => a.start - b.start);
  }, [optimizedEvents, period, currentDay, query]);

  return (
    <div>
      {!hasOptimizedColumns ? (
        <p style={{ marginBottom: 8, color: "#b45309" }}>
          Importez dans l&apos;onglet « Planning réel » le fichier{" "}
          <code>planning_optimise.csv</code> produit par l&apos;optimiseur
          (<code>python app.py</code> ou <code>python hospital_planner/main.py</code>)
          pour voir le planning optimisé.
        </p>
      ) : (
        <p style={{ marginBottom: 8 }}>
          <strong>{stats.optimises}</strong> RDV optimisés pour{" "}
          <strong>{stats.patients}</strong> patients,{" "}
          <strong>{stats.decales}</strong> changés de jour,{" "}
          <strong>{stats.saved}</strong> jours de venue évités. Les lignes en
          vert ont été déplacées.
        </p>
      )}

      {!period && (
        <div style={{ color: "#b45309", padding: "8px 0" }}>
          Choisissez d&apos;abord une période et importez un CSV dans l&apos;onglet
          &quot;Planning réel&quot;.
        </div>
      )}

      {period && dayEvents.length === 0 ? (
        <div style={{ color: "#666", padding: "12px 0" }}>
          Aucun RDV optimisé pour ce jour (ou pas de CSV importé).
        </div>
      ) : null}

      {period && dayEvents.length > 0 && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ background: "#ecfdf5" }}>
              <th style={th}>Heure</th>
              <th style={th}>IPP</th>
              <th style={th}>Nom</th>
              <th style={th}>Acte</th>
              <th style={th}>Durée</th>
              <th style={th}>Avant optimisation</th>
            </tr>
          </thead>
          <tbody>
            {dayEvents.map((e) => {
              const moved =
                e.optimise &&
                (e.decalage !== 0 || hhmm(e.origStart) !== hhmm(e.start));
              return (
                <tr
                  key={e.id}
                  onClick={() => setSelected(e)}
                  style={{
                    cursor: "pointer",
                    background: moved ? "#ecfdf5" : undefined,
                  }}
                >
                  <td style={td}>
                    {hhmm(e.start)}–{hhmm(e.end)}
                  </td>
                  <td style={td}>{e.ipp || "—"}</td>
                  <td style={td}>{e.nom || "—"}</td>
                  <td style={td}>{e.libelleLongActe || e.codeActe || "—"}</td>
                  <td style={td}>{e.dur} min</td>
                  <td style={td}>
                    {moved
                      ? `${e.origStart.toLocaleDateString("fr-FR")} ${hhmm(e.origStart)}`
                      : "inchangé"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}

      {selected && (
        <div style={panel}>
          <h3>Détails du rendez-vous (optimisé)</h3>
          <Field label="Nom" value={selected.nom || "—"} />
          <Field label="Prénom" value={selected.prenom || "—"} />
          <Field label="Code acte" value={selected.codeActe || "—"} />
          <Field
            label="Plage horaire"
            value={`${formatFR(selected.start)} ${hhmm(
              selected.start
            )}–${hhmm(selected.end)} (${selected.dur} min)`}
          />
          <Field
            label="Avant optimisation"
            value={`${formatFR(selected.origStart)} ${hhmm(selected.origStart)}`}
          />
          <Field
            label="Décalage"
            value={
              selected.optimise
                ? `${selected.decalage} jour(s)`
                : "RDV non concerné par l'optimisation"
            }
          />
          <div style={{ marginTop: 8 }}>
            <button onClick={() => setSelected(null)}>Fermer</button>
          </div>
        </div>
      )}
    </div>
  );
}

/* ================== Présentation ================== */

const th = {
  textAlign: "left",
  padding: "8px 10px",
  borderBottom: "1px solid #e5e7eb",
  fontSize: 13,
};
const td = {
  padding: "8px 10px",
  borderBottom: "1px solid #f1f2f4",
  fontSize: 13,
};
const panel = {
  marginTop: 16,
  padding: 12,
  border: "1px solid #e5e7eb",
  borderRadius: 8,
  background: "#fafafa",
};

function Field({ label, value }) {
  return (
    <div>
      <div
        style={{
          fontSize: 11,
          color: "#6b7280",
          textTransform: "uppercase",
        }}
      >
        {label}
      </div>
      <div style={{ fontWeight: 600 }}>{value}</div>
    </div>
  );
}