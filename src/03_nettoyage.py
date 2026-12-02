"""
Étape 2 — Nettoyage et préparation des données.

Entrées  : data/raw/comtrade_maroc_exports_raw.csv  (UN Comtrade, 2010-2025)  — source principale
           data/raw/fao_maroc_exports_raw.csv       (FAOSTAT, 2010-2024)      — détail fin + contrôle
Sorties  : data/processed/exports_familles.csv  (Comtrade : famille de produits x année)
           data/processed/exports_pays.csv      (Comtrade : famille x pays client x année)
           data/processed/exports_produits.csv  (FAOSTAT : produit détaillé x année)
           data/processed/controle_qualite.txt  (rapport de qualité des données)
"""
import numpy as np
import pandas as pd

from config import (FAO_ELEMENTS, FAO_ITEMS, FAO_YEAR_END, HS_CODES, PROCESSED_DIR, RAW_DIR,
                    YEAR_END, YEAR_START, ZONES)

rapport: list[str] = []


def log(msg: str = ""):
    print(msg)
    rapport.append(msg)


def ajouter_croissance(df: pd.DataFrame, cle: str, colonnes: dict) -> pd.DataFrame:
    df = df.sort_values([cle, "annee"])
    for col, nom in colonnes.items():
        df[nom] = df.groupby(cle)[col].pct_change(fill_method=None) * 100
    return df


def zone_de(pays: str) -> str:
    for zone, membres in ZONES.items():
        if pays in membres:
            return zone
    return "Autres"


