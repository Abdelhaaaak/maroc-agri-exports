"""
Étape 1a — Collecte FAOSTAT : exportations du Maroc par produit et par année.

Source : FAOSTAT, domaine « Commerce : cultures et produits animaux » (TCL).
Téléchargement « bulk » direct, aucun compte nécessaire.

Si le téléchargement échoue :
  1. Va sur https://www.fao.org/faostat/en/#data/TCL
  2. « Bulk Downloads » > « All Data Normalized »
  3. Place le .zip dans data/raw/ et relance ce script.

Sortie : data/raw/fao_maroc_exports_raw.csv
"""
import sys

from config import FAO_BULK_URLS, RAW_DIR
from fao_utils import charger

OUT_FILE = RAW_DIR / "fao_maroc_exports_raw.csv"


def main():
    df = charger("Trade_CropsLivestock", FAO_BULK_URLS, colonne_pays="Area Code")
    if df.empty:
        sys.exit("Aucune ligne pour le Maroc — vérifie le fichier source.")
    df.to_csv(OUT_FILE, index=False)
    print(f"OK : {len(df):,} lignes Maroc enregistrées dans {OUT_FILE}")


if __name__ == "__main__":
    main()
