# Rebortec anonymizer

App de secretária para Windows, macOS e Linux. Anonimiza PDF, imagem, Excel e CSV no próprio computador, antes de o texto ir para um modelo de linguagem. O original não é alterado.

Etiquetas fixas, sem mapa para reverter: `[PESSOA]`, `[EMAIL]`, `[TELEFONE]`, `[NIF]`, `[NISS]`, `[CC]`, `[UTENTE]`, `[IP]`, `[MAC]`, `[MORADA]`, `[LOCAL]`, `[CODIGO_POSTAL]`, `[COORDENADAS]`, `[IBAN]`, `[CARTAO]`. Organizações ficam de fora até serem ligadas em Mais opções.

Retirar estes identificadores não torna, por si, o documento anónimo no sentido do RGPD se o resto do texto ainda identificar a pessoa.

## Usar

```sh
python3 -m pip install -r requirements.txt
python3 -m spacy download pt_core_news_sm
python3 -m spacy download en_core_web_sm
python3 -m anonimizer
```

Nomes e locais usam português e inglês. Nomes próprios noutras línguas com alfabeto latino, telefones internacionais, IBAN e moradas também são apanhados. O Tesseract com `por` e `eng` tem de estar instalado (`brew install tesseract-lang`, `apt install tesseract-ocr-por tesseract-ocr-eng` ou o instalador do Windows). Sem ele, PDF com texto e folhas de cálculo funcionam; imagem e PDF digitalizado não.

**Escolher ficheiros** ou **Escolher pasta**. A pasta entra com as subpastas. A saída fica em `anonimizado/`, ao lado, com a mesma estrutura. Durante o lote o botão passa a **Cancelar**.

A instalação (pip, modelo, Tesseract) usa a rede uma vez. O processamento dos ficheiros não abre ligações. Ao abrir, a app pergunta só a [github.com/ruibarbosareb/anonimizer](https://github.com/ruibarbosareb/anonimizer) se há uma release mais recente e, nesse caso, mostra uma mensagem. Não transfere nem instala nada. Sem rede, a mensagem não aparece.

## Descarregar

A versão compilada para macOS e Windows está em [github.com/ruibarbosareb/anonimizer/releases](https://github.com/ruibarbosareb/anonimizer/releases).

## Compilar

A compilação corre nesta máquina. No GitHub entra só o zip da release.

```sh
sh scripts/build_app.sh
```

No Windows: `powershell -File scripts/build_app.ps1`. O script copia o Tesseract e o `por.traineddata` para junto da app, se existirem.

PyMuPDF está sob a licença AGPL.
