# Compila uma pasta nativa no Windows. Não gera arquivo Python.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if ($env:SKIP_PIP -ne "1") {
  python -m pip install -r requirements.txt "nuitka>=2.4,<2.5"
  python -m spacy download pt_core_news_sm
}

if (-not $env:NUMBER_OF_PROCESSORS) { $env:NUMBER_OF_PROCESSORS = "2" }
python -m nuitka --standalone --assume-yes-for-downloads --mingw64 --lto=no `
  --nofollow-imports --follow-import-to=anonimizer --enable-plugin=tk-inter `
  --include-package=pt_core_news_sm --include-package-data=pt_core_news_sm `
  --include-package-data=spacy --include-package-data=thinc --include-package-data=blis `
  --include-distribution-metadata=spacy --include-distribution-metadata=thinc `
  --include-distribution-metadata=pt_core_news_sm `
  --include-data-dir=assets=assets --windows-icon-from-ico=assets/icon.ico `
  --jobs=$env:NUMBER_OF_PROCESSORS --output-dir=dist --output-filename=Rebortec --windows-console-mode=disable anonimizer/__main__.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$dest = Get-ChildItem -Path dist -Directory | Where-Object { $_.Name -like "*.dist" } | Select-Object -First 1
if ($null -eq $dest) {
  throw "A compilação não criou a pasta de saída."
}

$tess = Get-Command tesseract -ErrorAction SilentlyContinue
if ($null -eq $tess) {
  Write-Host "Tesseract não encontrado. A app usa o que estiver no PATH."
} else {
  $install = Split-Path $tess.Source -Parent
  Copy-Item (Join-Path $install "tesseract.exe") $dest.FullName -Force
  Get-ChildItem $install -Filter "*.dll" | Copy-Item -Destination $dest.FullName -Force
  $trained = Join-Path $install "tessdata\por.traineddata"
  New-Item -ItemType Directory -Force -Path (Join-Path $dest.FullName "tessdata") | Out-Null
  if (Test-Path $trained) {
    Copy-Item $trained (Join-Path $dest.FullName "tessdata\por.traineddata") -Force
  }
}

$zip = Join-Path (Get-Location) "dist\Rebortec-windows.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $dest.FullName -DestinationPath $zip
Write-Host "Pacote em $zip"
