BLOOD ?= blood
RUST_BIN ?= $(HOME)/.local/bin/odoo-inspect
BIN := build/odoo-inspect-blood

.PHONY: all check lint build dev test-unit test-parity test clean

all: build

check:
	$(BLOOD) check

lint:
	$(BLOOD) lint

build:
	@mkdir -p build
	$(BLOOD) build odoo_inspect.main -o $(BIN)

dev:
	@mkdir -p build
	$(BLOOD) build --dev odoo_inspect.main -o $(BIN)

test-unit:
	$(BLOOD) test

test-parity: build
	python3 tests/parity_e2e.py --blood ./$(BIN) --rust $(RUST_BIN)

test: check lint test-unit test-parity

clean:
	rm -rf build
