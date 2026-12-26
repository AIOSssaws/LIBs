# Nexus OS for Conrain MP3 -- ONE COMMAND does everything:
#   make            verify .LIBs + rebuild salvage/web data + run all
#                   tests (Python, C port, JS syntax) + start the OS
#                   server at http://localhost:8000/nexus-os/
#   make check      same, but without starting the server (for CI)
#   make test       fast test suites only (Python + C port)
#   make serve      just start the web server (no checks)
#   make clean      remove build/test leftovers
# `python3 nexus.py` is exactly what `make` runs (Windows-friendly).

.PHONY: all check test serve clean

all:
	python3 nexus.py

check:
	python3 nexus.py --check

test:
	python3 -m unittest discover -s tests -v
	make -C port test && make -C port clean

serve:
	python3 -m http.server 8000 --bind 0.0.0.0

clean:
	rm -rf tests/__pycache__ tools/__pycache__
	make -C port clean
