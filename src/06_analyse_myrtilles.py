"""
Étape 6 — Myrtilles : matrice des marchés d'opportunité pour le Maroc.

Pour chaque pays importateur de myrtilles (SH 081040), on mesure :
  • Taille        : importations de l'année de référence (M$)
  • Dynamique     : croissance annuelle moyenne des importations sur 5 ans (TCAM)
  • Prix          : prix moyen payé à l'import (USD/kg)
  • Place libre   : part du Maroc dans ses importations (faible = marge de progression)
puis un score de 0 à 100 et un statut :
  Marché établi du Maroc · Opportunité prioritaire · Opportunité secondaire · Moins prioritaire

Fichier INTERNE optionnel (jamais publié, dossier data/interne/ exclu de Git) :
  data/interne/ventes_agv_pays.csv  avec les colonnes  pays ; present_agv (oui/non)
  -> s'il existe, une version interne de la matrice indique où AGV est déjà présent.
  Un modèle à remplir est créé automatiquement au premier lancement.

Sorties publiques : data/processed/myrtilles_opportunites.csv, myrtilles_concurrents.csv,
                    myrtilles_maroc_clients.csv, reports/figures/07_ à 09_*.png
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

from config import M49_MAROC, PROCESSED_DIR, RAW_DIR, ROOT

FIG = ROOT / "reports" / "figures"; FIG.mkdir(parents=True, exist_ok=True)
INTERNE = ROOT / "data" / "interne"; INTERNE.mkdir(parents=True, exist_ok=True)
SEUIL_MUSD = 10        # on ne garde que les marchés importateurs d'au moins 10 M$
HORIZON = 5            # croissance mesurée sur 5 ans
AGREGATS = {0, 97, 290, 492, 527, 568, 577, 636, 637, 697, 838, 839, 849, 879, 899}  # Monde, UE, zones…

BLEU, ORANGE, GRIS, GRIS_CLAIR, MARINE = "#257de0", "#f47230", "#9c9c9c", "#d9d9d9", "#0e3d7e"
TEXTE, TEXTE_2 = "#191919", "#666666"
SOURCE = "Source : UN Comtrade (SH 081040) · Analyse : Abdelhak Bouazizi"
plt.rcParams.update({
    "figure.dpi": 100, "savefig.dpi": 150, "font.size": 12, "axes.titlesize": 18,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 30,
    "axes.edgecolor": GRIS_CLAIR, "xtick.color": TEXTE_2, "ytick.color": TEXTE_2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
    "axes.grid": True, "grid.color": "#eeeeee",
    "text.parse_math": False,   # sinon les « $ » des montants sont lus comme des formules
})

FR = {
    "United Kingdom": "Royaume-Uni", "Netherlands": "Pays-Bas", "Germany": "Allemagne", "USA": "États-Unis",
    "United States of America": "États-Unis", "Canada": "Canada", "China": "Chine",
    "China, Hong Kong SAR": "Hong Kong", "Rep. of Korea": "Corée du Sud", "Japan": "Japon",
    "Saudi Arabia": "Arabie saoudite", "United Arab Emirates": "Émirats arabes unis", "Qatar": "Qatar",
    "Kuwait": "Koweït", "Oman": "Oman", "Bahrain": "Bahreïn", "Singapore": "Singapour", "France": "France",
    "Spain": "Espagne", "Italy": "Italie", "Belgium": "Belgique", "Poland": "Pologne",
    "Switzerland": "Suisse", "Norway": "Norvège", "Sweden": "Suède", "Denmark": "Danemark",
    "Austria": "Autriche", "Ireland": "Irlande", "Russian Federation": "Russie", "Malaysia": "Malaisie",
    "Thailand": "Thaïlande", "Viet Nam": "Viêt Nam", "India": "Inde", "Australia": "Australie",
    "Mexico": "Mexique", "Peru": "Pérou", "Chile": "Chili", "Portugal": "Portugal", "Czechia": "Tchéquie",
    "Finland": "Finlande", "Israel": "Israël", "Türkiye": "Turquie", "Morocco": "Maroc",
    "South Africa": "Afrique du Sud", "Zimbabwe": "Zimbabwe", "Serbia": "Serbie", "Ukraine": "Ukraine",
    "Argentina": "Argentine", "Brazil": "Brésil", "Indonesia": "Indonésie", "Philippines": "Philippines",
    "Egypt": "Égypte", "Georgia": "Géorgie", "Romania": "Roumanie", "Greece": "Grèce",
    "Hungary": "Hongrie", "Lithuania": "Lituanie", "Latvia": "Lettonie", "Estonia": "Estonie",
    "Croatia": "Croatie", "Slovenia": "Slovénie", "Slovakia": "Slovaquie", "Bulgaria": "Bulgarie",
    "Luxembourg": "Luxembourg", "Belarus": "Biélorussie", "New Zealand": "Nouvelle-Zélande",
    "Other Asia, nes": "Taïwan", "Colombia": "Colombie", "Uruguay": "Uruguay", "Namibia": "Namibie", "Kenya": "Kenya",
}
fr = lambda n: FR.get(n, n)
rapport: list[str] = []


def log(m=""):
    print(m); rapport.append(m)


def charger(nom: str) -> pd.DataFrame:
    df = pd.read_csv(RAW_DIR / nom, low_memory=False)
    for col, val in [("partner2Code", 0), ("motCode", 0)]:
        if col in df:
            df = df[df[col] == val]
    if "customsCode" in df:
        df = df[df["customsCode"].astype(str) == "C00"]
    df["annee"] = df["period"].astype(int)
    df["valeur"] = df["primaryValue"]
    df["kg"] = df["netWgt"].where(df["netWgt"] > 0)
    return df


def annee_reference(df: pd.DataFrame) -> int:
    """Dernière année « complète » : au moins 80 % des 20 plus gros importateurs de l'année
    précédente l'ont déjà déclarée (les pays publient avec retard : l'année la plus récente
    est souvent incomplète et fausserait le classement)."""
    annees = sorted(df["annee"].unique(), reverse=True)
    for a in annees:
        prec = df[df.annee == a - 1]
        if prec.empty:
            continue
        top20 = set(prec.nlargest(20, "valeur")["reporterCode"])
        declares = set(df[df.annee == a]["reporterCode"])
        if len(top20 & declares) >= 0.8 * len(top20):
            return int(a)
    return int(max(annees))


def habiller(fig, ax, titre, sous_titre, fichier):
    ax.set_title(titre)
    ax.text(0, 1.02, sous_titre, transform=ax.transAxes, color=TEXTE_2, fontsize=12)
    fig.text(0.01, 0.01, SOURCE, color=TEXTE_2, fontsize=9)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(FIG / fichier, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main():
    imp = charger("myrtilles_imports_monde.csv")
    imp = imp[(imp["flowCode"] == "M") & (imp["partnerCode"] == 0) & ~imp["reporterCode"].isin(AGREGATS)
              & (imp["reporterCode"] != M49_MAROC)]
    exp_m = charger("myrtilles_exports_monde.csv")
    exp_m = exp_m[(exp_m["flowCode"] == "X") & (exp_m["partnerCode"] == 0) & ~exp_m["reporterCode"].isin(AGREGATS)]
    mar = charger("myrtilles_maroc_exports.csv")
    mar = mar[(mar["flowCode"] == "X") & (mar["reporterCode"] == M49_MAROC)]
    mar_pays = mar[mar["partnerCode"] != 0]

    ref = annee_reference(imp); debut = ref - HORIZON
    log(f"Année de référence : {ref} (croissance mesurée {debut}–{ref})")
    log(f"Pays importateurs déclarants en {ref} : {imp[imp.annee == ref].reporterCode.nunique()}")

    # ---------------- Données miroir : pays qui ne déclarent pas leurs importations
    imp = imp[["annee", "reporterCode", "reporterDesc", "valeur", "kg"]].assign(source="déclaré")
    if (RAW_DIR / "myrtilles_exports_detail.csv").exists():
        det = charger("myrtilles_exports_detail.csv")
        det = det[(det["flowCode"] == "X") & ~det["partnerCode"].isin(AGREGATS) & (det["partnerCode"] != M49_MAROC)
                  & ~det["reporterCode"].isin(AGREGATS)]
        mir = (det.groupby(["annee", "partnerCode", "partnerDesc"])
               .agg(valeur=("valeur", "sum"), kg=("kg", lambda x: x.sum(min_count=1))).reset_index()
               .rename(columns={"partnerCode": "reporterCode", "partnerDesc": "reporterDesc"}))
        mir["valeur"] *= 1.10   # exportations déclarées FOB ; importations en CIF ≈ FOB + 10 % (transport, assurance)
        # Pour chaque pays et chaque année : une déclaration absente ou nettement incomplète
        # est remplacée par le miroir.
        dec = imp.groupby(["annee", "reporterCode"]).agg(reporterDesc=("reporterDesc", "first"),
                                                         valeur=("valeur", "sum"),
                                                         kg=("kg", lambda x: x.sum(min_count=1))).reset_index()
        mir = mir.groupby(["annee", "reporterCode"]).agg(desc_m=("reporterDesc", "first"), valeur_m=("valeur", "sum"),
                                                         kg_m=("kg", lambda x: x.sum(min_count=1))).reset_index()
        c = dec.merge(mir, on=["annee", "reporterCode"], how="outer")
        # Petits écarts normaux entre sources : on ne bascule que si la déclaration est 25 % plus basse que le miroir
        utiliser_miroir = c["valeur"].isna() | (c["valeur_m"].fillna(0) > 1.25 * c["valeur"].fillna(0))
        c["source"] = np.where(c["valeur"].isna(), "miroir",
                               np.where(utiliser_miroir, "miroir (déclaration incomplète)", "déclaré"))
        c["reporterDesc"] = c["reporterDesc"].fillna(c["desc_m"])
        c["valeur"] = np.where(utiliser_miroir, c["valeur_m"], c["valeur"])
        c["kg"] = np.where(utiliser_miroir, c["kg_m"], c["kg"])
        imp = c[["annee", "reporterCode", "reporterDesc", "valeur", "kg", "source"]]
        r = imp[imp.annee == ref]["source"].value_counts()
        log(f"Données miroir {ref} : {r.get('miroir', 0)} pays non déclarants reconstitués, "
            f"{r.get('miroir (déclaration incomplète)', 0)} déclarations incomplètes complétées")
    else:
        log("Données miroir absentes : relance 05_collecte_myrtilles.py pour les récupérer")

    # ---------------- Matrice d'opportunités
    v = imp.pivot_table(index=["reporterCode", "reporterDesc"], columns="annee", values="valeur", aggfunc="sum")
    k = imp[imp.annee == ref].groupby("reporterCode")["kg"].sum(min_count=1)
    m = pd.DataFrame({
        "imports_musd": v[ref] / 1e6,
        "imports_debut_musd": v.get(debut, np.nan) / 1e6,
    }).reset_index()
    m["tcam_pct"] = ((m["imports_musd"] / m["imports_debut_musd"]) ** (1 / HORIZON) - 1) * 100
    m["prix_usd_kg"] = m["reporterCode"].map(v[ref].droplevel(1) / k)
    ma = mar_pays[mar_pays.annee == ref].groupby("partnerCode")["valeur"].sum() / 1e6
    m["exports_maroc_musd"] = m["reporterCode"].map(ma).fillna(0)
    # Données « miroir » (Maroc déclarant vs pays déclarant) : on plafonne à 100 %
    m["part_maroc_pct"] = (m["exports_maroc_musd"] / m["imports_musd"] * 100).clip(upper=100)
    m["pays"] = m["reporterDesc"].map(fr)
    src = imp[imp.annee == ref].groupby("reporterCode")["source"].first()
    m["source_donnees"] = m["reporterCode"].map(src)
    m = m.dropna(subset=["imports_musd"])
    m = m[m["imports_musd"] >= SEUIL_MUSD].copy()
    log(f"Marchés retenus (imports ≥ {SEUIL_MUSD} M$) : {len(m)}")

    # Garde-fous : croissance sur petite base, prix atypique, données reconstituées
    petite_base = m["imports_debut_musd"].fillna(0) < 5
    m["tcam_score"] = np.where(petite_base, m["tcam_pct"].clip(upper=40), m["tcam_pct"])
    def alertes(r):
        a = []
        if r.imports_debut_musd != r.imports_debut_musd or r.imports_debut_musd < 5:
            a.append("petite base")
        if r.prix_usd_kg < 5:
            a.append("prix atypique")
        if str(r.source_donnees).startswith("miroir"):
            a.append("données miroir")
        return ", ".join(a)
    m["alertes"] = m.apply(alertes, axis=1)
    log(f"Alertes : {int(petite_base.sum())} petites bases (croissance plafonnée à 40 % dans le score), "
        f"{int((m.prix_usd_kg < 5).sum())} prix atypiques (< 5 $/kg)")

    # Score : moyenne pondérée des rangs (0 à 100)
    rang = lambda s: s.rank(pct=True) * 100
    m["score"] = (0.30 * rang(np.log(m["imports_musd"]))
                  + 0.30 * rang(m["tcam_score"].fillna(m["tcam_score"].median()))
                  + 0.20 * rang(m["prix_usd_kg"].fillna(m["prix_usd_kg"].median()))
                  + 0.20 * rang(-m["part_maroc_pct"])).round(1)
    med_c, med_p = m["tcam_score"].median(), m["prix_usd_kg"].median()

    def statut(r):
        if r.part_maroc_pct >= 10:
            return "Marché établi du Maroc"
        if r.prix_usd_kg < 5:
            return "Moins prioritaire"
        if r.part_maroc_pct < 5 and r.tcam_score >= med_c and r.prix_usd_kg >= med_p:
            return "Opportunité prioritaire"
        if r.tcam_score >= med_c or r.prix_usd_kg >= med_p:
            return "Opportunité secondaire"
        return "Moins prioritaire"
    m["statut"] = m.apply(statut, axis=1)
    m = m.sort_values("score", ascending=False)
    cols = ["pays", "reporterDesc", "statut", "score", "imports_musd", "tcam_pct", "prix_usd_kg",
            "exports_maroc_musd", "part_maroc_pct", "source_donnees", "alertes"]
    m[cols].round(2).to_csv(PROCESSED_DIR / "myrtilles_opportunites.csv", index=False)
    log("\nTop 10 des opportunités (hors marchés établis) :")
    log(m[m.statut != "Marché établi du Maroc"].head(10)[["pays", "statut", "score", "imports_musd", "tcam_pct",
                                                            "prix_usd_kg", "part_maroc_pct", "alertes"]]
        .round(1).to_string(index=False))

    # ---------------- Concurrents
    ex = exp_m.groupby(["annee", "reporterCode", "reporterDesc"])["valeur"].sum().reset_index()
    ex["part_monde_pct"] = ex["valeur"] / ex.groupby("annee")["valeur"].transform("sum") * 100
    ex["rang"] = ex.groupby("annee")["valeur"].rank(ascending=False, method="min")
    ex["pays"] = ex["reporterDesc"].map(fr)
    ex.round(2).to_csv(PROCESSED_DIR / "myrtilles_concurrents.csv", index=False)
    maroc_ex = ex[ex.reporterCode == M49_MAROC].set_index("annee")
    if ref in maroc_ex.index:
        a0 = maroc_ex.index.min()
        log(f"\nMaroc exportateur mondial : rang {int(maroc_ex.loc[ref, 'rang'])} en {ref} "
            f"({maroc_ex.loc[ref, 'part_monde_pct']:.1f} % du marché), "
            f"contre rang {int(maroc_ex.loc[a0, 'rang'])} en {a0}")

    # ---------------- Clients actuels du Maroc
    cl = mar_pays.groupby(["annee", "partnerDesc"])["valeur"].sum().reset_index()
    cl["part_pct"] = cl["valeur"] / cl.groupby("annee")["valeur"].transform("sum") * 100
    cl["pays"] = cl["partnerDesc"].map(fr)
    cl.round(2).to_csv(PROCESSED_DIR / "myrtilles_maroc_clients.csv", index=False)

    # ================= Graphiques =================
    couleur = {"Marché établi du Maroc": BLEU, "Opportunité prioritaire": ORANGE,
               "Opportunité secondaire": GRIS, "Moins prioritaire": GRIS_CLAIR}

    # 07 — Matrice croissance x prix
    fig, ax = plt.subplots(figsize=(12, 8))
    taille = 40 + 1400 * m["imports_musd"] / m["imports_musd"].max()
    for st, c in couleur.items():
        s = m[m.statut == st]
        ax.scatter(s["tcam_pct"], s["prix_usd_kg"], s=taille[s.index], color=c, alpha=0.85,
                   edgecolor="white", linewidth=1.5, label=st, zorder=3)
    ax.axvline(med_c, color=TEXTE_2, lw=1, ls="--"); ax.axhline(med_p, color=TEXTE_2, lw=1, ls="--")
    a_etiqueter = pd.concat([m.head(12), m[m.statut == "Marché établi du Maroc"]]).drop_duplicates("pays")
    for _, r in a_etiqueter.iterrows():
        ax.annotate(r["pays"], (r["tcam_pct"], r["prix_usd_kg"]), xytext=(7, 5), textcoords="offset points",
                    fontsize=10, color=TEXTE)
    ax.text(0.99, 0.98, "Croissance forte · prix élevé", transform=ax.transAxes, ha="right", va="top",
            fontsize=11, color=ORANGE, fontweight="bold")
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"{x:+.0f} %"))
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda y, _: f"{y:.0f} $/kg"))
    ax.set_xlabel(f"Croissance annuelle moyenne des importations {debut}–{ref}", color=TEXTE_2)
    ax.set_ylabel(f"Prix moyen payé à l'import ({ref})", color=TEXTE_2)
    leg = ax.legend(loc="lower right", frameon=False, fontsize=10)
    for h in leg.legend_handles:
        h.set_sizes([90])
    habiller(fig, ax, "Myrtilles : où sont les marchés d'opportunité pour le Maroc ?",
             f"Chaque bulle = un pays importateur (taille = importations {ref}) · lignes = médianes",
             "07_myrtilles_matrice.png")

    # 08 — Classement des opportunités
    top = m[m.statut != "Marché établi du Maroc"].head(12)[::-1]
    fig, ax = plt.subplots(figsize=(12, 7.5))
    ax.barh(top["pays"], top["score"], color=[couleur[s] for s in top["statut"]], height=0.6)
    for i, (_, r) in enumerate(top.iterrows()):
        ax.text(r["score"] + 1, i, f"{r['imports_musd']:.0f} M$ · {r['tcam_pct']:+.0f} %/an · "
                f"{r['prix_usd_kg']:.1f} $/kg · Maroc {r['part_maroc_pct']:.0f} %"
                + (f"  ⚠ {r['alertes']}" if r["alertes"] else ""),
                va="center", fontsize=10, color=TEXTE_2)
    ax.set_xlim(0, 170); ax.set_xticks([0, 25, 50, 75, 100]); ax.grid(axis="y", visible=False)
    ax.set_xlabel("Score d'opportunité (0–100)", color=TEXTE_2)
    habiller(fig, ax, "Les 12 marchés de myrtilles à explorer",
             "Score = taille 30 % + croissance 30 % + prix 20 % + faible présence du Maroc 20 % · "
             "orange = prioritaire", "08_myrtilles_opportunites.png")

    # 09 — Concurrents
    tc = ex[ex.annee == ref].nlargest(10, "valeur")[::-1]
    fig, ax = plt.subplots(figsize=(12, 7))
    ax.barh(tc["pays"], tc["part_monde_pct"],
            color=[BLEU if c == M49_MAROC else GRIS_CLAIR for c in tc["reporterCode"]], height=0.6)
    for i, val in enumerate(tc["part_monde_pct"]):
        ax.text(val + 0.4, i, f"{val:.1f} %", va="center", fontsize=11)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0)); ax.grid(axis="y", visible=False)
    habiller(fig, ax, f"Le Maroc parmi les grands exportateurs de myrtilles ({ref})",
             "Part des exportations mondiales en valeur", "09_myrtilles_concurrents.png")

    # ---------------- Version interne AGV (jamais publiée)
    modele = INTERNE / "ventes_agv_pays_MODELE.csv"
    m[["pays"]].assign(present_agv="").to_csv(modele, index=False, sep=";", encoding="utf-8-sig")
    fichier_agv = INTERNE / "ventes_agv_pays.csv"
    if fichier_agv.exists():
        agv = pd.read_csv(fichier_agv, sep=";", encoding="utf-8-sig")
        agv["present_agv"] = agv["present_agv"].astype(str).str.strip().str.lower().isin(["oui", "o", "1", "x", "yes"])
        mi = m.merge(agv, on="pays", how="left").fillna({"present_agv": False})
        mi["recommandation"] = np.where(
            mi["present_agv"], "Déjà client AGV : consolider",
            np.where(mi["statut"].str.startswith("Opportunité"), "Nouveau marché à étudier pour AGV", "—"))
        extra = [c for c in agv.columns if c not in ("pays", "present_agv")]
        absents = sorted(set(agv["pays"]) - set(m["pays"]))
        if absents:
            log(f"[INTERNE] Destinations AGV absentes de la matrice (nom différent ou marché < {SEUIL_MUSD} M$) : {absents}")
        mi[cols + ["present_agv"] + extra + ["recommandation"]].round(2).to_csv(
            INTERNE / "myrtilles_opportunites_AGV_INTERNE.csv", index=False, sep=";", encoding="utf-8-sig")
        log(f"\n[INTERNE] Version AGV écrite dans data/interne/ ({int(mi.present_agv.sum())} pays déjà servis)")
    else:
        log(f"\n[INTERNE] Pour la version AGV : remplis {modele.name} (colonne present_agv = oui/non),"
            f" enregistre-le sous ventes_agv_pays.csv dans data/interne/, puis relance ce script.")

    (PROCESSED_DIR / "myrtilles_rapport.txt").write_text("\n".join(rapport), encoding="utf-8")
    print("\nGraphiques : reports/figures/07_ à 09_myrtilles_*.png")


if __name__ == "__main__":
    main()
