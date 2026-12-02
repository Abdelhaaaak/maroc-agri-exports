"""
Configuration centrale du projet « Exportations agricoles du Maroc ».
Tous les paramètres (pays, produits, années, chemins) sont ici :
modifie ce fichier plutôt que les scripts.
"""
from pathlib import Path

# --- Chemins -----------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# --- Période d'analyse -------------------------------------------------------
YEAR_START = 2010
YEAR_END = 2025       # UN Comtrade : données 2025 disponibles pour le Maroc
FAO_YEAR_END = 2024   # FAOSTAT : dernière année publiée (vérifié en décembre 2026)

# --- Maroc -------------------------------------------------------------------
FAO_AREA_CODE_MAROC = 143      # code pays FAOSTAT

# --- FAOSTAT : fichiers « bulk » (téléchargement direct, sans compte) ---------
FAO_BULK_URLS = [
    "https://bulks-faostat.fao.org/production/Trade_CropsLivestock_E_All_Data_(Normalized).zip",
]

# Produits suivis (code produit FAOSTAT -> nom français)
FAO_ITEMS = {
    388: "Tomates",
    490: "Oranges",
    495: "Mandarines & clémentines",
    544: "Fraises",
    552: "Myrtilles",
    547: "Framboises",
    572: "Avocats",
    401: "Poivrons & piments",
    567: "Pastèques",
    568: "Melons",
    414: "Haricots verts",
    261: "Huile d'olive vierge",
}

# Éléments FAOSTAT retenus
FAO_ELEMENTS = {
    "Export quantity": "export_quantite_t",
    "Export value": "export_valeur_kusd",   # en milliers de USD
}

# --- UN Comtrade (source principale, 2010-2025) -------------------------------
M49_MAROC = 504   # code pays ONU
# Clé API gratuite : à coller dans le fichier comtrade_key.txt à la racine du projet
COMTRADE_KEY_FILE = ROOT / "comtrade_key.txt"
COMTRADE_URL_KEY = "https://comtradeapi.un.org/data/v1/get/C/A/HS"            # avec clé
COMTRADE_URL_PREVIEW = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"  # sans clé (quota faible)

# Familles de produits (code SH à 4 chiffres -> libellé)
HS_CODES = {
    "0702": "Tomates",
    "0805": "Agrumes",
    "0810": "Fruits rouges (fraises, myrtilles, framboises…)",
    "0804": "Avocats, dattes, figues…",
    "0709": "Poivrons & autres légumes",
    "0708": "Haricots verts & légumineuses",
    "0807": "Melons & pastèques",
    "1509": "Huile d'olive",
}

# Regroupement des pays clients en zones (pour le dashboard)
ZONES = {
    "Union européenne": {
        "Spain", "France", "Netherlands", "Netherlands (Kingdom of the)", "Czech Rep.", "Germany", "Italy", "Belgium", "Portugal",
        "Poland", "Sweden", "Denmark", "Ireland", "Austria", "Czechia", "Finland",
        "Greece", "Romania", "Hungary", "Slovakia", "Slovenia", "Croatia", "Bulgaria",
        "Lithuania", "Latvia", "Estonia", "Luxembourg", "Cyprus", "Malta",
    },
    "Royaume-Uni": {"United Kingdom", "United Kingdom of Great Britain and Northern Ireland"},
    "Afrique": {
        "Mauritania", "Senegal", "Côte d'Ivoire", "Mali", "Nigeria", "Gabon",
        "Cameroon", "Guinea", "Ghana", "Burkina Faso", "Niger", "Algeria", "Tunisia",
        "Libya", "Egypt", "Gambia", "Benin", "Togo", "Congo",
        "Democratic Republic of the Congo", "Dem. Rep. of the Congo", "Central African Rep.", "Guinea-Bissau", "Sierra Leone", "Liberia", "Chad",
        "Equatorial Guinea", "Angola", "South Africa", "Kenya", "Ethiopia", "Sudan", "Djibouti",
    },
    "Russie & Europe hors UE": {"Switzerland", "Norway", "Iceland", "Russian Federation", "Russia", "Ukraine", "Belarus", "Serbia", "Republic of Moldova"},
    "Amérique du Nord": {"USA", "United States of America", "United States", "Canada"},
    "Asie": {"China", "China, mainland", "China, Hong Kong SAR", "China, Hong Kong SAR", "Rep. of Korea", "Japan", "Republic of Korea", "India",
             "Singapore", "Malaysia", "Thailand", "Viet Nam", "Indonesia"},
    "Moyen-Orient & Golfe": {
        "Saudi Arabia", "United Arab Emirates", "Qatar", "Kuwait", "Oman", "Bahrain",
        "Jordan", "Lebanon", "Türkiye", "Turkey", "Israel", "Iraq", "Iran (Islamic Republic of)",
    },
}
