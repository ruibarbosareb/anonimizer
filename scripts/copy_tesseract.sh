#!/bin/sh
# Copia o binário do Tesseract, as bibliotecas e o idioma português para junto da app.
set -eu
dest="${1:?pasta de destino}"
bin=$(command -v tesseract || true)
if [ -z "$bin" ]; then
  echo "Tesseract não encontrado. A app usa o que estiver no PATH."
  exit 0
fi
mkdir -p "$dest/tessdata"
cp "$bin" "$dest/tesseract"
chmod +x "$dest/tesseract"

prefix=$(dirname "$(dirname "$bin")")
data="$prefix/share/tessdata"
if [ ! -f "$data/por.traineddata" ] && [ -f /opt/homebrew/share/tessdata/por.traineddata ]; then
  data="/opt/homebrew/share/tessdata"
fi
for lang in por eng; do
  if [ -f "$data/$lang.traineddata" ]; then
    cp "$data/$lang.traineddata" "$dest/tessdata/"
  fi
done

if [ "$(uname)" != "Darwin" ]; then
  exit 0
fi

copy_deps() {
  target="$1"
  otool -L "$target" | awk 'NR>1 {print $1}' | while read -r lib; do
    case "$lib" in
      /usr/lib/*|/System/*|@*) continue ;;
    esac
    base=$(basename "$lib")
    if [ ! -f "$lib" ]; then
      continue
    fi
    if [ ! -f "$dest/$base" ]; then
      cp "$lib" "$dest/$base"
      chmod +w "$dest/$base"
      install_name_tool -id "@executable_path/$base" "$dest/$base" || true
      copy_deps "$dest/$base"
    fi
    install_name_tool -change "$lib" "@executable_path/$base" "$target" || true
  done
}
copy_deps "$dest/tesseract"
