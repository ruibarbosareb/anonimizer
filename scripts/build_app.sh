#!/bin/sh
# Compila uma pasta nativa para o sistema atual. Não gera arquivo Python.
set -eu
cd "$(dirname "$0")/.."

if [ "${SKIP_PIP:-}" != "1" ]; then
  python3 -m pip install -r requirements.txt "nuitka>=2.4,<2.5"
  python3 -m spacy download pt_core_news_sm
fi

jobs=$(sysctl -n hw.ncpu 2>/dev/null || nproc 2>/dev/null || echo 2)
# Só o código da app vai para C. As bibliotecas entram como estão, senão a compilação demora horas.
args="--standalone --assume-yes-for-downloads --lto=no --jobs=$jobs --nofollow-imports --follow-import-to=anonimizer --enable-plugin=tk-inter --include-package=pt_core_news_sm --include-package-data=pt_core_news_sm --include-package-data=spacy --include-package-data=thinc --include-package-data=blis --include-distribution-metadata=spacy --include-distribution-metadata=thinc --include-distribution-metadata=pt_core_news_sm --include-data-dir=assets=assets --output-dir=dist --output-filename=Rebortec"
if [ "$(uname)" = "Darwin" ]; then
  args="$args --macos-create-app-bundle --macos-app-icon=assets/icon.icns --macos-app-name=Rebortec"
fi

# shellcheck disable=SC2086
python3 -m nuitka $args anonimizer/__main__.py

if [ "$(uname)" = "Darwin" ]; then
  if [ -d dist/Rebortec.app ]; then
    app="dist/Rebortec.app"
  else
    app=$(find dist -maxdepth 1 -name '*.app' -type d | head -1)
  fi
  dest="$app/Contents/MacOS"
else
  dest=$(find dist -maxdepth 1 -type d -name '*.dist' | head -1)
  app=""
fi
sh scripts/copy_tesseract.sh "$dest"
if [ "$(uname)" = "Darwin" ]; then
  codesign --force --deep --sign - "$app" || true
  rm -f dist/Rebortec-macos.zip
  ditto -c -k --keepParent "$app" dist/Rebortec-macos.zip
  echo "Pacote em dist/Rebortec-macos.zip"
else
  rm -f dist/Rebortec-linux.tar.gz
  tar -C dist -czf dist/Rebortec-linux.tar.gz "$(basename "$dest")"
  echo "Pacote em dist/Rebortec-linux.tar.gz"
fi
