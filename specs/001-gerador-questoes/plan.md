# Plano técnico 001: Gerador de Questões BNCC

**Status:** rascunho, aguardando validação. Base: `spec.md` aprovada.

## 1. Tecnologias

| Necessidade | Escolha | Motivo |
|---|---|---|
| Linguagem | Python 3.11 ou 3.12 | Há pacotes prontos para Windows |
| Modelo | OpenMath-Nemotron-1.5B GGUF Q4_K_M | Definido na especificação |
| Inferência | `llama-cpp-python` (CPU) | Roda no próprio processo, o que facilita medir a RAM |
| Validação | Pydantic | Schema estrito |
| Métricas | `psutil` e `time.perf_counter` | RAM e tempo |
| Configuração | YAML (`pyyaml`) | Troca de modelo sem mexer no código |
| CLI | `argparse` | Sem dependência extra |
| Armazenamento | JSONL | Gravação linha a linha |
| Testes | `pytest` com modelo simulado | Rápido e sem o GGUF |

## 2. Módulos

| Módulo | Recebe | Entrega | Requisitos |
|---|---|---|---|
| `dados` | `habilidades.json` | Habilidades filtradas | RF01, RF02 |
| `planejador` | Filtros, quantidade, semente | Lista de itens com ID fixo; teste rápido e amostra | RF03, RF16, RF17 |
| `prompt` | Item | Mensagens `system` e `user` | RF03, RNF03 |
| `modelo` | Mensagens e parâmetros | Texto, tokens e erro | RF05, RNF02 |
| `schemas` e `validacao` | Texto | Questão válida ou motivo da falha | RF04 |
| `pipeline` | Lista de itens | Até 2 tentativas por item e retomada | RF05, RF06, RF09 |
| `metricas` | Chamada ao modelo | Tempo e pico de RAM | RF08 |
| `conferencias` | Questão aceita | Dificuldade, gabarito, repetição e embaralhamento | RF10 a RF13 |
| `armazenamento` | Registros | Arquivos JSONL em UTF-8 | RF07, RNF04 |
| `relatorio` | JSONL | `relatorio.md` e `resumo.json` | RF14 |
| `revisao` | Questões aceitas e pareceres | Blocos de 25 e `revisoes.jsonl` | RF15 |
| `__main__` | Comandos | Execução dos fluxos | RNF01 |

A estrutura de pastas é a do README (seção 3), com o acréscimo de `planejador.py` e `revisao.py` em `src/gerador/`.

## 3. Fluxo de um item
1. O planejador cria o item com ID estável.
2. O pipeline verifica se ele já foi concluído.
3. O modelo gera, enquanto tempo e RAM são medidos.
4. A resposta é validada e a tentativa é gravada.
5. Em caso de falha, há uma segunda tentativa com outra semente.
6. A questão aceita passa pelas conferências, é embaralhada e gravada.

## 4. Dados gravados

Cada execução tem sua pasta em `saidas/<execucao_id>/`:

| Arquivo | Conteúdo |
|---|---|
| `plano.json` | Itens e semente da execução |
| `config_usada.yaml` | Configuração aplicada |
| `tentativas.jsonl` | Uma linha por tentativa |
| `aceitas.jsonl` | Uma linha por questão aceita |
| `revisoes.jsonl` | Uma linha por parecer; vale o mais recente de cada item |
| `revisao_NN.txt` | Blocos de 25 questões |
| `resumo.json`, `relatorio.md` | Consolidação |

Os campos de tentativas e questões são os do README (seção 10). Os pareceres ficam em arquivo próprio, para `aceitas.jsonl` não precisar ser reescrito.

## 5. Comandos

| Comando | Função |
|---|---|
| `teste-rapido` | 3 questões do 5º ano |
| `gerar` | Geração por filtros e quantidade; `--incluir-revisar` |
| `amostra` | Os 150 itens |
| `retomar` | Continua uma execução |
| `relatorio` | Consolida uma execução |
| `exportar-revisao` | Gera os blocos para correção |
| `registrar-revisao` | Grava parecer e observação |

## 6. Estratégia de testes

| Nível | O que cobre |
|---|---|
| Unidade | Dados, planejador, schema, extração de JSON, conferências |
| Fluxo (modelo simulado) | Aceitação na 1ª e na 2ª tentativa, falha dupla, retomada |
| Uso real | Teste rápido no notebook, depois a amostra |

Cada cenário da seção 6 da especificação vira um teste automatizado.

## 7. Conferência com a constituição

| Princípio | Como o plano atende |
|---|---|
| Execução local | Inferência no próprio notebook |
| Reprodutibilidade | Plano, configuração, prompt e sementes gravados |
| Nada se perde | JSONL gravado a cada tentativa |
| Conferências informam | Nenhuma delas altera a aceitação |
| Simplicidade | Só CLI e arquivos |
| Testável sem o modelo | Módulo `modelo` substituível por um simulado |

## 8. Riscos

| Risco | Tratamento |
|---|---|
| Português fraco no modelo base | Teste rápido cedo; ajustar o prompt e, depois, avaliar o refinado |
| Resposta longa, sem JSON | Registrar a resposta bruta; ajustar `max_tokens` e prompt |
| Geração lenta na CPU | Medir no teste rápido; retomada de execuções |
| RAM insuficiente | Fechar outros programas; reduzir `n_ctx` |
| Conferência de dificuldade imprecisa | Calibrar com a revisão humana |
