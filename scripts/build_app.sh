#!/bin/sh
# Gera a app do sistema atual.
set -eu
cd "$(dirname "$0")/.."

py=python3
if [ "$(uname)" = "Darwin" ]; then
  origin=$(python3 -c 'import sys; print(sys.base_prefix)' 2>/dev/null || true)
  case "$origin" in
    /Library/Developer/*|/Applications/Xcode*)
      if [ -x /opt/homebrew/bin/python3.11 ]; then
        py=/opt/homebrew/bin/python3.11
      else
        echo "O Python do macOS não serve. Instala com: brew install python@3.11 python-tk@3.11" >&2
        exit 1
      fi
      ;;
  esac
fi

if [ "${SKIP_PIP:-}" != "1" ]; then
  "$py" -m pip install -r requirements.txt pyinstaller
  "$py" -m spacy download pt_core_news_sm
  "$py" -m spacy download en_core_web_sm
fi

sep=":"
icon=""
if [ "$(uname)" = "Darwin" ]; then
  icon="--icon=assets/icon.icns --osx-bundle-identifier=com.rebortec.anonimizer"
fi

name="Rebortec anonymizer"
# shellcheck disable=SC2086
"$py" -m PyInstaller --noconfirm --clean --windowed --name "$name" \
  --paths . $icon \
  --add-data "assets${sep}assets" \
  --collect-submodules anonimizer \
  --hidden-import spacy --hidden-import fitz --hidden-import PIL \
  --hidden-import openpyxl --hidden-import pytesseract \
  --collect-all spacy --collect-all thinc --collect-all blis \
  --collect-all pt_core_news_sm --collect-all en_core_web_sm \
  --copy-metadata spacy --copy-metadata thinc \
  --copy-metadata pt_core_news_sm --copy-metadata en_core_web_sm \
  anonimizer/__main__.py

if [ "$(uname)" = "Darwin" ]; then
  app="dist/$name.app"
  dest="$app/Contents/MacOS"
else
  app=""
  dest="dist/$name"
fi
sh scripts/copy_tesseract.sh "$dest"
if [ "$(uname)" = "Darwin" ]; then
  codesign --force --deep --sign - "$app" || true
  rm -f dist/Rebortec-anonymizer-macos.zip
  ditto -c -k --keepParent "$app" dist/Rebortec-anonymizer-macos.zip
  echo "Pacote em dist/Rebortec-anonymizer-macos.zip"
else
  rm -f dist/Rebortec-anonymizer-linux.tar.gz
  tar -C dist -czf dist/Rebortec-anonymizer-linux.tar.gz "$name"
  echo "Pacote em dist/Rebortec-anonymizer-linux.tar.gz"
fi
