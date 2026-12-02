"""
Étape 1b — Collecte UN Comtrade : exportations du Maroc par produit et par pays client, 2010-2025.

Deux modes :
  • AVEC clé API gratuite (recommandé) : 1 appel par année, rapide, pas de problème de quota.
      1. Crée un compte sur https://comtradedeveloper.un.org
      2. Products > « comtrade - v1 » > Subscribe (offre gratuite)
      3. Profile > copie ta « Primary key »
      4. Colle-la seule dans un fichier comtrade_key.txt à la racine du projet
  • SANS clé : API « preview », quota faible. Le script s'arrête proprement quand le quota
    est atteint ; relance-le plus tard (le lendemain) : il reprend là où il s'était arrêté.

Chaque réponse est mise en cache dans data/raw/comtrade_cache/ : rien n'est retéléchargé.
Sortie : data/raw/comtrade_maroc_exports_raw.csv
"""
import json
import sys
import time

import pandas as pd
import requests

from config import (COMTRADE_KEY_FILE, COMTRADE_URL_KEY, COMTRADE_URL_PREVIEW, HS_CODES,
                    M49_MAROC, RAW_DIR, YEAR_END, YEAR_START)

CACHE_DIR = RAW_DIR / "comtrade_cache"
CACHE_DIR.mkdir(exist_ok=True)
OUT_FILE = RAW_DIR / "comtrade_maroc_exports_raw.csv"


class QuotaAtteint(Exception):
    pass


def lire_cle() -> str | None:
    if COMTRADE_KEY_FILE.exists():
        cle = COMTRADE_KEY_FILE.read_text(encoding="utf-8").strip()
        return cle or None
    return None


def appel(url: str, params: dict, cle: str | None) -> list[dict]:
    headers = {"Ocp-Apim-Subscription-Key": cle} if cle else {}
    for essai in range(1, 4):
        try:
            r = requests.get(url, params=params, headers=headers, timeout=120)
        except requests.RequestException as e:
            print(f"    erreur réseau ({e}), essai {essai}/3")
            time.sleep(5 * essai)
            continue
        if r.status_code == 403 and "quota" in r.text.lower():
            raise QuotaAtteint(r.text[:200])
        if r.status_code == 429:
            print(f"    trop de requêtes, pause {10 * essai}s…")
            time.sleep(10 * essai)
            continue
        if r.status_code == 401:
            sys.exit("Clé API refusée (401) : vérifie le contenu de comtrade_key.txt.")
        r.raise_for_status()
        js = r.json()
        if js.get("error"):
            print(f"    message de l'API : {js['error']}")
        return js.get("data") or []
    raise RuntimeError("L'API ne répond pas après 3 essais.")


def params_base(annee: int, codes: str) -> dict:
    return {
        "reporterCode": M49_MAROC,
        "period": annee,
        "cmdCode": codes,
        "flowCode": "X",          # X = exportations
        "partner2Code": 0,        # pas de détail par pays de transit
        "customsCode": "C00",     # total toutes procédures douanières
        "motCode": 0,             # total tous modes de transport
        "includeDesc": "true",    # noms des pays et produits
    }


def collecter_avec_cle(cle: str) -> None:
    codes = ",".join(HS_CODES)
    for annee in range(YEAR_START, YEAR_END + 1):
        cache = CACHE_DIR / f"{annee}_tous.json"
        if cache.exists():
            print(f"{annee} : déjà en cache")
            continue
        p = params_base(annee, codes) | {"maxRecords": 100000}
        data = appel(COMTRADE_URL_KEY, p, cle)
        if data:  # une année vide n'est pas mise en cache : elle sera réessayée la prochaine fois
            cache.write_text(json.dumps(data), encoding="utf-8")
        print(f"{annee} : {len(data):>5} lignes" + ("" if data else "  (pas encore publiée ?)"))
        time.sleep(1.5)


def collecter_sans_cle() -> None:
    print("Pas de clé API : mode preview (quota faible, reprise automatique si interrompu)\n")
    for annee in range(YEAR_START, YEAR_END + 1):
        for code, libelle in HS_CODES.items():
            cache = CACHE_DIR / f"{annee}_{code}.json"
            if cache.exists() or (CACHE_DIR / f"{annee}_tous.json").exists():
                continue
            try:
                data = appel(COMTRADE_URL_PREVIEW, params_base(annee, code), None)
            except QuotaAtteint:
                print("\nQuota de l'API preview atteint. Ce qui a déjà été téléchargé est conservé.")
                print("-> Relance ce script plus tard (ou demain), ou ajoute une clé API gratuite.")
                sys.exit(1)
            if data:
                cache.write_text(json.dumps(data), encoding="utf-8")
            print(f"{annee} | SH {code} {libelle:<48} -> {len(data):>3} lignes")
            time.sleep(3)


def assembler() -> None:
    lignes = []
    for f in sorted(CACHE_DIR.glob("*.json")):
        lignes.extend(json.loads(f.read_text(encoding="utf-8")))
    if not lignes:
        sys.exit("Aucune donnée en cache.")
    df = pd.DataFrame(lignes).drop_duplicates()
    df.to_csv(OUT_FILE, index=False)
    annees = sorted(df["period"].astype(int).unique())
    manquantes = sorted(set(range(YEAR_START, YEAR_END + 1)) - set(annees))
    print(f"\nOK : {len(df):,} lignes enregistrées dans {OUT_FILE}")
    print(f"Années présentes : {annees[0]} – {annees[-1]}")
    if manquantes:
        print(f"Années sans données : {manquantes}")


def main():
    cle = lire_cle()
    if cle:
        print("Clé API trouvée : mode complet\n")
        collecter_avec_cle(cle)
    else:
        collecter_sans_cle()
    assembler()


if __name__ == "__main__":
    main()
