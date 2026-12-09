# Gerador de Questões de Matemática BNCC

Gera questões de múltipla escolha para o **2º, 5º e 9º ano**, a partir das habilidades da BNCC, em três níveis de dificuldade, usando um modelo pequeno (SLM) executado localmente. Segue a linha do Protocolo Experimental: mede **RAM, JSON aceito e tempo de resposta** e salva o que foi gerado.

## Desenvolvimento orientado por especificação (SDD)

| Documento | Conteúdo | Situação |
|---|---|---|
| `specs/constitution.md` | Princípios do projeto | Aprovado |
| `specs/001-gerador-questoes/spec.md` | O que o sistema deve fazer | Aprovado |
| `specs/001-gerador-questoes/plan.md` | Como será construído | Rascunho, aguardando validação |
| `specs/001-gerador-questoes/tasks.md` | Tarefas em ordem | Pronto para executar |

Mudanças de comportamento são registradas na especificação antes de irem para o código. **Estado atual:** o projeto completo ainda será implementado; existe apenas o protótipo `gerar_amostra.py`, testado com modelo simulado.

## 1. Decisões do projeto

| Item | Decisão |
|---|---|
| Disciplina | Matemática |
| Modelo | Qwen3.5-4B, GGUF Q4_K_M (`unsloth/Qwen3.5-4B-GGUF`) |
| Meta de aprovação na revisão | A definir após o teste rápido (referência inicial: 70%) |
| Hardware | Notebook i5-1235U, 8 GB de RAM, sem GPU |
| Interface | Linha de comando |
| Geração | Uma questão por chamada |
| Tentativas | Até 2. Se ambas falharem, passa para a próxima |
| Alternativas | 5 (A a E), como no dataset |
| Dificuldade | Fácil, Moderado, Difícil. A conferência **só registra** |
| Armazenamento | JSONL |
| Quantidade | Primeira amostra: 150 questões (10 por unidade temática em cada ano). Depois, a definir |
| Prazo | Sem prazo, prioridade para qualidade |

## 2. Arquitetura

```mermaid
flowchart TD
    CLI[CLI] --> SEL[Seletor: ano, habilidade, dificuldade]
    HAB[(habilidades.json)] --> SEL
    SEL --> PR[Montador de prompt]
    PR --> LLM[Modelo GGUF via llama-cpp-python]
    LLM --> VAL{JSON e schema válidos?}
    VAL -- não, 1ª tentativa --> LLM
    VAL -- não, 2ª tentativa --> PROX[Próxima geração]
    VAL -- sim --> CONF[Conferências: dificuldade, gabarito, repetição]
    CONF --> EMB[Embaralha alternativas]
    EMB --> OK[(aceitas.jsonl)]
    LLM -. métricas de cada tentativa .-> LOG[(tentativas.jsonl)]
    LOG --> REL[Relatório]
    OK --> REV[Revisão humana]
```

| Módulo | Responsabilidade |
|---|---|
| `dados` | Carregar e validar as habilidades |
| `planejador` | Montar os itens com ID estável, o teste rápido e a amostra |
| `prompt` | Montar as mensagens no mesmo formato do dataset |
| `modelo` | Carregar o GGUF uma vez e gerar |
| `validacao` | Interpretar o JSON e aplicar o schema |
| `conferencias` | Dificuldade, gabarito e repetição (só registram) |
| `metricas` | Tempo, RAM e tokens |
| `armazenamento` | Gravar os JSONL |
| `relatorio` | Consolidar os resultados |
| `revisao` | Exportar blocos em texto para revisão fora do projeto |

## 3. Estrutura de pastas

```
gerador-bncc/
├── README.md
├── pyproject.toml
├── config.yaml
├── specs/
│   ├── constitution.md
│   └── 001-gerador-questoes/
│       ├── spec.md
│       ├── plan.md
│       └── tasks.md
├── dados/
│   └── habilidades.json
├── prompts/
│   └── system_v1.txt
├── modelos/                 # arquivo .gguf (fora do Git)
├── src/gerador/
│   ├── __init__.py
│   ├── __main__.py          # CLI
│   ├── dados.py
│   ├── planejador.py
│   ├── prompt.py
│   ├── modelo.py
│   ├── schemas.py
│   ├── validacao.py
│   ├── conferencias.py
│   ├── metricas.py
│   ├── pipeline.py
│   ├── armazenamento.py
│   ├── relatorio.py
│   └── revisao.py
├── saidas/
│   └── <execucao_id>/
│       ├── plano.json
│       ├── aceitas.jsonl
│       ├── revisao_NN.txt
│       ├── resumo.json
│       ├── tentativas.jsonl
│       ├── config_usada.yaml
│       └── relatorio.md
└── tests/
```

