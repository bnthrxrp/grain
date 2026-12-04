# data-modeling

Skill de agente para **desenhar, revisar e corrigir modelos de dados analíticos**: grain, fatos e dimensões, pontes muitos-para-muitos, snapshots, SCD, camadas dbt, catálogo de métricas, testes de qualidade e estrutura de modelo semântico do Power BI.

| | |
|---|---|
| Versão | 2.0.0 (ver `CHANGELOG.md`) |
| Responsável | analytics-engineering |
| Idioma das instruções | Inglês (responde no idioma do usuário) |
| Modelos testados | Claude Haiku (mínimo suportado) e superiores |
| Skills relacionadas | `powerbi-dax` (DAX), `power-query-m` (M), `data-viz` (gráficos), `iqvia-pharma-data` (semântica pharma) |

## O que faz

- Classifica o pedido em um de 4 modos — **A** resposta rápida, **B** componente, **C** desenho completo, **D** revisão/diagnóstico — e ajusta o tamanho da resposta ao modo.
- Declara o grain antes de qualquer métrica, rotula premissas e nunca inventa colunas, volumes ou resultados de profiling.
- Entrega artefatos implementáveis: tabelas, SQL, YAML dbt, testes com severidade, checklist de implementação; opcionalmente uma especificação YAML validável (`assets/model_spec.schema.json`).

## O que não faz

DAX de produção, código M, escolha de gráficos, modelagem transacional (OLTP), ensaios teóricos.

## Estrutura

```
SKILL.md                    instruções carregadas pelo agente (núcleo, ~2k palavras)
references/                 carregadas sob demanda (progressive disclosure)
  decision-rules.md         escolha de padrão, SCD, pontes, snapshots, metas vs realizado
  metrics.md                aditividade, razões, semi-aditivas, janelas de tempo
  sql-and-pipelines.md      camadas, dbt atual, incremental, validação, source-to-target
  quality-and-naming.md     biblioteca de testes, YAML dbt, severidade, nomes, PII
  output-templates.md       cabeçalhos exatos, ERD em texto, relatório de revisão
  playbooks.md              refatorar SQL, colunas brutas, sintomas Power BI, dbt, revisão
assets/                     arquivos para o usuário levar ao projeto
  model_spec.schema.json    schema da especificação legível por máquina
  dq_tests_template.sql     testes SQL ANSI (0 linhas = passou)
  dbt_model_template.yml    documentação + testes + contrato dbt
  metric_catalog_template.csv
examples/                   entradas e saídas de referência (golden outputs)
tests/                      lint estrutural, evals de gatilho e de comportamento, resultados
docs/review-v2.md           análise crítica da v1 e justificativa das mudanças
```

`examples/`, `tests/` e `docs/` não são carregados pelo agente em uso normal; são para mantenedores.

## Instalação

Copie a pasta inteira para o diretório de skills do ambiente:

```bash
git clone https://github.com/bnthrxrp/data-modelling.git ~/.claude/skills/data-modeling
```

A pasta de destino **precisa** se chamar `data-modeling` (o nome da skill no `SKILL.md`), não `data-modelling` (o nome do repositório): o agente identifica a skill pelo nome e `tests/validate_skill.py` falha se pasta e nome divergirem.

Em plugins/marketplace corporativo, inclua a pasta sob `skills/` do plugin. O nome da pasta deve continuar `data-modeling` (o validador confere).

## Uso

A skill é ativada pela descrição (ex.: "qual o grain desta tabela", "meus totais dobram no join", "desenha um star schema para…"). Exemplos completos em `examples/`.

## Manutenção

1. Toda mudança começa por um caso em `tests/evals.json` que falha na versão atual.
2. Rode `python3 tests/validate_skill.py` e os evals (ver `tests/README.md`).
3. Atualize `CHANGELOG.md` (SemVer: MAJOR = muda contrato de saída ou modos; MINOR = nova regra/referência; PATCH = correção de texto).
4. Revise `metadata.last_reviewed` no SKILL.md a cada 6 meses, verificando sintaxe de dbt/Power BI citada.
