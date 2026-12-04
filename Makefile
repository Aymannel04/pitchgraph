# Raccourcis PitchGraph. Sous Windows sans make, lancer les commandes python directement.
PY ?= python

.PHONY: data train test all

data:
	$(PY) -m pitchgraph.pipeline

train:
	$(PY) -m pitchgraph.models.train

test:
	$(PY) -m pytest -q

all: data train test