## 4. Dados de entrada

`dados/habilidades.json` foi convertido das três planilhas: **71 habilidades** (23 do 2º ano, 25 do 5º e 23 do 9º), todas vigentes.

```json
{
  "codigo": "EF05MA08",
  "ano": 5,
  "componente": "Matemática",
  "unidade_tematica": "Números",
  "objetos_conhecimento": ["..."],
  "texto": "Resolver e elaborar problemas de multiplicação e divisão ...",
  "vigencia_status": "vigente",
  "geracao_texto": "direta"
}
```

O campo `geracao_texto` é uma **classificação proposta, a ser revisada**. As 15 habilidades marcadas como `revisar` pedem ações como desenhar, medir, pesquisar, demonstrar ou ler gráficos, difíceis de avaliar em múltipla escolha só com texto:

- **2º ano:** EF02MA02, 13, 16, 22, 23
- **5º ano:** EF05MA17, 18, 21, 25
- **9º ano:** EF09MA10, 15, 17, 21, 22, 23

Por padrão, a geração usa as habilidades `direta`. Com `--incluir-revisar`, entram todas.

## 5. Prompt

O formato segue o dataset (`messages` com `system` e `user`). O texto de sistema do dataset vai, sem alterações, para `prompts/system_v1.txt`, com 1 questão por pedido:

```
Gere 1 questão(ões) de matemática. Ano: 5º ano. Habilidade: EF05MA08 — <texto da habilidade>. Dificuldade: Fácil.
```

- Usar o template de chat gravado no próprio GGUF.
- Cada mudança no prompt cria um novo arquivo (`system_v2.txt`) e a versão fica registrada em cada tentativa.
- O dataset identifica habilidades por códigos como `H06`; este projeto usa os códigos da BNCC. Se o modelo for refinado com esse dataset, vale testar se a troca de código afeta o resultado.

## 6. Saída do modelo e schema

A resposta é um objeto com a lista `questoes`, validado com Pydantic:

| Campo | Regra |
|---|---|
| `questoes` | Exatamente 1 item |
| `enunciado` | Texto com pelo menos 10 caracteres |
| `alternativas` | Chaves A a E, todas preenchidas e diferentes entre si |
| `resolucao_passo_a_passo` | Texto com pelo menos 10 caracteres |
| `resposta_correta` | Uma letra de A a E |
| `difficulty` | `EASY`, `MEDIUM` ou `HARD` |

Campos fora desse schema reprovam a tentativa.

