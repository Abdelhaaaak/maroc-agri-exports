"""
Fonctions communes pour télécharger et lire les fichiers « bulk » de FAOSTAT.
Les fichiers mondiaux sont lourds : on les lit par morceaux et on ne garde que le Maroc.
"""
import io
import zipfile

import pandas as pd
import requests

from config import FAO_AREA_CODE_MAROC, RAW_DIR


def lire_csv_filtre(fichier, colonne_pays: str) -> pd.DataFrame:
    """Lit un CSV FAOSTAT par morceaux et ne garde que les lignes du Maroc."""
    for enc in ("utf-8", "latin-1"):
        morceaux = []
        try:
            if hasattr(fichier, "seek"):
                fichier.seek(0)
            for chunk in pd.read_csv(fichier, chunksize=500_000, encoding=enc, low_memory=False):
                morceaux.append(chunk[chunk[colonne_pays] == FAO_AREA_CODE_MAROC])
            return pd.concat(morceaux, ignore_index=True)
        except UnicodeDecodeError:
            continue
    raise ValueError("Encodage du fichier non reconnu.")


def lire_zip(source, colonne_pays: str) -> pd.DataFrame:
    """Ouvre l'archive et lit le plus gros CSV (les autres sont des métadonnées)."""
    with zipfile.ZipFile(source) as z:
        csvs = [i for i in z.infolist() if i.filename.lower().endswith(".csv")]
        principal = max(csvs, key=lambda i: i.file_size)
        print(f"  -> lecture de {principal.filename} (patience, fichier volumineux)")
        with z.open(principal) as f:
            return lire_csv_filtre(f, colonne_pays)


def charger(prefixe_local: str, urls: list[str], colonne_pays: str) -> pd.DataFrame:
    """
    1. Cherche dans data/raw/ un fichier déjà téléchargé dont le nom commence par `prefixe_local`.
    2. Sinon, le télécharge depuis FAOSTAT.
    """
    locaux = sorted(RAW_DIR.glob(prefixe_local + "*"))
    if locaux:
        local = locaux[0]
        print(f"Fichier local trouvé : {local.name}")
        if local.suffix == ".zip":
            return lire_zip(local, colonne_pays)
        with open(local, "rb") as f:
            return lire_csv_filtre(f, colonne_pays)

    for url in urls:
        try:
            print(f"Téléchargement : {url}")
            r = requests.get(url, timeout=1200)
            r.raise_for_status()
            # On garde une copie du zip : en cas de nouvelle exécution, pas besoin de retélécharger
            nom = url.rsplit("/", 1)[-1]
            (RAW_DIR / nom).write_bytes(r.content)
            return lire_zip(io.BytesIO(r.content), colonne_pays)
        except Exception as e:  # noqa: BLE001
            print(f"  échec ({e})")
    raise RuntimeError("Téléchargement impossible — voir la procédure manuelle en tête du script.")
