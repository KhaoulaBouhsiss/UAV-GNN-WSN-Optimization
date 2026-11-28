import math
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


# ============================================================
# CONFIGURATION STREAMLIT
# ============================================================

st.set_page_config(
    page_title="Projet 6 - Simulation UAV GNN",
    page_icon="🚁",
    layout="wide"
)

st.title("🚁 Projet 6 — Simulation visuelle UAV")
st.caption(
    "Visualisation des trajectoires produites par "
    "GCN, GAT, GraphSAGE et Glouton"
)


# ============================================================
# DOSSIER DES CSV
# ============================================================

DATA_DIR = Path(__file__).resolve().parent.parent / "ns3" / "uav-data"

CAPTEURS_FILE = DATA_DIR / "capteurs_reseau_1.csv"


# ============================================================
# FONCTIONS
# ============================================================

@st.cache_data
def charger_capteurs():
    """Charge le fichier des capteurs."""
    df = pd.read_csv(CAPTEURS_FILE)

    colonnes_obligatoires = {"id", "x", "y"}
    manquantes = colonnes_obligatoires - set(df.columns)

    if manquantes:
        raise ValueError(
            f"Colonnes manquantes dans capteurs_reseau_1.csv : {manquantes}"
        )

    return df


@st.cache_data
def charger_route(modele):
    """Charge la route du modèle sélectionné."""
    fichier = DATA_DIR / f"route_{modele}.csv"

    if not fichier.exists():
        return None

    df = pd.read_csv(fichier)

    colonnes_obligatoires = {"ordre", "capteur_id"}
    manquantes = colonnes_obligatoires - set(df.columns)

    if manquantes:
        raise ValueError(
            f"Colonnes manquantes dans {fichier.name} : {manquantes}"
        )

    return df.sort_values("ordre").reset_index(drop=True)


def construire_trajet(capteurs, route):
    """
    Fusionne route et coordonnées des capteurs.
    Ajoute la base (0,0) au début et à la fin.
    """

    trajet_capteurs = route.merge(
        capteurs,
        left_on="capteur_id",
        right_on="id",
        how="left"
    )

    if trajet_capteurs[["x", "y"]].isna().any().any():
        ids_invalides = trajet_capteurs.loc[
            trajet_capteurs["x"].isna() | trajet_capteurs["y"].isna(),
            "capteur_id"
        ].tolist()

        raise ValueError(
            f"Capteurs absents de capteurs_reseau_1.csv : {ids_invalides}"
        )

    points = [
        {
            "type": "base",
            "ordre": 0,
            "capteur_id": "BASE",
            "x": 0.0,
            "y": 0.0
        }
    ]

    for _, row in trajet_capteurs.iterrows():
        points.append(
            {
                "type": "capteur",
                "ordre": int(row["ordre"]),
                "capteur_id": int(row["capteur_id"]),
                "x": float(row["x"]),
                "y": float(row["y"])
            }
        )

    points.append(
        {
            "type": "base",
            "ordre": len(points),
            "capteur_id": "BASE",
            "x": 0.0,
            "y": 0.0
        }
    )

    return pd.DataFrame(points), trajet_capteurs


def distance_totale(points):
    """Calcule la distance euclidienne totale en mètres."""
    distance = 0.0

    for i in range(1, len(points)):
        dx = points.iloc[i]["x"] - points.iloc[i - 1]["x"]
        dy = points.iloc[i]["y"] - points.iloc[i - 1]["y"]

        distance += math.sqrt(dx ** 2 + dy ** 2)

    return distance


