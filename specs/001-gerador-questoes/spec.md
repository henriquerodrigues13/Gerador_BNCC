# Especificação 001: Gerador de Questões de Matemática BNCC

**Status:** aprovada em 04/12/2026

## 1. Objetivo
Gerar, com um modelo pequeno executado localmente, questões de múltipla escolha de Matemática para o 2º, 5º e 9º ano, alinhadas às habilidades da BNCC, e medir o desempenho do modelo.

## 2. Escopo
**Inclui:** geração por linha de comando, validação do formato, métricas, registro, conferências, relatório, exportação para revisão, teste rápido e amostra de 150 questões.

**Fica fora:** API, tela web, outras disciplinas, questões com figuras e refinamento do modelo.

## 3. Histórias de usuário

| ID | Como usuário do gerador, quero | Para | Prioridade |
|---|---|---|---|
| US1 | rodar um teste rápido | ter certeza de que tudo funciona | P1 |
| US2 | gerar questões por ano, habilidade e dificuldade | obter o material que preciso | P1 |
| US3 | ver RAM, tempo de resposta e JSON aceito | avaliar o modelo | P1 |
| US4 | gerar a amostra de 150 questões | ter base para correção | P2 |
| US5 | exportar as questões e registrar a revisão | validar a qualidade | P2 |

## 4. Requisitos funcionais

### Dados e geração
- **RF01** O sistema deve carregar as 71 habilidades (23 do 2º ano, 25 do 5º e 23 do 9º).
- **RF02** Por padrão, o sistema deve usar apenas as habilidades marcadas como `direta`; quando o usuário pedir, deve incluir as marcadas como `revisar`.
- **RF03** Quando o usuário informar ano, habilidade, dificuldade e quantidade, o sistema deve gerar uma questão por chamada ao modelo.
- **RF04** Cada questão deve ter enunciado, 5 alternativas distintas (A a E), resolução passo a passo, resposta correta e dificuldade (`EASY`, `MEDIUM` ou `HARD`), em JSON.

### Tentativas
- **RF05** Se a geração der erro, estourar o tempo ou não respeitar o formato, o sistema deve fazer uma segunda tentativa com outra semente.
- **RF06** Se as duas tentativas falharem, o sistema deve registrar a falha e seguir para a próxima geração.

### Registro e métricas
- **RF07** O sistema deve registrar em JSONL todas as tentativas, com a resposta bruta, e todas as questões aceitas.
- **RF08** Para cada tentativa, o sistema deve registrar tempo de resposta, pico de RAM, tokens gerados, JSON puro, JSON extraído e aceitação.
- **RF09** Quando uma execução interrompida for retomada, o sistema deve continuar sem repetir os itens concluídos.

### Conferências
- **RF10** O sistema deve registrar se a dificuldade estimada pela resolução corresponde à pedida.
- **RF11** O sistema deve registrar se o gabarito confere com as contas, quando for possível calcular.
- **RF12** O sistema deve registrar enunciados repetidos.
- **RF13** O sistema deve embaralhar as alternativas, preservar o gabarito e guardar a letra original.

### Saídas
- **RF14** O sistema deve gerar um relatório com aceitação, tempos, RAM, conferências e distribuição das letras.
- **RF15** O sistema deve exportar as questões aceitas em blocos de 25, em texto, para revisão feita fora do projeto (ver C6).

### Testes de uso
- **RF16** O teste rápido deve gerar 3 questões do 5º ano (Fácil, Moderado e Difícil), em habilidades diferentes, sempre em uma execução nova, e informar `APROVADO` ou `REPROVADO`.
- **RF17** A amostra deve ter 10 itens por unidade temática em cada ano (150), com 50 por dificuldade, habilidades sorteadas e semente registrada.

## 5. Requisitos não funcionais
- **RNF01** Rodar localmente no Windows, com 8 GB de RAM e sem GPU.
- **RNF02** Usar o Qwen3.5-4B em GGUF Q4_K_M (`unsloth/Qwen3.5-4B-GGUF`), com troca de modelo por configuração.
- **RNF03** Gerar enunciados, alternativas e resoluções em português do Brasil.
- **RNF04** Gravar os arquivos em UTF-8.

## 6. Critérios de aceitação

| Cenário | Dado | Quando | Então |
|---|---|---|---|
| Teste rápido | o modelo está na pasta | o teste é executado | 3 questões aceitas resultam em `APROVADO` |
| Segunda tentativa | a 1ª resposta está fora do formato | a 2ª está correta | a questão é aceita com 2 tentativas |
| Falha dupla | as 2 respostas estão fora do formato | o item termina | a falha é registrada e o próximo item começa |
| Retomada | uma execução foi interrompida | ela é executada de novo | só os itens pendentes são gerados |
| Dificuldade divergente | a questão tem formato correto | a estimativa difere do pedido | ela é aceita e a divergência é registrada |
| Amostra | as habilidades estão carregadas | o plano é montado | há 150 itens, 10 por ano e unidade |

## 7. Decisões confirmadas

| ID | Tema | Decisão |
|---|---|---|
| C1 | 15 habilidades `revisar` | Ficam fora da geração padrão na primeira versão |
| C2 | Taxa mínima de aprovação na revisão | Definir depois do teste rápido, com 70% como referência inicial |
| C3 | Modelo da primeira versão | Qwen3.5-4B (`unsloth/Qwen3.5-4B-GGUF`), Q4_K_M. Substitui o OpenMath-Nemotron-1.5B, que no teste rápido entrou em loop e não gerou JSON válido |
| C4 | `gerar_amostra.py` | Protótipo; o projeto é implementado a partir das tarefas |
| C5 | Limite de tokens por geração | 2048 (antes 1024). Com 1024, o modelo estourava o limite em respostas longas e sem fechar o JSON. Registrado em cada tentativa |
| C6 | Revisão das questões | Feita fora do projeto, via chat. O código só exporta os blocos de 25 em texto. Não há registro de pareceres no código. O que o projeto mede é o formato do JSON, o tempo e a RAM; a qualidade das questões é avaliada na revisão externa |
| C7 | Repetição de habilidades na amostra | Mantida. Todas as 15 unidades (ano × unidade temática) têm menos de 10 habilidades `direta`, então cada grupo de 10 questões repete habilidades. A regra "usar todas antes de repetir" é cumprida. A avaliação da variedade fica para a revisão e a T17 |
| C8 | Prompt e parâmetros de inferência | Alinhados ao projeto de treino (`PADROES_PROMPT_E_CONFIG_para_BNCC`). O system prompt é idêntico ao dele (SHA-256 fixado em teste) e o hash é gravado em cada tentativa. `top_p` 0,8, como no treino. `n_ctx` 3072 (prompt de ~400 tokens + 2048 de saída + folga). Não adotados: `max_tokens` 512 do treino, porque 2 das 5 saídas medidas do Qwen3.5 passaram de 512 tokens (916 e 1532); e a gramática GBNF, porque tornaria o JSON sempre válido e invalidaria as medidas de JSON puro e extraído (RF08). `repeat_penalty` 1,1 mantido por decisão anterior; o treino não usa, a decidir após medir. O modelo base Qwen3.5 não foi treinado com este prompt, então os valores são pontos de partida |
