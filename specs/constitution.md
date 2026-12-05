# Constituição do projeto: Gerador de Questões BNCC

Princípios que valem para a especificação, o plano, as tarefas e o código.

1. **A especificação vem primeiro.** Mudança de comportamento é registrada em `spec.md` antes de ir para o código.
2. **Qualidade antes de velocidade.** Cada etapa é validada antes da seguinte.
3. **Execução local.** O sistema funciona em um notebook com 8 GB de RAM, sem GPU.
4. **Reprodutibilidade.** Modelo, versão do prompt, parâmetros e sementes ficam registrados.
5. **Nada se perde.** Toda tentativa é registrada, e cada registro é gravado assim que fica pronto.
6. **Formato correto é diferente de questão correta.** A aceitação automática confere o formato; a qualidade é confirmada por revisão.
7. **Conferências informam, sem reprovar.** Dificuldade, gabarito e repetição são apenas registrados.
8. **Simplicidade.** Linha de comando e arquivos JSONL, sem API.
9. **Testável sem o modelo.** O fluxo é testado com um modelo simulado.
10. **O modelo é rodado pelo usuário.** As execuções com o GGUF são feitas no terminal do usuário, nunca em segundo plano pelo assistente, porque consomem CPU e RAM da máquina e atrapalham as medições de tempo e RAM. O assistente prepara o código, verifica e indica o comando.
