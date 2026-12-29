#!/usr/bin/env sh
# Installer for odoo-inspect (Blood edition — Linux x86_64, macOS arm64).
# Usage:
#   curl -fsSL https://antoniodavid.github.io/odoo-inspect-blood/install.sh | sh
#   curl -fsSL https://antoniodavid.github.io/odoo-inspect-blood/install.sh | sh -s -- --version v0.7.0 --dir "$HOME/.local/bin"

set -eu

REPO="antoniodavid/odoo-inspect-blood"
INSTALL_DIR="${INSTALL_DIR:-$HOME/.local/bin}"
VERSION="${ODOO_INSPECT_VERSION:-}"

usage() {
    cat <<'EOF'
Install odoo-inspect (Blood edition) prebuilt binary with SHA-256 verification,
or fall back to building from source with Blood 0.0.25.

Options:
  --version <tag>   Install a specific release tag (e.g. v0.7.0). Defaults to latest release.
  --dir <path>      Destination directory (default: $HOME/.local/bin or $INSTALL_DIR).
  -h, --help        Show this help message.

Environment:
  ODOO_INSPECT_VERSION   Same as --version
  INSTALL_DIR            Same as --dir
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --version)
            if [ "$#" -lt 2 ]; then
                echo "error: --version requires a value" >&2
                exit 1
            fi
            VERSION="$2"
            shift 2
            ;;
        --dir)
            if [ "$#" -lt 2 ]; then
                echo "error: --dir requires a value" >&2
                exit 1
            fi
            INSTALL_DIR="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "error: unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

detect_target() {
    os="$(uname -s)"
    arch="$(uname -m)"
    case "$os/$arch" in
        Linux/x86_64|Linux/amd64)
            echo "linux-x86_64"
            ;;
        Darwin/arm64|Darwin/aarch64)
            echo "macos-arm64"
            ;;
        *)
            echo ""
            ;;
    esac
}

fallback_blood() {
    if command -v blood >/dev/null 2>&1 && command -v git >/dev/null 2>&1; then
        echo "Falling back to building from source with Blood..." >&2
        src_tmp="$(mktemp -d)"
        trap 'rm -rf "$src_tmp"' EXIT
        if [ -n "$VERSION" ]; then
            git clone --depth 1 --branch "$VERSION" "https://github.com/${REPO}.git" "$src_tmp/repo"
        else
            git clone --depth 1 "https://github.com/${REPO}.git" "$src_tmp/repo"
        fi
        (
            cd "$src_tmp/repo"
            blood pkg fetch
            blood build --opt 3 --lto full odoo_inspect.main -o "$src_tmp/odoo-inspect"
        )
        mkdir -p "$INSTALL_DIR"
        cp "$src_tmp/odoo-inspect" "$INSTALL_DIR/odoo-inspect"
        chmod +x "$INSTALL_DIR/odoo-inspect"
        echo "Installed odoo-inspect to ${INSTALL_DIR}/odoo-inspect"
        exit 0
    fi
    echo "error: no prebuilt binary available for this environment and blood is not installed." >&2
    echo "Install Blood 0.0.25 from https://github.com/anomalyco/blood/releases and run:" >&2
    echo "  git clone https://github.com/${REPO}.git && cd odoo-inspect-blood && blood pkg fetch && make install" >&2
    exit 1
}

download() {
    url="$1"
    dest="$2"
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL "$url" -o "$dest"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$dest" "$url"
    else
        echo "error: curl or wget is required to download odoo-inspect" >&2
        exit 1
    fi
}

resolve_latest_tag() {
    api_url="https://api.github.com/repos/${REPO}/releases/latest"
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL "$api_url" 2>/dev/null \
            | sed -n 's/.*"tag_name":[[:space:]]*"\([^"]*\)".*/\1/p' \
            | head -n 1
    elif command -v wget >/dev/null 2>&1; then
        wget -qO- "$api_url" 2>/dev/null \
            | sed -n 's/.*"tag_name":[[:space:]]*"\([^"]*\)".*/\1/p' \
            | head -n 1
    else
        echo ""
    fi
}

verify_checksum() {
    sums_file="$1"
    archive_name="$2"
    expected="$(awk -v f="$archive_name" '$2 == f { print $1; exit }' "$sums_file")"
    if [ -z "$expected" ]; then
        echo "error: checksum entry for ${archive_name} not found in SHA256SUMS.txt" >&2
        return 1
    fi
    if command -v sha256sum >/dev/null 2>&1; then
        actual="$(sha256sum "$archive_name" | awk '{ print $1 }')"
    elif command -v shasum >/dev/null 2>&1; then
        actual="$(shasum -a 256 "$archive_name" | awk '{ print $1 }')"
    else
        echo "warning: sha256sum/shasum not found; skipping checksum verification" >&2
        return 0
    fi
    if [ "$actual" != "$expected" ]; then
        echo "error: SHA-256 mismatch for ${archive_name}" >&2
        echo "  expected: $expected" >&2
        echo "  actual:   $actual" >&2
        return 1
    fi
}

TARGET="$(detect_target)"
if [ -z "$TARGET" ]; then
    echo "No prebuilt archive for $(uname -s)/$(uname -m)." >&2
    fallback_blood
fi

if [ -z "$VERSION" ]; then
    VERSION="$(resolve_latest_tag || true)"
fi
if [ -z "$VERSION" ]; then
    echo "Could not resolve latest GitHub release tag for ${REPO}." >&2
    fallback_blood
fi

ARCHIVE="odoo-inspect-${VERSION}-${TARGET}.tar.gz"
BASE_URL="https://github.com/${REPO}/releases/download/${VERSION}"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

echo "Downloading ${ARCHIVE} (${VERSION})..."
if ! download "${BASE_URL}/${ARCHIVE}" "${TMP_DIR}/${ARCHIVE}" 2>/dev/null; then
    echo "Prebuilt archive ${ARCHIVE} not found on release ${VERSION}." >&2
    fallback_blood
fi

if download "${BASE_URL}/SHA256SUMS.txt" "${TMP_DIR}/SHA256SUMS.txt" 2>/dev/null; then
    (
        cd "$TMP_DIR"
        verify_checksum "SHA256SUMS.txt" "$ARCHIVE"
    )
    echo "SHA-256 verified."
fi

tar -xzf "${TMP_DIR}/${ARCHIVE}" -C "$TMP_DIR"
mkdir -p "$INSTALL_DIR"
cp "${TMP_DIR}/odoo-inspect" "${INSTALL_DIR}/odoo-inspect"
chmod +x "${INSTALL_DIR}/odoo-inspect"

echo "Installed odoo-inspect (${VERSION}) to ${INSTALL_DIR}/odoo-inspect"
case ":${PATH}:" in
    *":${INSTALL_DIR}:"*) ;;
    *)
        echo "Add to PATH: export PATH=\"${INSTALL_DIR}:\$PATH\""
        ;;
esac
"${INSTALL_DIR}/odoo-inspect" --version