def creer_animation(
    capteurs,
    points,
    modele,
    vitesse_uav,
    vitesse_animation
):
    """
    Construit la figure Plotly avec :
    - tous les capteurs
    - la base
    - trajectoire progressive
    - drone mobile
    - capteurs déjà visités
    - boutons Lecture / Pause / Recommencer
    """

    # Plus la valeur est grande, plus l'animation est rapide.
    frame_duration = max(
        30,
        int(600 / vitesse_animation)
    )

    # Bornes graphiques
    toutes_x = list(capteurs["x"]) + [0]
    toutes_y = list(capteurs["y"]) + [0]

    marge = 50

    xmin = min(toutes_x) - marge
    xmax = max(toutes_x) + marge
    ymin = min(toutes_y) - marge
    ymax = max(toutes_y) + marge

    # --------------------------------------------------------
    # Figure initiale
    # --------------------------------------------------------

    fig = go.Figure()

    # Tous les capteurs
    hover_capteurs = []

    for _, r in capteurs.iterrows():
        if "data" in capteurs.columns:
            texte = (
                f"Capteur {int(r['id'])}"
                f"<br>x = {r['x']:.2f} m"
                f"<br>y = {r['y']:.2f} m"
                f"<br>Données = {r['data']}"
            )
        else:
            texte = (
                f"Capteur {int(r['id'])}"
                f"<br>x = {r['x']:.2f} m"
                f"<br>y = {r['y']:.2f} m"
            )

        hover_capteurs.append(texte)

    fig.add_trace(
        go.Scatter(
            x=capteurs["x"],
            y=capteurs["y"],
            mode="markers",
            name="Capteurs",
            marker=dict(
                size=8,
                opacity=0.60
            ),
            text=hover_capteurs,
            hovertemplate="%{text}<extra></extra>"
        )
    )

    # Base
    fig.add_trace(
        go.Scatter(
            x=[0],
            y=[0],
            mode="markers+text",
            name="Base",
            marker=dict(
                size=18,
                symbol="star"
            ),
            text=["BASE"],
            textposition="top center",
            hovertemplate="Base UAV<br>(0, 0)<extra></extra>"
        )
    )

    # Trajectoire progressive
    fig.add_trace(
        go.Scatter(
            x=[points.iloc[0]["x"]],
            y=[points.iloc[0]["y"]],
            mode="lines",
            name="Trajectoire parcourue",
            line=dict(width=4),
            hoverinfo="skip"
        )
    )

    # Capteurs visités
    fig.add_trace(
        go.Scatter(
            x=[],
            y=[],
            mode="markers",
            name="Capteurs visités",
            marker=dict(
                size=13,
                symbol="circle-open"
            ),
            hoverinfo="skip"
        )
    )

    # Drone
    fig.add_trace(
        go.Scatter(
            x=[points.iloc[0]["x"]],
            y=[points.iloc[0]["y"]],
            mode="text",
            name="Drone",
            text=["🚁"],
            textfont=dict(size=32),
            hovertemplate=(
                "🚁 UAV"
                "<br>x = %{x:.2f} m"
                "<br>y = %{y:.2f} m"
                "<extra></extra>"
            )
        )
    )

    # --------------------------------------------------------
    # Création des frames
    # --------------------------------------------------------

    frames = []

    for i in range(len(points)):

        parcours = points.iloc[: i + 1]

        visites = parcours[
            parcours["type"] == "capteur"
        ]

        position = points.iloc[i]

        frame = go.Frame(
            name=str(i),
            data=[
                # trace 2 = trajectoire progressive
                go.Scatter(
                    x=parcours["x"],
                    y=parcours["y"]
                ),

                # trace 3 = capteurs visités
                go.Scatter(
                    x=visites["x"],
                    y=visites["y"]
                ),

                # trace 4 = drone
                go.Scatter(
                    x=[position["x"]],
                    y=[position["y"]],
                    text=["🚁"]
                )
            ],
            traces=[2, 3, 4]
        )

        frames.append(frame)

    fig.frames = frames

    # --------------------------------------------------------
    # Boutons
    # --------------------------------------------------------

    noms_frames = [str(i) for i in range(len(frames))]

    fig.update_layout(
        updatemenus=[
            dict(
                type="buttons",
                direction="left",
                x=0.5,
                y=1.12,
                xanchor="center",
                showactive=False,

                buttons=[
                    dict(
                        label="▶ Lecture",
                        method="animate",
                        args=[
                            None,
                            {
                                "frame": {
                                    "duration": frame_duration,
                                    "redraw": False
                                },
                                "transition": {
                                    "duration": 0
                                },
                                "fromcurrent": True,
                                "mode": "immediate"
                            }
                        ]
                    ),

                    dict(
                        label="⏸ Pause",
                        method="animate",
                        args=[
                            [None],
                            {
                                "frame": {
                                    "duration": 0,
                                    "redraw": False
                                },
                                "mode": "immediate"
                            }
                        ]
                    ),

                    dict(
                        label="↻ Recommencer",
                        method="animate",
                        args=[
                            noms_frames,
                            {
                                "frame": {
                                    "duration": frame_duration,
                                    "redraw": False
                                },
                                "transition": {
                                    "duration": 0
                                },
                                "fromcurrent": False,
                                "mode": "immediate"
                            }
                        ]
                    )
                ]
            )
        ]
    )

    # --------------------------------------------------------
    # Curseur des étapes
    # --------------------------------------------------------

    steps = []

    for i in range(len(frames)):

        if i == 0:
            label = "Base"
        elif i == len(frames) - 1:
            label = "Retour"
        else:
            label = str(i)

        steps.append(
            dict(
                method="animate",
                label=label,
                args=[
                    [str(i)],
                    {
                        "mode": "immediate",
                        "frame": {
                            "duration": 0,
                            "redraw": False
                        },
                        "transition": {
                            "duration": 0
                        }
                    }
                ]
            )
        )

    fig.update_layout(
        sliders=[
            dict(
                active=0,
                steps=steps,
                x=0.05,
                y=-0.05,
                len=0.90,
                currentvalue={
                    "prefix": "Étape : "
                }
            )
        ]
    )

    # --------------------------------------------------------
    # Mise en forme
    # --------------------------------------------------------

    fig.update_layout(
        title=(
            f"Simulation UAV — {modele.upper()} "
            f"— vitesse physique {vitesse_uav:.1f} m/s"
        ),
        xaxis=dict(
            title="X (m)",
            range=[xmin, xmax],
            zeroline=True
        ),
        yaxis=dict(
            title="Y (m)",
            range=[ymin, ymax],
            scaleanchor="x",
            scaleratio=1,
            zeroline=True
        ),
        height=720,
        margin=dict(
            l=30,
            r=30,
            t=120,
            b=80
        ),
        hovermode="closest",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0
        )
    )

    return fig


