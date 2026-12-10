# Gera a app no Windows.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if ($env:SKIP_PIP -ne "1") {
  python -m pip install -r requirements.txt pyinstaller
  python -m spacy download pt_core_news_sm
  python -m spacy download en_core_web_sm
}

python -m PyInstaller --noconfirm --clean --windowed --name "Rebortec anonymizer" `
  --paths . --icon assets/icon.ico `
  --add-data "assets;assets" `
  --collect-submodules anonimizer `
  --hidden-import spacy --hidden-import fitz --hidden-import PIL `
  --hidden-import openpyxl --hidden-import pytesseract `
  --collect-all spacy --collect-all thinc --collect-all blis `
  --collect-all pt_core_news_sm --collect-all en_core_web_sm `
  --copy-metadata spacy --copy-metadata thinc `
  --copy-metadata pt_core_news_sm --copy-metadata en_core_web_sm `
  anonimizer/__main__.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$dest = Join-Path (Get-Location) "dist\Rebortec anonymizer"
if (-not (Test-Path $dest)) {
  throw "A compilação não criou a pasta de saída."
}

$tess = Get-Command tesseract -ErrorAction SilentlyContinue
if ($null -eq $tess) {
  Write-Host "Tesseract não encontrado. A app usa o que estiver no PATH."
} else {
  $install = Split-Path $tess.Source -Parent
  Copy-Item (Join-Path $install "tesseract.exe") $dest -Force
  Get-ChildItem $install -Filter "*.dll" | Copy-Item -Destination $dest -Force
  New-Item -ItemType Directory -Force -Path (Join-Path $dest "tessdata") | Out-Null
  foreach ($lang in @("por", "eng")) {
    $trained = Join-Path $install "tessdata\$lang.traineddata"
    if (Test-Path $trained) {
      Copy-Item $trained (Join-Path $dest "tessdata\$lang.traineddata") -Force
    }
  }
}

$zip = Join-Path (Get-Location) "dist\Rebortec-anonymizer-windows.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $dest -DestinationPath $zip
Write-Host "Pacote em $zip"
