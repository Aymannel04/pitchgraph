# Raccourcis PitchGraph. Sous Windows sans make, lancer les commandes python directement.
PY ?= python

.PHONY: data data-full train notebooks test all

data:
	$(PY) -m pitchgraph.pipeline

data-full:
	$(PY) -m pitchgraph.pipeline --mode full

train:
	$(PY) -m pitchgraph.models.train

notebooks:
	$(PY) -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=600 notebooks/*.ipynb

test:
	$(PY) -m pytest -q

all: data train test
