BLOOD ?= blood
RUST_BIN ?= $(HOME)/.local/bin/odoo-inspect-rust
INSTALL_DIR ?= $(HOME)/.local/bin
BIN := build/odoo-inspect-blood
OPT ?= 3
LTO ?= full

.PHONY: all fetch check lint build dev install test-unit test-parity test clean

all: build

fetch:
	$(BLOOD) pkg fetch

check:
	$(BLOOD) check

lint:
	$(BLOOD) lint

build:
	@mkdir -p build
	$(BLOOD) build --opt $(OPT) --lto $(LTO) odoo_inspect.main -o $(BIN)

dev:
	@mkdir -p build
	$(BLOOD) build --dev odoo_inspect.main -o $(BIN)

install: build
	@mkdir -p $(INSTALL_DIR)
	cp $(BIN) $(INSTALL_DIR)/odoo-inspect

test-unit:
	$(BLOOD) test

test-parity: build
	python3 tests/parity_e2e.py --blood ./$(BIN) --rust $(RUST_BIN)

test: check lint test-unit test-parity

clean:
	rm -rf build
