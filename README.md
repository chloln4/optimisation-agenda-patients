# Optimisation de l'Agenda Patient

## Objectif du projet

Ce projet optimise l'agenda des rendez-vous des patients de l'hôpital afin de **minimiser le nombre d'allers-retours entre le domicile et l'établissement**.

Les rendez-vous d'un même patient sont regroupés sur une même journée, dans un ordre médicalement cohérent, en déplaçant le moins possible les dates d'origine. L'outil chiffre ensuite les jours de venue évités, les kilomètres et le CO₂ économisés.

---

## Fonctionnement

| Étape | Fichier | Rôle |
| :--- | :--- | :--- |
| Préparation | `hospital_planner/src/infrastructure/geocoding.py` | Temps d'avance requis, distance domicile-hôpital (géocodage des communes, mis en cache), identifiant de RDV. |
| Règles métier | `hospital_planner/src/domain/` | Catégorie d'acte, durées, RDV de contrôle, choix des patients à regrouper. |
| Optimisation | `hospital_planner/src/solver/builder.py` | Modèle de programmation par contraintes (OR-Tools CP-SAT). |
| Indicateurs | `hospital_planner/src/analysis/` | Jours de venue évités, décalages, distance et CO₂ économisés. |
| Interface web | `app.py` | Dépôt du CSV, choix de la date, téléchargement du planning optimisé. |
| Visualisation | `frontend/planning-rdv/` | Application React : planning réel et planning optimisé, jour par jour. |

### Règles de l'optimisation

- **Patients concernés** : 2 à 8 RDV sur au moins 2 jours, tous compris dans une fenêtre de 90 jours ; les 200 patients au plus fort potentiel (nombre de RDV × nombre de jours).
- **Patients exclus** : suivi répétitif (même acte répété à 6 jours ou plus d'écart), séance prévue plus de 6 mois avant une imagerie.
- **Contraintes** : tous les RDV du patient le même jour, entre 8 h et 18 h, sans chevauchement (temps d'avance compris) ; imagerie avant consultation et avant séance (en hôpital de jour : imagerie le matin, consultation l'après-midi) ; une UF réalisatrice ne traite qu'un patient à la fois.
- **Objectif** : décaler le moins possible les RDV (dix fois moins pour les RDV de contrôle), journées compactes, peu d'attente entre deux RDV.

Tous les paramètres sont regroupés dans `hospital_planner/src/config.py`.

**Limite connue** : la capacité des UF n'est vérifiée qu'entre RDV optimisés. Un RDV déplacé peut chevaucher un RDV non optimisé de la même UF.

---

## Installation

Prérequis : **Python 3.12** ; **Node.js** seulement pour l'interface React.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
source .venv/bin/activate         # macOS / Linux
pip install -r requirements.txt
```

---

## Utilisation

### Essai rapide avec des données fictives

```bash
python hospital_planner/main.py --entree exemples/rdv_exemple.csv --depuis 2026-01-05 --sans-geocodage --sortie exemples/planning_exemple.csv
```

### Sur les données de l'hôpital

Placez l'export brut dans `data/data_brut.csv` (le dossier `data/` n'est **jamais versionné** : les fichiers contiennent des données de patients), puis :

```bash
python hospital_planner/main.py --depuis 2025-12-15
```

| Option | Rôle |
| :--- | :--- |
| `--entree` | CSV brut ou déjà complété (défaut : `data/hospital_complete.csv` s'il existe, sinon `data/data_brut.csv`) |
| `--sortie` | Planning optimisé (défaut : `data/planning_optimise.csv`) |
| `--depuis` | Seuls les RDV à partir de cette date sont optimisés (défaut : aujourd'hui) |
| `--limite-temps` | Durée maximale de calcul en secondes (défaut : 60) |
| `--sans-geocodage` | N'interroge pas ArcGIS ; les distances inconnues valent 0 |

Au premier lancement sur le fichier brut, les noms de communes (et seulement eux) sont envoyés au géocodeur ArcGIS. Les coordonnées sont gardées dans `data/cache_villes.csv` et le fichier complété dans `data/hospital_complete.csv`, ce qui évite de recommencer.

### Interface web

```bash
python app.py
```

Ouvrez http://127.0.0.1:5000, déposez le CSV, choisissez la date et lancez l'optimisation. Les indicateurs s'affichent et le planning optimisé se télécharge.

### Visualiser avant / après

```bash
cd frontend/planning-rdv
npm install
npm run dev
```

Dans l'onglet « Planning réel », importez `planning_optimise.csv` et choisissez le mois. L'onglet « Planning optimisé » affiche alors les nouveaux horaires, avec les RDV déplacés en vert et leur date d'origine.

---

## Format des données

Colonnes utilisées dans le CSV brut (séparateur virgule ou point-virgule) :

`IPP`, `DateRDV` (JJ/MM/AAAA ou AAAA-MM-JJ), `HeureRDV`, `Durée`, `Libellé_long_acte`, `Type_acte`, `Libellé_du_secteur`, `UF_réalisatrice`, `Ville`, et si disponibles `Code_acte` et `temps_avance_requis`.

Colonnes ajoutées au planning optimisé : `DateRDV_avant`, `HeureRDV_avant`, `DateRDV_apres`, `HeureRDV_apres`, `Fin_apres`, `Optimise`, `Jour_decale`, `Nb_jours_decalage`, `cat_acte`, `dur_eff`, `adv_eff`, `is_control_fixed`, `co2_kg_trajet`, `jours_economises`, `km_economises`, `co2_kg_economise`.

---

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest hospital_planner/tests
```

Les tests utilisent les données fictives de `hospital_planner/exemples.py`. Ils vérifient les règles métier, le calcul du CO₂ et le planning produit : même jour par patient, horaires, absence de chevauchement, ordre imagerie puis consultation, cas à ne pas déplacer. Ils couvrent aussi l'interface web.
