# Changelog — data-modeling

Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) · Versionamento: [SemVer](https://semver.org/lang/pt-BR/).
MAJOR = muda modos, contrato de saída ou regras invioláveis · MINOR = nova regra, referência ou asset · PATCH = correção de texto/exemplo.

## [2.0.0] — 2026-12-04

### Quebras de compatibilidade
- **Saída obrigatória de 11 seções substituída por 4 modos** (A rápido, B componente, C completo, D revisão). Perguntas simples deixam de receber um documento completo.
- **Regras invioláveis H1–H8** com hierarquia explícita (regras > restrições do usuário > regras de decisão > padrões de saída).
- **Rotulagem obrigatória** de cada informação como *given / inferred / assumed / proposed*; proibição de inventar colunas, volumes ou resultados de profiling.
- `special-cases.md` renomeado para `playbooks.md`; `output-templates.md` reescrito do zero.

### Adicionado
- Regra única de "perguntar ou assumir" (no máximo 3 perguntas, cada uma com resposta padrão).
- Fallback de hand-off: esboço de ≤ 15 linhas rotulado quando a skill especialista não existe (antes: recusa implícita).
- Padrões novos em `decision-rules.md`: metas/orçamento em grain diferente, membro desconhecido, dimensões degeneradas e junk, multimoeda.
- `metrics.md`: coluna *Driving date*, janelas móveis/acumuladas, medida semi-aditiva DAX correta e alerta sobre `LASTNONBLANK`.
- Tabela de tratamento de erros e casos extremos; checklist de qualidade autoaplicável.
- `assets/`: `model_spec.schema.json` (JSON Schema 2020-12), `dq_tests_template.sql`, `dbt_model_template.yml`, `metric_catalog_template.csv`.
- `examples/` (4 casos dourados), `tests/` (lint estrutural, 10 evals de comportamento, 20 evals de gatilho).

### Alterado
- dbt atualizado: `data_tests:` (1.8+), unit tests, contratos de modelo, snapshots em YAML e `microbatch` (1.9), Semantic Layer.
- Snapshot periódico vs fato agregado agora distinguidos (estado vs fluxo); OBT reposicionado como camada de consumo sobre o star.
- Testes SQL corrigidos: chave substituta não resolvida (`= -1`), `HAVING` sem alias, continuidade de snapshot respeitando vigência.
- Engines com `MERGE` atualizadas (PostgreSQL ≥ 15); casts ANSI.
- Exemplos com nomes neutros (sem empresas, pessoas ou sistemas reais).

### Corrigido durante o ciclo de testes
- Após a avaliação independente: regra "meta em BLANK abaixo do grain" e SQL de reconciliação de atingimento; cabeçalhos traduzidos para o idioma do usuário.

### Removido
- Instruções duplicadas entre SKILL.md e referências; seções obrigatórias "preenchidas para parecer completas".
- Convenção de nomes `_pct`/`_rate` para colunas de fato e teste de "colunas de razão derivadas": incentivavam armazenar razões, contradizendo a própria regra de aditividade.
- `references/testing-history.md` (histórico de testes da v1 dentro do payload carregado pelo agente; agora resultados ficam em `tests/results/`).
- Recomendação de `LASTDATE` para medidas semi-aditivas (retorna o último dia do calendário, não o último dia com dado).

## [1.x] — legado
Versão original desenvolvida para modelos anteriores. Não mantida; ver `docs/review-v2.md` para a análise crítica.
