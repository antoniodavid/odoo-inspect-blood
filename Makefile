BLOOD ?= blood
RUST_BIN ?= $(HOME)/.local/bin/odoo-inspect
BIN := build/odoo-inspect-blood

.PHONY: all check build release test-unit test-parity test clean

all: build

check:
	$(BLOOD) check src/main.blood

build:
	@mkdir -p build
	$(BLOOD) build --no-cache src/main.blood -o $(BIN)

release:
	@mkdir -p build
	$(BLOOD) build --release --no-cache src/main.blood -o $(BIN)

test-unit:
	@mkdir -p build
	$(BLOOD) build --no-cache src/unit_tests.blood -o build/unit_tests
	./build/unit_tests

test-parity: release
	python3 tests/parity_e2e.py --blood ./$(BIN) --rust $(RUST_BIN)

test: check test-unit test-parity

clean:
	rm -rf build