# ============================================================
# MÉTRIQUES RÉELLES EXPORTÉES DEPUIS LE NOTEBOOK (OPTIONNEL)
# Fichier : scratch/uav-data/resultats_modeles.csv
# Colonnes : modele,energie_j (et éventuellement duree_s)
# ============================================================

@st.cache_data
def charger_resultats_modeles():
    fichier = DATA_DIR / "resultats_modeles.csv"
    if not fichier.exists():
        return pd.DataFrame(columns=["modele", "energie_j"])
    df = pd.read_csv(fichier)
    if "modele" not in df.columns or "energie_j" not in df.columns:
        st.warning("resultats_modeles.csv doit contenir les colonnes modele et energie_j.")
        return pd.DataFrame(columns=["modele", "energie_j"])
    df["modele"] = df["modele"].astype(str).str.strip().str.lower()
    df["energie_j"] = pd.to_numeric(df["energie_j"], errors="coerce")
    if "duree_s" in df.columns:
        df["duree_s"] = pd.to_numeric(df["duree_s"], errors="coerce")
    return df.drop_duplicates(subset=["modele"], keep="last")


def energie_modele(modele, resultats):
    lignes = resultats.loc[resultats["modele"] == modele, "energie_j"]
    if lignes.empty or pd.isna(lignes.iloc[0]):
        return None
    return float(lignes.iloc[0])


# ============================================================
# LECTURE DES DONNÉES
# ============================================================

try:
    capteurs = charger_capteurs()

except Exception as e:
    st.error(f"Erreur lors du chargement des capteurs : {e}")
    st.stop()


# ============================================================
# MODÈLES DISPONIBLES
# ============================================================

modeles_possibles = [
    "gcn",
    "gat",
    "graphsage",
    "glouton"
]

modeles_disponibles = [
    m
    for m in modeles_possibles
    if (DATA_DIR / f"route_{m}.csv").exists()
]

if not modeles_disponibles:
    st.error(
        "Aucun fichier route_*.csv trouvé dans "
        f"{DATA_DIR}"
    )
    st.stop()


# ============================================================
# BARRE LATÉRALE
# ============================================================

st.sidebar.header("⚙️ Paramètres")

modele = st.sidebar.selectbox(
    "Modèle / algorithme",
    modeles_disponibles,
    format_func=lambda x: {
        "gcn": "GCN",
        "gat": "GAT",
        "graphsage": "GraphSAGE",
        "glouton": "Glouton"
    }.get(x, x)
)

