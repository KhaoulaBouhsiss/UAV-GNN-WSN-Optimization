# Projet 6 — Optimisation multi-objectifs de la collecte de données par UAV

## Objectif
Optimiser la collecte de données dans un réseau de capteurs sans fil
à l'aide d'un drone, en tenant compte de la consommation énergétique.

## Algorithmes
- GCN
- GAT
- GraphSAGE
- Glouton (référence)
- Optimisation 2-opt

## Contenu
- python/ : notebook d'entraînement et d'évaluation
- ns3/ : simulation réseau et trajectoires UAV
- streamlit/ : interface de visualisation et comparaison

## Exécution du notebook
Ouvrir python/projet6.ipynb avec Jupyter Notebook.

## Exécution Streamlit
Installer les dépendances :
pip install -r requirements.txt

Lancer :
streamlit run streamlit/app_projet6.py


## Simulation ns-3
Version utilisée : ns-3.43

Copier uav-simulation.cc dans scratch/ de ns-3
et uav-data/ dans scratch/uav-data/.

Exemple :
python3.12 ./ns3 run "scratch/uav-simulation gcn"

Les animations XML peuvent être ouvertes avec NetAnim.
