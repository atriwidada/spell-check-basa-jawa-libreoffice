# Build and test the Javanese dictionary.
#
#   make fetch   download the Bausastra pages and rebuild the parsed data
#   make import  rebuild data/lexicon.tsv from the parsed sources
#   make accents rebuild data/accents.tsv from the cached pages
#   make build   regenerate jv_ID.dic and hyph_jv_ID.dic
#   make test    validate structure and run regression checks
#   make oxt     build dist/KamusBasaJawa-<version>.oxt
#   make clean   remove build artifacts

VERSION := 1.0.0
BUILD_DIR := build/oxt
DIST_DIR := dist
OXT := $(DIST_DIR)/KamusBasaJawa-$(VERSION).oxt

.PHONY: all fetch import accents dic hyph build test oxt clean

all: build test

fetch:
	python3 scripts/fetch_sastra.py
	python3 scripts/extract_accents.py

import:
	python3 scripts/import_sources.py

accents:
	python3 scripts/extract_accents.py

dic:
	python3 scripts/build_dic.py

hyph:
	python3 scripts/build_hyph.py

build: dic hyph

test:
	python3 scripts/check_dict.py

oxt: build
	rm -rf $(BUILD_DIR)
	mkdir -p $(BUILD_DIR)/META-INF $(DIST_DIR)
	cp jv_ID.aff jv_ID.dic hyph_jv_ID.dic dictionaries.xcu description.xml icon.png LICENSE NOTICE.md README.md $(BUILD_DIR)/
	cp -r info $(BUILD_DIR)/
	cp META-INF/manifest.xml $(BUILD_DIR)/META-INF/
	cd $(BUILD_DIR) && zip -q -r ../../$(OXT) .
	@echo "built $(OXT)"

clean:
	rm -rf build dist
