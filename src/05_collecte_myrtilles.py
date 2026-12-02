"""
Étape 5 — Collecte UN Comtrade : le marché mondial des myrtilles (code SH 081040).

Trois jeux de données, 2015-2025 :
  A. Exportations du Maroc par pays client         -> qui achète déjà les myrtilles marocaines ?
  B. Importations de chaque pays du monde           -> où est la demande, et à quel prix ?
  C. Exportations de chaque pays du monde           -> qui sont les concurrents du Maroc ?
  D. Exportations de chaque pays, par destination   -> « données miroir » : reconstitue les importations
     des pays qui ne déclarent pas (ou en retard) à Comtrade, comme plusieurs pays du Golfe

Nécessite la clé API gratuite dans comtrade_key.txt (voir 02_collecte_comtrade.py).
Environ 44 appels (4 par année) : quelques minutes, bien en dessous du quota journalier.
Chaque réponse est mise en cache dans data/raw/myrtilles_cache/ : un relancement reprend où il s'est arrêté.

Sorties : data/raw/myrtilles_maroc_exports.csv
          data/raw/myrtilles_imports_monde.csv
          data/raw/myrtilles_exports_monde.csv

Note : le code SH 081040 couvre les fruits du genre Vaccinium (myrtilles, airelles, canneberges).
Pour le Maroc il s'agit quasi exclusivement de myrtilles ; pour certains importateurs
(ex. Amérique du Nord) les canneberges peuvent peser dans le total.
"""
import json
import sys
import time

import pandas as pd
import requests

from config import COMTRADE_KEY_FILE, COMTRADE_URL_KEY, M49_MAROC, RAW_DIR

HS = "081040"
ANNEES = range(2015, 2026)
CACHE = RAW_DIR / "myrtilles_cache"
CACHE.mkdir(exist_ok=True)
URL_REPORTERS = "https://comtradeapi.un.org/files/v1/app/reference/Reporters.json"


def lire_cle() -> str:
    if COMTRADE_KEY_FILE.exists():
        cle = COMTRADE_KEY_FILE.read_text(encoding="utf-8").strip()
        if cle:
            return cle
    sys.exit("Clé API introuvable : colle ta clé Comtrade dans comtrade_key.txt à la racine du projet.")


def appel(params: dict, cle: str) -> list[dict]:
    for essai in range(1, 4):
        try:
            r = requests.get(COMTRADE_URL_KEY, params=params,
                             headers={"Ocp-Apim-Subscription-Key": cle}, timeout=180)
        except requests.RequestException as e:
            print(f"    erreur réseau ({e}), essai {essai}/3")
            time.sleep(5 * essai)
            continue
        if r.status_code == 401:
            sys.exit("Clé API refusée (401) : vérifie comtrade_key.txt.")
        if r.status_code in (403, 429):
            print(f"    limite de l'API ({r.status_code}), pause {15 * essai}s…")
            time.sleep(15 * essai)
            continue
        r.raise_for_status()
        js = r.json()
        if js.get("error"):
            print(f"    message de l'API : {js['error']}")
        return js.get("data") or []
    raise RuntimeError("L'API ne répond pas après 3 essais — relance le script plus tard.")


def base(annee: int, flux: str) -> dict:
    return {"period": annee, "cmdCode": HS, "flowCode": flux, "partner2Code": 0,
            "customsCode": "C00", "motCode": 0, "includeDesc": "true", "maxRecords": 100000}


_reporters: list[str] | None = None


def tous_les_reporters() -> list[str]:
    """Liste officielle des pays déclarants (utilisée si l'API refuse une requête sans reporterCode)."""
    global _reporters
    if _reporters is None:
        r = requests.get(URL_REPORTERS, timeout=60)
        r.raise_for_status()
        _reporters = [str(x["reporterCode"]) for x in r.json()["results"]
                      if not x.get("isGroup") and str(x["reporterCode"]) not in ("0", "97")]
    return _reporters


def monde(annee: int, flux: str, cle: str, detail: bool = False) -> list[dict]:
    """Tous les pays déclarants. detail=False : partenaire = Monde (code 0) ;
    detail=True : un enregistrement par pays partenaire (sert aux données miroir)."""
    p = base(annee, flux) | ({} if detail else {"partnerCode": 0})
    data = appel(p, cle)
    if data:
        return data
    # Plan B : on liste explicitement les pays déclarants, par paquets
    print("    requête « tous pays » vide, passage par la liste des déclarants…")
    codes, data = tous_les_reporters(), []
    for i in range(0, len(codes), 40):
        data += appel(p | {"reporterCode": ",".join(codes[i:i + 40])}, cle)
        time.sleep(1.5)
    return data


def collecter(nom: str, fonction) -> None:
    for annee in ANNEES:
        cache = CACHE / f"{nom}_{annee}.json"
        if cache.exists():
            continue
        data = fonction(annee)
        if data:  # une année vide (pas encore publiée) n'est pas mise en cache
            cache.write_text(json.dumps(data), encoding="utf-8")
        print(f"  {nom:<14} {annee} : {len(data):>5} lignes" + ("" if data else "  (pas encore publiée ?)"))
        time.sleep(1.5)


def assembler(nom: str, sortie: str) -> None:
    lignes = []
    for f in sorted(CACHE.glob(f"{nom}_*.json")):
        lignes += json.loads(f.read_text(encoding="utf-8"))
    if not lignes:
        print(f"  {nom} : aucune donnée")
        return
    df = pd.DataFrame(lignes).drop_duplicates()
    df.to_csv(RAW_DIR / sortie, index=False)
    print(f"  -> {sortie} : {len(df):,} lignes, années {int(df['period'].min())}–{int(df['period'].max())}")


def main():
    cle = lire_cle()
    print("A. Exportations du Maroc par pays client")
    collecter("maroc_exports", lambda a: appel(base(a, "X") | {"reporterCode": M49_MAROC}, cle))
    print("B. Importations mondiales par pays")
    collecter("imports_monde", lambda a: monde(a, "M", cle))
    print("C. Exportations mondiales par pays (concurrents)")
    collecter("exports_monde", lambda a: monde(a, "X", cle))
    print("D. Exportations mondiales par pays de destination (données miroir)")
    collecter("exports_detail", lambda a: monde(a, "X", cle, detail=True))

    print("\nAssemblage :")
    assembler("maroc_exports", "myrtilles_maroc_exports.csv")
    assembler("imports_monde", "myrtilles_imports_monde.csv")
    assembler("exports_monde", "myrtilles_exports_monde.csv")
    assembler("exports_detail", "myrtilles_exports_detail.csv")


if __name__ == "__main__":
    main()
