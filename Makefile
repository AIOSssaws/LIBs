.PHONY: test serve clean

test:
	python3 -m unittest discover -s tests -v
	make -C port test && make -C port clean

serve:
	python3 -m http.server 8000 --bind 0.0.0.0

clean:
	rm -rf tests/__pycache__ tools/__pycache__
	make -C port clean
