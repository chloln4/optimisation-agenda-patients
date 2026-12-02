"""Interface web : dépôt d'un CSV de RDV -> planning optimisé à télécharger.

    python app.py      puis ouvrir http://127.0.0.1:5000
"""
import io
import os
import sys
import tempfile
import uuid

from flask import Flask, abort, render_template_string, request, send_file

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "hospital_planner"))

from src.config import SOLVER_TIME_LIMIT  # noqa: E402
from src.pipeline import load_input, optimize  # noqa: E402

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 100 Mo

# Résultats gardés en mémoire le temps de la session (application locale)
RESULTS = {}

PAGE = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Optimisation de l'agenda patients</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 760px; margin: 40px auto; padding: 0 16px; color: #1f2937; }
  h1 { font-size: 1.5rem; }
  form { display: grid; gap: 12px; padding: 16px; border: 1px solid #e5e7eb; border-radius: 8px; }
  label { display: grid; gap: 4px; font-weight: 600; }
  input { font: inherit; padding: 6px; }
  button { font: inherit; padding: 8px 14px; background: #2563eb; color: white; border: 0; border-radius: 6px; cursor: pointer; }
  button:disabled { background: #9ca3af; }
  .hint { font-weight: 400; color: #6b7280; font-size: .9rem; }
  .error { color: #b91c1c; }
  table { border-collapse: collapse; margin: 16px 0; }
  td { padding: 4px 12px; border-bottom: 1px solid #f1f2f4; }
  td:last-child { text-align: right; font-weight: 600; }
  a.dl { display: inline-block; margin-top: 8px; padding: 8px 14px; background: #059669; color: white; border-radius: 6px; text-decoration: none; }
</style>
</head>
<body>
<h1>Optimisation de l'agenda patients</h1>
<p>Regroupe sur une même journée les rendez-vous d'un même patient pour limiter ses allers-retours.</p>

<form method="post" action="/optimiser" enctype="multipart/form-data" onsubmit="this.querySelector('button').disabled=true; this.querySelector('button').textContent='Optimisation en cours…'">
  <label>Fichier des rendez-vous (CSV)
    <input type="file" name="fichier" accept=".csv" required>
    <span class="hint">Export brut de l'hôpital ou fichier déjà complété (colonnes distance, temps_avance_requis).</span>
  </label>
  <label>Optimiser les RDV à partir du
    <input type="date" name="depuis" value="{{ depuis }}">
    <span class="hint">Vide : aujourd'hui.</span>
  </label>
  <label>Temps maximal de calcul (secondes)
    <input type="number" name="limite" min="5" max="600" value="{{ limite }}">
  </label>
  <label style="font-weight:400"><span><input type="checkbox" name="geocodage" checked>
    Calculer les distances (envoie les noms de communes, et seulement eux, au géocodeur ArcGIS)</span>
  </label>
  <button type="submit">Optimiser</button>
</form>

{% if error %}<p class="error">{{ error }}</p>{% endif %}

{% if m %}
<h2>Résultat ({{ status }})</h2>
<table>
  <tr><td>RDV dans le fichier (à partir de la date choisie)</td><td>{{ m.nb_rdv }}</td></tr>
  <tr><td>RDV optimisés</td><td>{{ m.nb_rdv_optimises }}</td></tr>
  <tr><td>RDV changés de jour</td><td>{{ m.nb_rdv_decales }}</td></tr>
  <tr><td>Décalage maximal</td><td>{{ m.decalage_max_jours }} jours</td></tr>
  <tr><td>Jours de venue évités</td><td>{{ m.visites_evitees }}</td></tr>
  <tr><td>Patients dont le nombre de venues baisse</td><td>{{ m.patients_ameliores }}</td></tr>
  {% if m.km_economises is defined %}
  <tr><td>Distance économisée</td><td>{{ "%.0f"|format(m.km_economises) }} km</td></tr>
  <tr><td>CO₂ économisé</td><td>{{ "%.1f"|format(m.co2_kg_economise) }} kg</td></tr>
  {% endif %}
</table>
<a class="dl" href="/resultat/{{ rid }}">Télécharger le planning optimisé (CSV)</a>
<p class="hint">Ouvrez ce fichier dans l'interface « planning-rdv » pour comparer les plannings avant et après.</p>
{% endif %}
</body>
</html>"""


def render(**kwargs):
    defaults = {"depuis": "", "limite": SOLVER_TIME_LIMIT}
    defaults.update(kwargs)
    return render_template_string(PAGE, **defaults)


@app.route("/")
def index():
    return render()


@app.route("/optimiser", methods=["POST"])
def optimiser():
    fichier = request.files.get("fichier")
    depuis = request.form.get("depuis") or None
    try:
        limite = max(5, min(600, int(request.form.get("limite") or SOLVER_TIME_LIMIT)))
    except ValueError:
        limite = SOLVER_TIME_LIMIT
    if not fichier or not fichier.filename.lower().endswith(".csv"):
        return render(error="Déposez un fichier CSV.", depuis=depuis or "", limite=limite), 400

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "rdv.csv")
        fichier.save(path)
        try:
            df = load_input(path, complete_path=None, use_network=bool(request.form.get("geocodage")))
            result = optimize(df, reference_date=depuis, time_limit=limite)
        except (ValueError, KeyError) as e:
            return render(error=f"Fichier non reconnu : {e}", depuis=depuis or "", limite=limite), 400

    rid = uuid.uuid4().hex
    RESULTS[rid] = result.planning.to_csv(index=False).encode("utf-8")
    return render(m=result.metrics, status=result.status.replace("_", " "), rid=rid,
                  depuis=depuis or "", limite=limite)


@app.route("/resultat/<rid>")
def resultat(rid):
    data = RESULTS.get(rid)
    if data is None:
        abort(404)
    return send_file(io.BytesIO(data), mimetype="text/csv", as_attachment=True,
                     download_name="planning_optimise.csv")


if __name__ == "__main__":
    print("Interface : http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=os.environ.get("FLASK_DEBUG") == "1")
