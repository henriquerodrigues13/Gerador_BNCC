from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent


def test_pacote_importa():
    import gerador

    assert gerador.__doc__


def test_pastas_do_projeto_existem():
    for pasta in ["src/gerador", "dados", "prompts", "modelos", "saidas", "specs"]:
        assert (RAIZ / pasta).is_dir(), pasta


def test_config_carrega_com_chaves_esperadas():
    config = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    assert set(config) == {"modelo", "geracao", "prompt", "saida"}
    assert config["geracao"]["max_tentativas"] == 2
