from anonimizer.update import REPO, RELEASES_API, _is_newer, available_update, notice


def test_origem_e_so_este_repositorio():
    assert REPO == "ruibarbosareb/anonimizer"
    assert RELEASES_API == "https://api.github.com/repos/ruibarbosareb/anonimizer/releases/latest"


def test_versao_mais_recente():
    assert _is_newer("v0.2.0", "0.1.0")
    assert _is_newer("0.1.10", "0.1.9")
    assert not _is_newer("0.1.0", "0.1.0")
    assert not _is_newer("v0.1.0", "0.2.0")
    assert not _is_newer("outro", "0.1.0")


def test_so_aceita_a_resposta_desse_endereco(monkeypatch):
    class Response:
        def __init__(self, url: str) -> None:
            self.url = url

        def geturl(self) -> str:
            return self.url

        def read(self) -> bytes:
            return b'{"tag_name": "v9.0.0", "html_url": "https://example.com"}'

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> bool:
            return False

    monkeypatch.setattr("anonimizer.update.urlopen", lambda *_args, **_kwargs: Response("https://example.com"))
    assert available_update("0.1.0") is None

    monkeypatch.setattr(
        "anonimizer.update.urlopen",
        lambda *_args, **_kwargs: Response(RELEASES_API),
    )
    assert available_update("0.1.0") == "v9.0.0"


def test_mensagem_indica_o_repositorio():
    text = notice("v0.2.0")
    assert "v0.2.0" in text
    assert "github.com/ruibarbosareb/anonimizer" in text
    assert "http" not in text
