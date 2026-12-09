"""Executa um item: até duas tentativas, cada uma com outra semente (RF05, RF06)."""

from dataclasses import dataclass, replace
from pathlib import Path

from gerador.armazenamento import Tentativa, gravar_aceita, gravar_tentativa
from gerador.conferencias import Repeticoes, conferir_questao, embaralhar
from gerador.metricas import medir, tokens_por_segundo
from gerador.modelo import Geracao, Modelo, ParamsGeracao
from gerador.planejador import Item
from gerador.prompt import hash_prompt, montar_mensagens
from gerador.validacao import validar_resposta


@dataclass(frozen=True)
class ConfigPipeline:
    system: str
    versao_prompt: str
    nome_modelo: str
    threads: int
    params: ParamsGeracao  # a semente é trocada a cada tentativa
    max_tentativas: int = 2
    tempo_limite_s: float = 600.0
    tempo_carga_s: float = 0.0


@dataclass(frozen=True)
class ResultadoItem:
    aceita: bool
    tentativas_feitas: int


def semente_da_tentativa(semente_base: int, ordem: int, tentativa: int) -> int:
    """Mesma regra do protótipo: a semente muda por item e por tentativa."""
    return semente_base + ordem * 10 + tentativa


def _chamar(modelo: Modelo, mensagens: list[dict[str, str]], params: ParamsGeracao):
    try:
        return modelo.gerar(mensagens, params), None
    except Exception as e:  # falha do modelo conta como tentativa falha (RF05)
        return None, f"erro na geração: {e}"


def executar_item(
    item: Item,
    modelo: Modelo,
    pasta: Path,
    config: ConfigPipeline,
    ordem: int,
    ja_feitas: int = 0,
    repeticoes: Repeticoes | None = None,
) -> ResultadoItem:
    """Roda as tentativas que faltam para o item.

    `ja_feitas` permite continuar um item interrompido (RF09): as tentativas
    anteriores não são refeitas. Para na primeira tentativa aceita.
    `repeticoes` deve ser o mesmo objeto em todos os itens de uma execução (RF12).
    """
    if repeticoes is None:
        repeticoes = Repeticoes()
    h = item.habilidade
    semente_base = config.params.semente
    feitas = ja_feitas
    for numero in range(ja_feitas + 1, config.max_tentativas + 1):
        semente = semente_da_tentativa(semente_base, ordem, numero)
        params = replace(config.params, semente=semente)
        mensagens = montar_mensagens(h.ano, h.codigo, h.texto, item.dificuldade, config.system)

        medida = medir(lambda: _chamar(modelo, mensagens, params))
        geracao, erro_geracao = medida.valor
        bruto = geracao.texto if geracao else ""
        tokens = geracao.tokens_saida if geracao else 0

        val = validar_resposta(bruto)
        if erro_geracao is None and medida.tempo_s > config.tempo_limite_s:
            erro = "tempo limite excedido"
        else:
            erro = erro_geracao or val.erro
        questao = val.questao if erro is None else None

        gravar_tentativa(pasta, Tentativa(
            item_id=item.item_id,
            tentativa=numero,
            semente=semente,
            versao_prompt=config.versao_prompt,
            prompt_sha256=hash_prompt(config.system),
            modelo=config.nome_modelo,
            threads=config.threads,
            repeat_penalty=params.repeat_penalty,
            max_tokens=params.max_tokens,
            tempo_carga_s=config.tempo_carga_s,
            ram_base_mb=medida.ram_base_mb,
            tempo_resposta_s=medida.tempo_s,
            ram_pico_mb=medida.ram_pico_mb,
            tokens_saida=tokens,
            tokens_por_s=tokens_por_segundo(tokens, medida.tempo_s),
            json_puro=val.json_puro,
            json_extraido=val.json_extraido,
            aceita=questao is not None,
            erro=erro,
            resposta_bruta=bruto,
        ))
        feitas = numero

        if questao is not None:
            conf = conferir_questao(questao, item.dificuldade, repeticoes)
            emb = embaralhar(questao, semente)
            gravar_aceita(pasta, {
                "item_id": item.item_id,
                "ano": h.ano,
                "unidade_tematica": h.unidade_tematica,
                "habilidade": h.codigo,
                "habilidade_texto": h.texto,
                "dificuldade": item.dificuldade,
                "questao": emb.questao.model_dump(),
                "letra_original": emb.letra_original,
                "dificuldade_conferida": conf.dificuldade_conferida,
                "gabarito_conferido": conf.gabarito_conferido,
                "repetida": conf.repetida,
                "tentativas": numero,
            })
            return ResultadoItem(aceita=True, tentativas_feitas=feitas)

    return ResultadoItem(aceita=False, tentativas_feitas=feitas)
