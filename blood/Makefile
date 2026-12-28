BLOOD ?= blood
PYTHON ?= python3
BINARY = ../scuba_cite/_blood

.PHONY: all check compare clean
all:
	$(BLOOD) build -o $(BINARY)

check:
	$(BLOOD) check

compare: all
	$(PYTHON) -B compare.py

clean:
	rm -f $(BINARY)
