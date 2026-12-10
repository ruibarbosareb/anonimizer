import pytest
from openpyxl import Workbook

from anonimizer.detect import anonymize, cc_valido, detect, iban_valido, nif_valido, niss_valido
from anonimizer.ocr import Word, boxes_for_hits
from anonimizer.tabular import anonymize_cell, process_xlsx


def test_nif_valido_e_invalido():
    assert nif_valido("501964843")
    assert not nif_valido("123456780")
    assert not nif_valido("12345")


def test_niss_e_cc():
    assert niss_valido("12345678902")
    assert niss_valido("11111111110")
    assert not niss_valido("11111111111")
    assert cc_valido("00000000 0 ZZ4")
    assert not cc_valido("00000000 0 ZZ3")


def test_email_e_telefone():
    text = "escrever para ana@example.com ou ligar 212345678"
    result = anonymize(text, {"email", "telefone", "nif"})
    assert result == "escrever para [EMAIL] ou ligar [TELEFONE]"
    assert anonymize("O email é ana@example.com.", {"email"}) == "O email é [EMAIL]."
    assert anonymize("site ana@example.com.br hoje", {"email"}) == "site [EMAIL] hoje"


def test_nif_ganha_ao_telefone_no_mesmo_numero():
    number = _nif_com_prefixo("91")
    hits = detect(number, {"nif", "telefone"})
    assert [hit.label for hit in hits] == ["[NIF]"]


def test_sobreposicao_morada_e_codigo_postal():
    text = "Rua do Sol 10, 1000-001"
    labels = {hit.label for hit in detect(text, {"morada", "codigo_postal"})}
    assert labels == {"[MORADA]", "[CODIGO_POSTAL]"}


def test_iban_ip_mac_e_coordenadas():
    iban = _iban("000201231234567890154")
    assert iban_valido(iban)
    text = f"{iban} 8.8.8.8 00:1A:2B:3C:4D:5E 38.7223, -9.1393"
    labels = {hit.label for hit in detect(text, {"iban", "ip", "mac", "coordenadas"})}
    assert labels == {"[IBAN]", "[IP]", "[MAC]", "[COORDENADAS]"}


def test_utente_so_com_contexto():
    assert detect("processo 123456789", {"utente"}) == []
    hits = detect("número de utente 123456789", {"utente", "nif"})
    assert [hit.label for hit in hits] == ["[UTENTE]"]


def test_nome_e_local_nao_apagam_o_email():
    pytest.importorskip("pt_core_news_sm")
    text = "A Ana Silva vive em Lisboa e o email é ana@example.com."
    result = anonymize(text)
    assert result == "A [PESSOA] vive em [LOCAL] e o email é [EMAIL]."


def test_numero_normal_fica():
    assert anonymize("total 42 unidades", {"nif", "telefone", "cartao"}) == "total 42 unidades"


def test_outros_idiomas():
    text = (
        "John Smith, María García, calle Mayor 12, +44 20 7946 0958, "
        "DE89 3704 0044 0532 0130 00, SW1A 1AA, Baker Street"
    )
    result = anonymize(text, {"pessoa", "morada", "telefone", "iban", "codigo_postal"})
    for raw in ("John Smith", "María García", "Mayor", "+44", "DE89", "SW1A", "Baker"):
        assert raw not in result
    assert "[PESSOA]" in result
    assert "[MORADA]" in result
    assert "[TELEFONE]" in result
    assert "[IBAN]" in result
    assert "[CODIGO_POSTAL]" in result


def test_celula_excel_mista(tmp_path):
    assert anonymize_cell("Ana Costa ana@example.com total 42", {"email", "pessoa"}) == (
        "[PESSOA] [EMAIL] total 42"
    )
    book = Workbook()
    sheet = book.active
    sheet["A1"] = "Ana Costa ana@example.com total 42"
    sheet["B1"] = 501964843
    sheet["C1"] = 42
    path = tmp_path / "folha.xlsx"
    book.save(path)
    book.close()
    out = tmp_path / "folha.anon.xlsx"
    preview = tmp_path / "folha.anon.txt"
    process_xlsx(path, {".xlsx": out, ".txt": preview}, {"email", "nif", "pessoa"})
    again = __import__("openpyxl").load_workbook(out)
    assert again.active["A1"].value == "[PESSOA] [EMAIL] total 42"
    assert again.active["B1"].value == "[NIF]"
    assert again.active["C1"].value == 42
    again.close()


def test_caixa_ocr_cobre_o_intervalo():
    word = Word("ana@example.com", 0, 15, 1, 2, 30, 12, 90)
    other = Word("total", 16, 21, 40, 2, 20, 12, 90)
    hits = detect("ana@example.com total", {"email"})
    covered = boxes_for_hits([word, other], hits)
    assert covered == [word]


def _nif_com_prefixo(prefixo: str) -> str:
    for serial in range(1_000_000):
        body = f"{prefixo}{serial:06d}"
        total = sum((9 - index) * int(digit) for index, digit in enumerate(body))
        check = (11 - total) % 11 % 10
        return body + str(check)
    raise AssertionError("sem NIF")


def _iban(bban: str) -> str:
    rearranged = bban + "PT00"
    digits = "".join(str(ord(char) - 55) if char.isalpha() else char for char in rearranged)
    check = 98 - (int(digits) % 97)
    return f"PT{check:02d}{bban}"
