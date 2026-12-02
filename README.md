# 🍅 Les exportations agricoles du Maroc : qui achète, quoi, et à quel prix ?

Analyse de 2010 à 2025 des exportations agricoles marocaines (tomates, agrumes, fruits rouges, avocats, huile d'olive…) : évolution des volumes et des valeurs, prix à l'export, pays clients, et prévision des prochaines années.

> ✅ Collecte et nettoyage automatisés · analyse exploratoire · dashboard Power BI (4 pages) · zoom sur les myrtilles

## ❓ Questions business

1. Quels produits rapportent le plus, et comment évoluent-ils depuis 2010 ?
2. Quels pays et quelles zones achètent les produits marocains ? Le Maroc dépend-il trop de l'Europe ?
3. Le prix moyen à l'export (USD/tonne) progresse-t-il plus vite que les volumes ?
4. Quelles exportations peut-on attendre pour les deux prochaines années ?

## 📦 Sources de données

| Source | Contenu | Accès |
|---|---|---|
| [UN Comtrade](https://comtradeplus.un.org/) — **source principale** | Exportations 2010–2025 par famille de produits (codes SH) et par pays client | API, clé gratuite |
| [FAOSTAT – Commerce](https://www.fao.org/faostat/en/#data/TCL) | Exportations 2010–2024 par produit détaillé (myrtilles, framboises…) + contrôle de cohérence | Téléchargement direct, sans compte |

## 🗂️ Structure

```
maroc-agri-exports/
├── src/
│   ├── config.py               # paramètres : produits, années, zones
│   ├── fao_utils.py            # fonctions de téléchargement FAOSTAT
│   ├── 01_collecte_fao.py      # FAOSTAT : produits détaillés
│   ├── 02_collecte_comtrade.py # UN Comtrade : familles de produits x pays clients
│   ├── 03_nettoyage.py         # nettoyage + indicateurs + contrôle qualité
│   ├── 05_collecte_myrtilles.py # myrtilles : Maroc + marché mondial
│   └── 06_analyse_myrtilles.py  # myrtilles : matrice des marchés d'opportunité
├── data/
│   ├── raw/                    # données brutes (non versionnées)
│   └── processed/              # données propres pour l'analyse et Power BI
├── notebooks/                  # 02_analyse_exploratoire.ipynb (phase 2)
├── dashboard/                  # fichier Power BI (phase 3)
└── reports/figures/            # graphiques exportés
```

## ▶️ Lancer le projet

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate   |   Mac/Linux : source .venv/bin/activate
pip install -r requirements.txt

# Clé API UN Comtrade gratuite (https://comtradedeveloper.un.org) à coller dans comtrade_key.txt

python src/01_collecte_fao.py
python src/02_collecte_comtrade.py
python src/03_nettoyage.py
```

## 🧹 Traitement des données

- Filtrage sur le Maroc, 8 familles de produits (Comtrade) et 12 produits détaillés (FAOSTAT), période 2010–2025
- Passage du format long au format large (une colonne par indicateur)
- Années manquantes rendues visibles et laissées vides, sans valeurs inventées
- Indicateurs calculés : prix à l'export (USD/t), croissance annuelle en valeur et en volume, part de chaque produit dans le panier
- Détection des prix unitaires aberrants (score z > 3)
- Pays clients : regroupement en zones (UE, Royaume-Uni, Afrique…), part de chaque pays par famille de produits, contrôle de la somme des pays par rapport au total « World »
- Contrôle croisé des deux sources (tomates : Comtrade vs FAOSTAT)
- Collecte reprenable : chaque réponse de l'API est mise en cache
- Poids déclarés à 0 traités comme valeurs manquantes
- Rapport automatique : `data/processed/controle_qualite.txt`

## 🛠️ Outils

Python (pandas, numpy, requests, matplotlib) · Jupyter · Prophet · Power BI · Git

## 📈 Principaux enseignements

1. **×4 en 15 ans** : les exportations du panier passent de 1,08 Md$ (2010) à 4,35 Md$ (2025), soit +9,7 % par an.
2. **Les fruits rouges ×23** (50 M$ → 1,16 Md$), portés par les myrtilles et les framboises, vendus ~6 500 USD/t contre ~1 800 pour la tomate.
3. **La valeur progresse plus vite que les volumes** : valeur ×4,0 pour des volumes ×1,8 (prix moyen implicite ×2,3).
4. **Le Royaume-Uni a remplacé la Russie** : 4 % → 15 % des achats, contre 16 % → 3 % pour la Russie et l'Europe hors UE.
5. **Risque de dépendance** : la France absorbe 58 % des exportations de tomates.

![Évolution](reports/figures/01_evolution_totale.png)
![Marchés](reports/figures/05_marches_uk_russie.png)

Analyse complète : [`notebooks/02_analyse_exploratoire.ipynb`](notebooks/02_analyse_exploratoire.ipynb)

## 🫐 Zoom : les marchés d'opportunité pour les myrtilles marocaines

Le Maroc est devenu l'un des grands exportateurs mondiaux de myrtilles. Où aller ensuite ?
Pour chaque pays importateur (SH 081040, UN Comtrade), on mesure la **taille** du marché, sa **croissance** sur 5 ans,
le **prix payé** à l'import et la **part déjà prise par le Maroc**, puis on calcule un score d'opportunité.

**Résultats**
- Le Maroc passe du **9e au 4e rang mondial** des exportateurs de myrtilles (2015 → 2025) : 49 M$ → 548 M$, **7,5 %** du marché mondial.
- Marchés où il est déjà bien placé : Arabie saoudite (32 % des importations), Espagne (29 %), Émirats (24 %), France (20 %), Royaume-Uni (19 %).
- Marchés à explorer, sans présence marocaine significative : **Corée du Sud** (85 M$, +26 %/an, 10,5 $/kg), **Suisse** (122 M$, 10,9 $/kg), **Thaïlande** (25 M$, +34 %/an, 11,5 $/kg), et des marchés de volume comme l'Italie et la Pologne.

**Méthode et garde-fous**
- **Données miroir** : 78 pays ne déclarent pas (ou en retard) leurs importations à Comtrade ; elles sont reconstituées à partir des exportations déclarées par leurs fournisseurs (+10 % pour passer du FOB au CIF). Une déclaration inférieure de plus de 25 % au miroir est considérée comme incomplète.
- **Année de référence** choisie automatiquement : la dernière année déclarée par au moins 80 % des 20 plus gros importateurs.
- **Petites bases** : croissance plafonnée à 40 % dans le score pour les marchés de moins de 5 M$ il y a 5 ans ; prix < 5 $/kg signalés comme atypiques.
- Limites : le code 081040 inclut aussi les canneberges ; le score ne tient pas compte de l'accès phytosanitaire, des droits de douane ni de la saisonnalité.

![Opportunités](reports/figures/08_myrtilles_opportunites.png)

```bash
python src/05_collecte_myrtilles.py   # exports Maroc + imports et exports mondiaux (clé API)
python src/06_analyse_myrtilles.py    # matrice, score, graphiques 07 à 09
```

## 📊 Dashboard Power BI

4 pages : vue d'ensemble · marchés et pays clients · produits · myrtilles. Captures dans `reports/dashboard/`.

![Dashboard](reports/dashboard/page1_vue_ensemble.png)

---
**Auteur :** Abdelhak Bouazizi — Data Analyst · [LinkedIn](https://www.linkedin.com/in/abdelhakbouazizi-930353345)
