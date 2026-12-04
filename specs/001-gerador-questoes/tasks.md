# Tarefas 001: Gerador de Questões BNCC

Base: `spec.md` e `plan.md` aprovados. Executar em ordem, uma por vez. Uma tarefa só é marcada quando o critério de conclusão for atendido.

## Fase A: base
- [ ] **T01** Criar a estrutura de pastas, o ambiente virtual, `requirements.txt`, `config.yaml` e `.gitignore` (modelos e saídas). *Pronta quando:* as dependências instalam e `pytest` executa.
- [ ] **T02** Baixar o modelo e rodar `python gerar_amostra.py --teste` com o protótipo (9 questões). *Pronta quando:* tempo e RAM foram medidos e as questões revisadas. Depende de T01.
- [ ] **T03** Implementar `dados.py` com testes (RF01, RF02). *Pronta quando:* carrega 71 habilidades e filtra as `direta`.

## Fase B: teste rápido (US1)
- [ ] **T04** Implementar `schemas.py` e `validacao.py` (RF04). *Pronta quando:* testes cobrem JSON puro, extraído, inválido e fora do schema.
- [ ] **T05** Implementar `prompt.py` e `prompts/system_v1.txt` (RF03, RNF03). *Pronta quando:* a mensagem segue o formato do dataset.
- [ ] **T06** Implementar `planejador.py` com o plano do teste rápido (RF16). *Pronta quando:* gera 3 itens do 5º ano, um por dificuldade, em habilidades diferentes.
- [ ] **T07** Implementar `modelo.py` e o modelo simulado dos testes (RNF02). *Pronta quando:* o modelo é trocado apenas pela configuração.
- [ ] **T08** Implementar `metricas.py` e `armazenamento.py` (RF07, RF08, RNF04). *Pronta quando:* cada tentativa é gravada em UTF-8 com todas as métricas.
- [ ] **T09** Implementar `pipeline.py` com duas tentativas (RF05, RF06). *Pronta quando:* passam os testes de segunda tentativa e falha dupla.
- [ ] **T10** Implementar o comando `teste-rapido` (RF16, RNF01). *Pronta quando:* informa `APROVADO` ou `REPROVADO` no notebook.

## Fase C: geração completa (US2 e US3)
- [ ] **T11** Implementar `conferencias.py` (RF10 a RF13). *Pronta quando:* divergências são registradas sem reprovar e o embaralhamento preserva o gabarito.
- [ ] **T12** Implementar `gerar` e `retomar` (RF03, RF09). *Pronta quando:* uma execução interrompida continua sem repetir itens concluídos.
- [ ] **T13** Implementar `relatorio.py` e o comando `relatorio` (RF14). *Pronta quando:* produz `resumo.json` e `relatorio.md`.

## Fase D: amostra e revisão (US4 e US5)
- [ ] **T14** Implementar `revisao.py`, `exportar-revisao` e `registrar-revisao` (RF15). *Pronta quando:* exporta blocos de 25 e grava pareceres em `revisoes.jsonl`.
- [ ] **T15** Implementar o plano e o comando `amostra` (RF17). *Pronta quando:* o teste confirma 150 itens, 10 por ano e unidade e 50 por dificuldade.
- [ ] **T16** Rodar a amostra no notebook e exportar para correção. *Pronta quando:* os blocos e o resumo foram enviados.
- [ ] **T17** Registrar a correção, calcular a taxa de aprovação e ajustar prompt ou critérios. *Pronta quando:* a taxa foi comparada com a meta (referência inicial de 70%).