Implementação:

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Alternativas(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    A: str = Field(min_length=1)
    B: str = Field(min_length=1)
    C: str = Field(min_length=1)
    D: str = Field(min_length=1)
    E: str = Field(min_length=1)

class Questao(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    enunciado: str = Field(min_length=10)
    alternativas: Alternativas
    resolucao_passo_a_passo: str = Field(min_length=10)
    resposta_correta: Literal["A", "B", "C", "D", "E"]
    difficulty: Literal["EASY", "MEDIUM", "HARD"]

    @field_validator("alternativas")
    @classmethod
    def alternativas_distintas(cls, v):
        if len(set(v.model_dump().values())) != 5:
            raise ValueError("alternativas repetidas")
        return v

class Resposta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    questoes: list[Questao] = Field(min_length=1, max_length=1)
```

## 7. Tentativas e aceitação

Uma tentativa **falha** quando há erro ou estouro de tempo na geração, o texto não contém JSON válido ou o JSON não respeita o schema. A 2ª tentativa usa outra semente. Se também falhar, o item é registrado como falho e a execução continua.

Duas métricas de JSON são registradas:

- `json_puro`: a resposta inteira já é um JSON válido.
- `json_extraido`: o JSON foi recuperado de dentro de um texto maior.

A questão é aceita quando o JSON (puro ou extraído) passa no schema. **Aceita significa formato correto**; a correção matemática e pedagógica é verificada nas conferências e na revisão humana.

## 8. Conferências (somente registram)

### 8.1 Dificuldade

| Pedido | `difficulty` | Operações na resolução | Contexto esperado |
|---|---|---|---|
| Fácil | EASY | 1 | Direto |
| Moderado | MEDIUM | 2 | Situação do cotidiano |
| Difícil | HARD | 3 ou mais | Interpretação e combinação de ideias |

A primeira versão do verificador conta os sinais `-`, `+`, `x` e `÷` entre números na resolução: 1 indica Fácil, 2 indica Moderado e 3 ou mais indica Difícil. Sem contas, não há como estimar.

Resultado: `dificuldade_conferida` = `true`, `false` ou `null`. É uma aproximação: o contexto fica para a revisão humana, e os limites devem ser ajustados para cada ano.

Implementação:

```python
import re


def conferir_dificuldade(q, pedida):
    total = len(re.findall(r"(?<=\d)\s*[-+x÷]\s*(?=\d)", q.resolucao_passo_a_passo))
    if total == 0:
        return None
    return {1: "Fácil", 2: "Moderado"}.get(total, "Difícil") == pedida
```

### 8.2 Gabarito
Recalcular em Python as contas escritas na resolução e comparar o resultado final com o texto da alternativa marcada. Registrar `gabarito_conferido` (`true`, `false` ou `null` quando a resposta não for numérica). Usar um avaliador próprio, restrito às quatro operações, e tratar o formato brasileiro de números (`1.200,50`).

### 8.3 Repetição
Normalizar o enunciado (minúsculas, sem acentos e espaços extras), gerar um hash e comparar com as aceitas. Registrar `repetida`.

### 8.4 Posição da resposta
As alternativas são embaralhadas pelo programa, com semente registrada, e a letra correta é atualizada. A letra original do modelo também é salva, para o relatório mostrar a distribuição de A a E.

## 9. Métricas

| Métrica | Como medir |
|---|---|
| `tempo_resposta_s` | `time.perf_counter()` ao redor da geração |
| `tempo_carga_s` | Carga do modelo, uma vez por execução |
| `ram_base_mb` | Memória do processo antes de carregar o modelo (`psutil`) |
| `ram_pico_mb` | Amostragem do RSS em uma thread, a cada 100 ms |
| `tokens_entrada`, `tokens_saida`, `tokens_por_s` | Campo `usage` da resposta e tempo medido |
| `json_puro`, `json_extraido`, `aceita` | Validação |

Para comparar execuções: fechar outros programas, manter o notebook na tomada e usar a mesma configuração. Rodar no Windows (PowerShell) mede o uso de memória sem a camada do WSL.

## 10. Formato dos registros

Uma linha de `tentativas.jsonl` (valores ilustrativos):

```json
{"execucao_id": "20261204-1600", "item_id": "EF05MA08-facil-0001", "tentativa": 1, "semente": 42, "versao_prompt": "system_v1", "prompt_sha256": "7d8593f0cdff815a5126f10db09b4037a67f497d3c660488a1236281e18a54aa", "modelo": "Qwen3.5-4B-Q4_K_M.gguf", "tempo_resposta_s": 0.0, "ram_pico_mb": 0.0, "tokens_saida": 0, "json_puro": false, "json_extraido": false, "aceita": false, "erro": "descrição do erro", "resposta_bruta": "..."}
```

Uma linha de `aceitas.jsonl`:

```json
{"item_id": "EF05MA08-facil-0001", "ano": 5, "habilidade": "EF05MA08", "dificuldade": "Fácil", "questao": {"enunciado": "Ana organizou 24 livros igualmente em 4 prateleiras. Quantos livros ficaram em cada prateleira?", "alternativas": {"A": "4", "B": "6", "C": "8", "D": "20", "E": "28"}, "resolucao_passo_a_passo": "Dividimos o total pelo número de prateleiras: 24 ÷ 4 = 6.", "resposta_correta": "B", "difficulty": "EASY"}, "letra_original": "D", "tentativas": 1, "dificuldade_conferida": true, "gabarito_conferido": true, "repetida": false}
```

Gravar cada linha assim que ficar pronta (UTF-8, `ensure_ascii=False`), para que uma interrupção não perca o trabalho. Ao retomar uma execução, pular os itens já concluídos.

## 11. Configuração

```yaml
modelo:
  caminho: modelos/Qwen3.5-4B-Q4_K_M.gguf
  n_ctx: 3072           # prompt (~400 tokens) + max_tokens (2048) + folga
  n_threads: 6          # comparar 4, 6 e 8 no teste do modelo (T02)
  n_gpu_layers: 0
geracao:
  temperatura: 0.7
  top_p: 0.8            # valor do projeto de treino
  max_tokens: 2048
  semente: 42
  tempo_limite_s: 600
  max_tentativas: 2
prompt:
  system: prompts/system_v1.txt
saida:
  pasta: saidas
```

Esses valores são pontos de partida e devem ser ajustados com os testes. O `tempo_limite_s` pode ser aplicado interrompendo a geração em modo *stream*.

## 12. Instalação (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
pip install pydantic pyyaml psutil huggingface_hub pytest
hf download unsloth/Qwen3.5-4B-GGUF --include "Qwen3.5-4B-Q4_K_M.gguf" --local-dir modelos
```

Depois de funcionar, fixar as versões em `requirements.txt`.

## 13. Uso (CLI a implementar com `argparse`)

```powershell
$env:PYTHONPATH = "src"
python -m gerador teste-rapido
python -m gerador gerar --ano 5 --habilidade EF05MA08 --dificuldade facil --quantidade 1
python -m gerador gerar --ano 9 --dificuldade todas --quantidade 1 --incluir-revisar
python -m gerador amostra
python -m gerador retomar --execucao <execucao_id>
python -m gerador relatorio --execucao <execucao_id>
python -m gerador exportar-revisao --execucao <execucao_id>
```

`--quantidade` vale para cada combinação de habilidade e dificuldade. Com as 71 habilidades e os 3 níveis, são 213 itens para cada unidade de quantidade (168 só com as habilidades `direta`).

## 14. Relatório

Por ano, habilidade e dificuldade: itens pedidos e aceitos; aceitação na 1ª e na 2ª tentativa; taxas de `json_puro` e `json_extraido`; tempo médio, mediano e máximo; pico de RAM; concordância de dificuldade e gabarito; repetidas; distribuição das letras originais.

## 15. Revisão humana

`exportar-revisao` gera um bloco de texto para colar no chat de validação. Critérios para cada questão:

1. A matemática e o gabarito estão corretos?
2. Existe uma única alternativa correta?
3. A questão atende à habilidade?
4. A linguagem é adequada ao ano e está em bom português?
5. A dificuldade corresponde ao pedido?
6. A questão é autocontida?

A revisão é feita **fora do projeto**, via chat: o código apenas gera os blocos em texto. Os pareceres não são registrados no código. O que o projeto mede é o formato do JSON, o tempo e a RAM. Uma questão pode ter JSON válido e ainda conter erro de conteúdo, como gabarito incorreto. Isso é o motivo da revisão externa.

## 16. Primeira amostra: 150 questões

| Unidade temática | 2º ano | 5º ano | 9º ano | Total de questões |
|---|---|---|---|---|
| Números | 10 | 10 | 10 | 30 |
| Álgebra | 10 | 10 | 10 | 30 |
| Geometria | 10 | 10 | 10 | 30 |
| Grandezas e medidas | 10 | 10 | 10 | 30 |
| Probabilidade e estatística | 10 | 10 | 10 | 30 |
| **Total** | **50** | **50** | **50** | **150** |

Regras de sorteio:

- Dentro de cada ano e unidade, sortear as habilidades `direta`, usando todas antes de repetir. Como todas as unidades têm menos de 10 habilidades `direta` (C7), cada grupo repete habilidades; isso é esperado e fica registrado no relatório.
- Distribuir as dificuldades em 50 Fáceis, 50 Moderadas e 50 Difíceis, alternando qual nível recebe 4 questões em cada grupo de 10.
- Embaralhar a ordem dos itens.
- Registrar a semente do sorteio, para repetir a mesma amostra.
- Manter o limite de 2 tentativas. Itens com duas falhas não são substituídos, então o total aceito pode ficar abaixo de 150.

Implementação do sorteio:

```python
import random
from collections import defaultdict

DIFICULDADES = ["Fácil", "Moderado", "Difícil"]
CODIGO_DIF = {"Fácil": "EASY", "Moderado": "MEDIUM", "Difícil": "HARD"}


def montar_plano(habilidades, semente, por_grupo):
    rng = random.Random(semente)
    grupos = defaultdict(list)
    for h in habilidades:
        if h["geracao_texto"] == "direta":
            grupos[(h["ano"], h["unidade_tematica"])].append(h)
    plano = []
    for g, chave in enumerate(sorted(grupos)):
        fila = []
        for i in range(por_grupo):
            if not fila:  # usa todas as habilidades antes de repetir
                fila = rng.sample(grupos[chave], len(grupos[chave]))
            hab = fila.pop()
            dif = DIFICULDADES[(i + g) % 3]
            plano.append({"item_id": f"{hab['codigo']}-{CODIGO_DIF[dif]}-g{g:02d}-{i:02d}",
                          "habilidade": hab, "dificuldade": dif})
    rng.shuffle(plano)
    return plano
```

Entrega para correção: questões aceitas em blocos de 25, com ano, unidade, habilidade, dificuldade, alternativas, gabarito e resolução, além do resumo de aceitação, tempo e RAM. Cada questão é marcada como `aprovada`, `ajustar` ou `reprovada` pelos critérios da seção 15.

Antes da amostra completa, fazer o teste rápido (seção 17) e o teste do modelo (tarefa T02). O arquivo `gerar_amostra.py`, entregue à parte, é um protótipo opcional dessa amostra, testado apenas com modelo simulado.

## 17. Teste rápido

Confirma que o fluxo inteiro funciona antes de gerar muitas questões: **3 questões do 5º ano**, uma Fácil, uma Moderada e uma Difícil, em habilidades `direta` diferentes.

No protótipo:

```powershell
python gerar_amostra.py --teste
```

Na CLI do projeto, o comando equivalente será `python -m gerador teste-rapido`.

| Verificação | Resultado esperado |
|---|---|
| Modelo | O arquivo é encontrado e carregado |
| Geração | As 3 questões são aceitas, cada uma em até 2 tentativas |
| Registro | `tentativas.jsonl` e `aceitas.jsonl` são gravados |
| Métricas | `resumo.json` mostra tempo e RAM |
| Revisão | `revisao_01.txt` traz as questões para correção |

O teste termina com `APROVADO` ou `REPROVADO` (código de saída 1). Cada execução cria uma pasta nova em `saidas/`, então ele sempre gera de novo. `APROVADO` indica que o fluxo e o formato funcionam; a qualidade das questões é avaliada na revisão.

```python
DIFICULDADES = ["Fácil", "Moderado", "Difícil"]
CODIGO_DIF = {"Fácil": "EASY", "Moderado": "MEDIUM", "Difícil": "HARD"}


import random


def montar_teste_rapido(habilidades, semente):
    """Três itens do 5º ano, um por dificuldade, em habilidades diferentes."""
    candidatas = [h for h in habilidades if h["ano"] == 5 and h["geracao_texto"] == "direta"]
    sorteadas = random.Random(semente).sample(candidatas, len(DIFICULDADES))
    return [{"item_id": f"{h['codigo']}-{CODIGO_DIF[d]}-teste", "habilidade": h, "dificuldade": d}
            for h, d in zip(sorteadas, DIFICULDADES)]
```

## 18. Etapas de implementação

O detalhamento e os critérios de conclusão estão em `tasks.md`.

| Fase | Tarefas | Entrega |
|---|---|---|
| A. Base | T01 a T03 | Ambiente, teste do modelo com o protótipo e carga das habilidades |
| B. Teste rápido | T04 a T10 | Comando `teste-rapido` funcionando no notebook |
| C. Geração completa | T11 a T13 | Conferências, geração, retomada e relatório |
| D. Amostra e revisão | T14 a T17 | 150 itens gerados, corrigidos e comparados com a meta |

Se o modelo base tiver dificuldade com português ou com o formato, as opções são ajustar o prompt, ativar a saída restrita por schema do llama.cpp (registrando isso, pois muda a métrica de JSON) ou avaliar uma versão refinada, trocando `modelo.caminho`. Mudanças de escopo passam antes pela especificação.

## 19. Testes
Usar `pytest` com um modelo simulado, para testar o fluxo sem carregar o GGUF: aceitação na 1ª e na 2ª tentativa, duas falhas seguidas, retomada, embaralhamento com gabarito preservado e cada conferência.

## 20. Execução dos testes com o modelo

- As execuções com o modelo GGUF são feitas **pelo usuário, no terminal**. O assistente de código não roda o modelo, nem em segundo plano, porque isso consome CPU e RAM da máquina e atrapalha as medições de tempo e RAM.
- O assistente prepara o código, verifica a sintaxe e indica o comando exato a rodar.
- Para o `llama-cpp-python`, usar a versão 0.2.90 no Windows: a 0.3.38 falhou ao iniciar o backend (`0xc000001d`) neste notebook.
