import json
import threading

import fitz

from anonimizer.pipeline import collect, run_batch


def test_pdf_substitui_email_e_nif(tmp_path):
    source = tmp_path / "nota.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Contacto ana@example.com e o NIF 501964843.")
    document.save(source)
    document.close()
    output = tmp_path / "saida"
    batch = run_batch([source], output, {"email", "nif"})
    assert batch.files[0].error is None
    text = batch.files[0].preview.read_text(encoding="utf-8")
    assert "ana@example.com" not in text
    assert "501964843" not in text
    assert "[EMAIL]" in text and "[NIF]" in text
    assert (output / "nota.anon.pdf").is_file()


def test_pasta_espelha_estrutura_e_ignora_anonimizado(tmp_path):
    root = tmp_path / "inbox"
    (root / "sub").mkdir(parents=True)
    (root / "sub" / "pessoas.csv").write_text("ana@example.com,42\n", encoding="utf-8")
    (root / "notas.txt").write_text("ana@example.com\n", encoding="utf-8")
    skipped = root / "anonimizado"
    skipped.mkdir()
    (skipped / "velho.csv").write_text("ana@example.com\n", encoding="utf-8")
    files, found_root = collect([root])
    assert found_root == root.resolve()
    assert files == [(root / "sub" / "pessoas.csv").resolve()]
    output = tmp_path / "anonimizado"
    batch = run_batch((files, found_root), output, {"email"})
    assert (output / "sub" / "pessoas.anon.csv").is_file()
    assert "ana@example.com" not in (output / "sub" / "pessoas.anon.txt").read_text(encoding="utf-8")
    summary = json.loads((output / "resumo.json").read_text(encoding="utf-8"))
    assert summary["contagens"]["[EMAIL]"] == 1
    assert "ana@example.com" not in json.dumps(summary)


def test_cancelar_para_entre_ficheiros(tmp_path):
    first = tmp_path / "a.csv"
    second = tmp_path / "b.csv"
    first.write_text("ana@example.com\n", encoding="utf-8")
    second.write_text("ana@example.com\n", encoding="utf-8")
    cancel = threading.Event()

    def on_item(_index, _total, _source, result):
        if result is not None:
            cancel.set()

    batch = run_batch([first, second], tmp_path / "out", {"email"}, on_item=on_item, cancel=cancel)
    assert batch.cancelled
    assert len(batch.files) == 1
