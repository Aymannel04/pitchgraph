# Raccourcis PitchGraph. Sous Windows sans make, lancer les commandes python directement.
PY ?= python

.PHONY: data data-full eda train notebooks test all

data:
	$(PY) -m pitchgraph.pipeline

data-full:
	$(PY) -m pitchgraph.pipeline --mode full

eda:
	$(PY) -m pitchgraph.analysis.eda

train:
	$(PY) -m pitchgraph.models.train

notebooks:
	$(PY) -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=600 notebooks/*.ipynb

test:
	$(PY) -m pytest -q

all: data eda train test

# Phase D : Neo4j et comparaison avec NetworkX.
.PHONY: graph graph-check
graph:
	$(PY) -m pitchgraph.graph.import_neo4j

graph-check:
	$(PY) -m pitchgraph.graph.queries --verify

# Phase E : interface locale à quatre espaces.
.PHONY: app
app:
	$(PY) -m streamlit run app/Accueil.py