# --------------------------------------------------------------------------- #
# 1. UN Comtrade : familles de produits et pays clients (2010-2025)
# --------------------------------------------------------------------------- #
def nettoyer_comtrade() -> tuple[pd.DataFrame, pd.DataFrame] | tuple[None, None]:
    chemin = RAW_DIR / "comtrade_maroc_exports_raw.csv"
    if not chemin.exists():
        log("[Comtrade] fichier absent — lance d'abord 02_collecte_comtrade.py")
        return None, None

    df = pd.read_csv(chemin, dtype={"cmdCode": str}, low_memory=False)
    log(f"[Comtrade] lignes brutes : {len(df):,}")

    # Ne garder que les totaux (évite les doublons par transport, régime douanier, transit)
    for col, val in [("flowCode", "X"), ("partner2Code", "0"), ("motCode", "0"), ("customsCode", "C00")]:
        if col in df.columns:
            df = df[df[col].astype(str) == val]

    df["cmdCode"] = df["cmdCode"].str.zfill(4)
    df = df[df["cmdCode"].isin(HS_CODES) & df["period"].between(YEAR_START, YEAR_END)].copy()
    df["annee"] = df["period"].astype(int)
    df["famille"] = df["cmdCode"].map(HS_CODES)
    df["valeur_usd"] = df["primaryValue"].fillna(df.get("fobvalue"))
    df["poids_t"] = df["netWgt"] / 1_000 if "netWgt" in df else np.nan
    # Un poids déclaré à 0 est une donnée manquante, pas un vrai zéro (sinon prix et croissances infinis)
    df.loc[df["poids_t"] <= 0, "poids_t"] = np.nan
    df = df.drop_duplicates(subset=["annee", "cmdCode", "partnerCode"])

    annees = sorted(df["annee"].unique())
    log(f"[Comtrade] années couvertes : {annees[0]} – {annees[-1]} ({len(annees)} ans)")
    manquantes = sorted(set(range(YEAR_START, YEAR_END + 1)) - set(annees))
    if manquantes:
        log(f"[Comtrade] années manquantes : {manquantes}")

    # ---- Totaux par famille : agrégat « World » (code partenaire 0)
    monde = df[df["partnerCode"] == 0]
    pays = df[df["partnerCode"] != 0].copy()

    familles = monde[["annee", "cmdCode", "famille", "valeur_usd", "poids_t"]].rename(
        columns={"cmdCode": "code_sh"})
    # Contrôle : la somme des pays doit retrouver le total World
    somme = pays.groupby(["annee", "cmdCode"])["valeur_usd"].sum().rename("somme_pays")
    comp = familles.set_index(["annee", "code_sh"])["valeur_usd"].to_frame().join(
        somme.rename_axis(["annee", "code_sh"]))
    ecart = ((comp["somme_pays"] - comp["valeur_usd"]) / comp["valeur_usd"] * 100).dropna()
    if not ecart.empty:
        log(f"[Comtrade] contrôle somme des pays vs total World : écart max {ecart.abs().max():.2f} %")

    familles["valeur_musd"] = familles["valeur_usd"] / 1e6
    familles["prix_usd_par_tonne"] = np.where(familles["poids_t"] > 0,
                                              familles["valeur_usd"] / familles["poids_t"], np.nan)
    total = familles.groupby("annee")["valeur_usd"].transform("sum")
    familles["part_panier_pct"] = familles["valeur_usd"] / total * 100
    familles = ajouter_croissance(familles, "code_sh", {"valeur_usd": "croissance_valeur_pct",
                                                        "poids_t": "croissance_volume_pct"})
    familles = familles.sort_values(["annee", "valeur_usd"], ascending=[True, False]).round(2)
    familles.to_csv(PROCESSED_DIR / "exports_familles.csv", index=False)
    log(f"[Comtrade] -> exports_familles.csv : {len(familles):,} lignes")

    # ---- Détail par pays client
    pays["pays"] = pays["partnerDesc"].fillna(pays["partnerCode"].astype(str))
    pays["zone"] = pays["pays"].map(zone_de)
    pays["prix_usd_par_tonne"] = np.where(pays["poids_t"] > 0,
                                          pays["valeur_usd"] / pays["poids_t"], np.nan)
    tot = pays.groupby(["annee", "cmdCode"])["valeur_usd"].transform("sum")
    pays["part_pays_pct"] = pays["valeur_usd"] / tot * 100
    pays = pays.rename(columns={"cmdCode": "code_sh"})[
        ["annee", "code_sh", "famille", "pays", "zone", "valeur_usd", "poids_t",
         "prix_usd_par_tonne", "part_pays_pct"]]

    autres = pays[pays["zone"] == "Autres"].groupby("pays")["valeur_usd"].sum().nlargest(10)
    if not autres.empty:
        log("[Comtrade] principaux pays classés « Autres » (à ajouter dans ZONES si utile) :")
        for p, v in autres.items():
            log(f"       - {p} ({v / 1e6:,.1f} M USD cumulés)")

    pays = pays.sort_values(["annee", "code_sh", "valeur_usd"],
                            ascending=[True, True, False]).round(2)
    pays.to_csv(PROCESSED_DIR / "exports_pays.csv", index=False)
    log(f"[Comtrade] -> exports_pays.csv : {len(pays):,} lignes")
    return familles, pays


