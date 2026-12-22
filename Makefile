PYTHON := /usr/bin/python3
export PYTHONDONTWRITEBYTECODE := 1
export QT_QPA_PLATFORM ?= offscreen
.PHONY: test check deb
check:
	$(PYTHON) -c 'from pathlib import Path; [compile(p.read_bytes(), str(p), "exec") for p in [Path("auralis"),*Path("engine").glob("*.py"),*Path("tests").glob("*.py")]]'
	desktop-file-validate packaging/auralis.desktop

test: check
	$(PYTHON) -m unittest discover -s tests -v

deb: check
	sh packaging/build-deb.sh

VERSION := $(shell cat VERSION)
.PHONY: dist
dist: check
	@test -z "$$(git status --porcelain --untracked-files=normal)" || { echo "Bitte zuerst die Änderungen committen."; exit 1; }
	mkdir -p dist
	sh packaging/build-deb.sh "dist/auralis_$(VERSION)_all.deb"
	git archive --format=tar.gz --prefix=auralis-$(VERSION)/ -o "dist/auralis-$(VERSION).tar.gz" HEAD
	cd dist && sha256sum "auralis_$(VERSION)_all.deb" "auralis-$(VERSION).tar.gz" > SHA256SUMS