vitesse_uav = st.sidebar.slider(
    "Vitesse physique UAV (m/s)",
    min_value=1.0,
    max_value=30.0,
    value=10.0,
    step=1.0
)

vitesse_animation = st.sidebar.slider(
    "Vitesse de l'animation",
    min_value=0.5,
    max_value=5.0,
    value=1.5,
    step=0.5
)

st.sidebar.caption(
    "La vitesse physique sert au calcul de la durée. "
    "La vitesse d'animation contrôle seulement l'affichage."
)


# ============================================================
# ROUTE
# ============================================================

route = charger_route(modele)

if route is None:
    st.error(
        f"Le fichier route_{modele}.csv est introuvable."
    )
    st.stop()

try:
    points, trajet_capteurs = construire_trajet(
        capteurs,
        route
    )

except Exception as e:
    st.error(f"Erreur de construction de la trajectoire : {e}")
    st.stop()


# ============================================================
# MÉTRIQUES
# ============================================================

distance = distance_totale(points)
nb_visites = len(trajet_capteurs)
duree = distance / vitesse_uav

if "data" in trajet_capteurs.columns:
    donnees_collectees = trajet_capteurs["data"].sum()
else:
    donnees_collectees = None


col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        "📍 Capteurs visités",
        f"{nb_visites} / {len(capteurs)}"
    )

with col2:
    st.metric(
        "📏 Distance totale",
        f"{distance:,.2f} m"
    )

with col3:
    st.metric(
        "⏱️ Durée estimée",
        f"{duree:,.2f} s"
    )

with col4:
    if donnees_collectees is not None:
        st.metric(
            "📦 Données des capteurs",
            f"{donnees_collectees:,.0f}"
        )
    else:
        st.metric(
            "📦 Données",
            "Non disponibles"
        )


resultats_modeles = charger_resultats_modeles()
energie_selectionnee = energie_modele(modele, resultats_modeles)
if energie_selectionnee is not None:
    st.metric("🔋 Énergie consommée (notebook)", f"{energie_selectionnee:,.2f} J")
else:
    st.info(
        "🔋 Énergie non disponible dans les CSV actuels. "
        "Pour afficher les valeurs calculées par ton notebook, exporte "
        "un fichier resultats_modeles.csv avec les colonnes modele,energie_j."
    )


# ============================================================
# ANIMATION
# ============================================================

st.subheader(
    f"🚁 Animation de la trajectoire — {modele.upper()}"
)

st.info(
    "Utilise ▶ Lecture, ⏸ Pause ou ↻ Recommencer "
    "directement au-dessus de la carte."
)

fig = creer_animation(
    capteurs=capteurs,
    points=points,
    modele=modele,
    vitesse_uav=vitesse_uav,
    vitesse_animation=vitesse_animation
)

st.plotly_chart(
    fig,
    width="stretch",
    config={
        "displaylogo": False,
        "scrollZoom": True
    }
)


# ============================================================
# MODE MANUEL / FALLBACK
# ============================================================

with st.expander(
    "🛠️ Mode manuel si l'animation ne fonctionne pas"
):

    etape = st.slider(
        "Position du drone",
        min_value=0,
        max_value=len(points) - 1,
        value=0
    )

    sous_trajet = points.iloc[: etape + 1]
    position = points.iloc[etape]

    fig_manuel = go.Figure()

    fig_manuel.add_trace(
        go.Scatter(
            x=capteurs["x"],
            y=capteurs["y"],
            mode="markers",
            name="Capteurs",
            marker=dict(size=7)
        )
    )

    fig_manuel.add_trace(
        go.Scatter(
            x=sous_trajet["x"],
            y=sous_trajet["y"],
            mode="lines+markers",
            name="Trajectoire parcourue"
        )
    )

    fig_manuel.add_trace(
        go.Scatter(
            x=[position["x"]],
            y=[position["y"]],
            mode="text",
            text=["🚁"],
            textfont=dict(size=32),
            name="Drone"
        )
    )

    fig_manuel.add_trace(
        go.Scatter(
            x=[0],
            y=[0],
            mode="markers+text",
            marker=dict(
                size=18,
                symbol="star"
            ),
            text=["BASE"],
            textposition="top center",
            name="Base"
        )
    )

    fig_manuel.update_layout(
        height=600,
        xaxis_title="X (m)",
        yaxis_title="Y (m)"
    )

    fig_manuel.update_yaxes(
        scaleanchor="x",
        scaleratio=1
    )

    st.plotly_chart(
        fig_manuel,
        width="stretch"
    )