# --------------------------------------------------------------------------- #
# 2. FAOSTAT : détail par produit (2010-2024)
# --------------------------------------------------------------------------- #
def nettoyer_fao() -> pd.DataFrame | None:
    chemin = RAW_DIR / "fao_maroc_exports_raw.csv"
    if not chemin.exists():
        log("\n[FAO] fichier absent — étape ignorée (lance 01_collecte_fao.py)")
        return None

    df = pd.read_csv(chemin, low_memory=False)
    log(f"\n[FAO] lignes brutes Maroc : {len(df):,}")
    df = df[df["Item Code"].isin(FAO_ITEMS)
            & df["Element"].isin(FAO_ELEMENTS)
            & df["Year"].between(YEAR_START, FAO_YEAR_END)].copy()
    unites = {k: list(v) for k, v in df.groupby("Element")["Unit"].unique().items()}
    log(f"[FAO] unités détectées : {unites}")

    df["produit"] = df["Item Code"].map(FAO_ITEMS)
    df["indicateur"] = df["Element"].map(FAO_ELEMENTS)
    large = (df.pivot_table(index=["Year", "produit"], columns="indicateur",
                            values="Value", aggfunc="sum")
             .reset_index().rename(columns={"Year": "annee"}))
    large.columns.name = None

    # Grille complète : rend visibles les années manquantes (laissées vides, jamais inventées)
    grille = pd.MultiIndex.from_product(
        [range(YEAR_START, FAO_YEAR_END + 1), sorted(FAO_ITEMS.values())],
        names=["annee", "produit"]).to_frame(index=False)
    large = grille.merge(large, on=["annee", "produit"], how="left")
    manquants = large[large["export_valeur_kusd"].isna()]
    if not manquants.empty:
        log(f"[FAO] {len(manquants)} couples produit-année sans valeur :")
        for p, g in manquants.groupby("produit"):
            log(f"       - {p} : {sorted(g['annee'].tolist())}")

    large["export_valeur_musd"] = large["export_valeur_kusd"] / 1_000
    large["prix_usd_par_tonne"] = np.where(large["export_quantite_t"] > 0,
                                           large["export_valeur_kusd"] * 1_000 / large["export_quantite_t"],
                                           np.nan)
    large = ajouter_croissance(large, "produit", {"export_valeur_kusd": "croissance_valeur_pct",
                                                  "export_quantite_t": "croissance_volume_pct"})
    total = large.groupby("annee")["export_valeur_kusd"].transform("sum")
    large["part_panier_pct"] = large["export_valeur_kusd"] / total * 100

    z = large.groupby("produit")["prix_usd_par_tonne"].transform(lambda s: (s - s.mean()) / s.std())
    aberrants = large[z.abs() > 3]
    log(f"[FAO] prix unitaires suspects (|z| > 3) : {len(aberrants)}")
    for _, r in aberrants.iterrows():
        log(f"       - {r['produit']} {r['annee']} : {r['prix_usd_par_tonne']:,.0f} USD/t (à vérifier)")

    cols = ["annee", "produit", "export_quantite_t", "export_valeur_kusd", "export_valeur_musd",
            "prix_usd_par_tonne", "croissance_valeur_pct", "croissance_volume_pct", "part_panier_pct"]
    large = large[cols].sort_values(["produit", "annee"]).round(2)
    large.to_csv(PROCESSED_DIR / "exports_produits.csv", index=False)
    log(f"[FAO] -> exports_produits.csv : {len(large):,} lignes")
    return large


# --------------------------------------------------------------------------- #
# 3. Contrôle croisé Comtrade vs FAOSTAT (tomates : même périmètre dans les deux sources)
# --------------------------------------------------------------------------- #
def controle_croise(familles: pd.DataFrame | None, produits: pd.DataFrame | None):
    if familles is None or produits is None:
        return
    ct = familles[familles["code_sh"] == "0702"].set_index("annee")["valeur_usd"] / 1e6
    fao = produits[produits["produit"] == "Tomates"].set_index("annee")["export_valeur_musd"]
    comp = pd.concat([ct.rename("comtrade"), fao.rename("fao")], axis=1).dropna()
    if comp.empty:
        return
    ecart = (comp["comtrade"] - comp["fao"]) / comp["fao"] * 100
    log(f"\n[Contrôle] tomates Comtrade vs FAOSTAT ({comp.index.min()}–{comp.index.max()}) : "
        f"écart médian {ecart.median():+.1f} %, max {ecart.abs().max():.1f} %")


def main():
    familles, _ = nettoyer_comtrade()
    produits = nettoyer_fao()
    controle_croise(familles, produits)

    if familles is not None:
        derniere = familles["annee"].max()
        top = familles[familles["annee"] == derniere][["famille", "valeur_musd", "prix_usd_par_tonne"]]
        log(f"\nExportations {derniere} par famille (millions USD) :")
        log(top.to_string(index=False))

    (PROCESSED_DIR / "controle_qualite.txt").write_text("\n".join(rapport), encoding="utf-8")
    print("\nRapport de qualité -> data/processed/controle_qualite.txt")


if __name__ == "__main__":
    main()
