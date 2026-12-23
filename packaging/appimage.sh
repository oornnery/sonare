#!/usr/bin/env bash
# Builds dist/Sonare-<version>-x86_64.AppImage: a standalone Python with Sonare installed in it.
# Needs uv, curl, a C compiler and the X11 libraries of QT_X11_LIBS.
set -euo pipefail

cd "$(dirname "$0")/.."
PYTHON_VERSION=3.14
TOOL_URL=https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
# Qt's X11 plugin needs them, its wheel does not bring them and many desktops lack them: no window without them
QT_X11_LIBS=(libxcb-cursor.so.0 libxcb-icccm.so.4 libxcb-image.so.0 libxcb-keysyms.so.1
    libxcb-render-util.so.0 libxcb-util.so.1 libxkbcommon-x11.so.0)
version=$(uv version --short)
build=build/appimage
appdir=$build/Sonare.AppDir

rm -rf "$appdir"
mkdir -p "$appdir" dist
uv python install "$PYTHON_VERSION"
# -L: uv keeps the interpreter behind a symlink; the copy must be the real tree
cp -aL "$(dirname "$(dirname "$(uv python find --managed-python "$PYTHON_VERSION")")")" "$appdir/python"
# the versions the tests ran on: the lock, not whatever is newest today
uv export --frozen --no-dev --no-emit-project --no-hashes -o "$build/requirements.txt" >/dev/null
uv pip install --python "$appdir/python/bin/python3" --break-system-packages --no-cache -r "$build/requirements.txt"
uv pip install --python "$appdir/python/bin/python3" --break-system-packages --no-cache --no-deps .

qt_lib=$(find "$appdir/python" -type d -path '*/PySide6/Qt/lib')
for name in "${QT_X11_LIBS[@]}"; do
    path=$(ldconfig -p | awk -v name="$name" '$1 == name && /x86-64/ && !n++ { print $NF }')
    [ -n "$path" ] || { echo "$name is not installed" >&2; exit 1; }
    cp -L "$path" "$qt_lib/"
done

cp packaging/sonare.desktop "$appdir/sonare.desktop"
cp packaging/sonare-256.png "$appdir/sonare.png"
cat > "$appdir/AppRun" <<'RUN'
#!/bin/sh
here=$(dirname "$(readlink -f "$0")")
exec "$here/python/bin/python3" -m sonare "$@"
RUN
chmod +x "$appdir/AppRun"

if [ "${1:-}" = --appdir ]; then
    echo "$appdir"
    exit 0
fi
tool=$build/appimagetool
[ -x "$tool" ] || { curl -fsSL -o "$tool" "$TOOL_URL" && chmod +x "$tool"; }
ARCH=x86_64 "$tool" --appimage-extract-and-run "$appdir" "dist/Sonare-$version-x86_64.AppImage"