# ============================================================
# TABLE DES CAPTEURS VISITÉS
# ============================================================

st.subheader("📋 Capteurs visités")

colonnes = [
    c
    for c in [
        "ordre",
        "capteur_id",
        "x",
        "y",
        "data"
    ]
    if c in trajet_capteurs.columns
]

st.dataframe(
    trajet_capteurs[colonnes],
    width="stretch",
    hide_index=True
)


# ============================================================
# COMPARAISON DES ALGORITHMES SUR LE MÊME RÉSEAU
# ============================================================

st.header("📊 Comparaison des modèles")
lignes_comparaison = []
for nom in modeles_disponibles:
    try:
        route_comparaison = charger_route(nom)
        points_comparaison, capteurs_comparaison = construire_trajet(
            capteurs, route_comparaison
        )
        dist = distance_totale(points_comparaison)
        # Durée estimée géométrique : pas la durée mesurée dans ns-3.
        duree_estimee = dist / vitesse_uav
        valeurs_notebook = resultats_modeles.loc[
            resultats_modeles["modele"] == nom
        ]
        duree_notebook = None
        if "duree_s" in valeurs_notebook.columns and not valeurs_notebook.empty:
            v = valeurs_notebook["duree_s"].iloc[0]
            if pd.notna(v):
                duree_notebook = float(v)
        lignes_comparaison.append({
            "Modèle": nom.upper(),
            "Capteurs visités": len(capteurs_comparaison),
            "Distance (m)": round(dist, 2),
            "Durée estimée (s)": round(duree_estimee, 2),
            "Durée notebook (s)": duree_notebook,
            "Énergie (J)": energie_modele(nom, resultats_modeles),
            "Données capteurs": (
                float(pd.to_numeric(
                    capteurs_comparaison["data"], errors="coerce"
                ).sum())
                if "data" in capteurs_comparaison.columns else None
            ),
        })
    except Exception as exc:
        st.warning(f"Impossible de comparer {nom.upper()} : {exc}")

comparaison = pd.DataFrame(lignes_comparaison)
if not comparaison.empty:
    st.dataframe(comparaison, use_container_width=True, hide_index=True)
    a, b = st.columns(2)
    with a:
        st.subheader("Distance parcourue")
        st.bar_chart(comparaison.set_index("Modèle")["Distance (m)"])
        st.subheader("Capteurs visités")
        st.bar_chart(comparaison.set_index("Modèle")["Capteurs visités"])
    with b:
        st.subheader("Énergie consommée (J)")
        energies = comparaison.dropna(subset=["Énergie (J)"])
        if energies.empty:
            st.info("Export du notebook nécessaire pour comparer l'énergie.")
        else:
            st.bar_chart(energies.set_index("Modèle")["Énergie (J)"])
        st.subheader("Données des capteurs")
        st.bar_chart(comparaison.set_index("Modèle")["Données capteurs"])
    st.download_button(
        "📥 Télécharger la comparaison CSV",
        comparaison.to_csv(index=False).encode("utf-8-sig"),
        file_name="comparaison_uav.csv",
        mime="text/csv",
    )
    st.caption(
        "Distances calculées depuis les CSV, avec retour à la base (0,0). "
        "Durées estimées = distance / vitesse sélectionnée ; "
        "ce ne sont pas les durées ns-3. "
        "L'énergie est affichée uniquement lorsqu'elle est exportée du notebook."
    )


# ============================================================
# INFORMATIONS TECHNIQUES
# ============================================================

with st.expander("ℹ️ Informations techniques"):

    st.write("Dossier des données :")
    st.code(str(DATA_DIR))

    st.write("Fichier des capteurs :")
    st.code(str(CAPTEURS_FILE))

    st.write("Route sélectionnée :")
    st.code(
        str(DATA_DIR / f"route_{modele}.csv")
    )

    st.write(
        "La visualisation utilise uniquement les CSV. "
        "Elle ne réentraîne pas les modèles GNN."
    )
