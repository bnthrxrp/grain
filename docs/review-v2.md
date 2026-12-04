# Revisão crítica — data-modeling v1 → v2

## 1. Análise da versão 1

### Pontos fortes
- **Grain primeiro** como princípio fundador, com frase de declaração (`one row = …`): é a regra que mais evita totais errados, e estava correta.
- **Viés para ação** ("não abra com cinco perguntas; assuma e rotule"), que é o comportamento certo para modelagem.
- Fronteiras de escopo explícitas (DAX → `powerbi-dax`, M → `power-query-m`, gráficos → `data-viz`).
- Referências ricas: padrões Kimball, aditividade de métricas, testes SQL, sintomas do Power BI.
- Houve teste com subagentes (`testing-history.md`), o que é raro e valioso.

### Fragilidades
| # | Problema | Evidência na v1 | Consequência |
|---|---|---|---|
| F1 | Contrato de 10 seções aplicado a "toda resposta substancial"; critério de "pedido estreito" vago | `SKILL.md` §Output contract | Pergunta de uma linha ("qual o grain?") recebeu 411 palavras no baseline; DM2 recebeu 1.526. Custo de tokens e leitura sem ganho. |
| F2 | Nenhuma hierarquia entre regras, pedido do usuário e formato | — | Comportamento inconsistente quando o usuário pede algo que viola um princípio (ex.: tabela larga no Power BI). |
| F3 | Nenhuma regra contra invenção | — | Risco de "resultados de profiling", volumes e colunas inventados apresentados como fato. |
| F4 | Recusa implícita de DAX sem fallback | §Scope boundaries | Para estoque semi-aditivo, a resposta correta *precisa* de uma medida; sem a skill especialista o usuário ficava sem nada. |
| F5 | Recomendação técnica incorreta: `LASTDATE` / `LASTNONBLANK('Date'[Date], 1)` para saldo | `metrics.md:41-47`, `special-cases.md:102` | `LASTDATE` retorna o último dia do calendário (vazio se ainda não há carga); `LASTNONBLANK(…, 1)` com constante não testa a existência de dado. Ambos produzem saldo em branco ou errado no fim do período. |
| F6 | Contradição interna sobre razões | `metrics.md:75` proíbe razão armazenada; `quality-and-naming.md:32` define convenção `margin_pct` para colunas e um teste para "colunas de razão derivadas" | O agente recebe sinais opostos; razões acabam armazenadas e somadas. |
| F7 | Sintaxe dbt desatualizada | `tests:` (dbt < 1.8), snapshots só em SQL, sem unit tests, contratos ou microbatch | Código gerado já nasce com avisos de deprecação. |
| F8 | Lacunas de padrões | sem metas em grain diferente, membro desconhecido, multimoeda, PII | Casos comuns (meta mensal × venda diária) eram resolvidos por improviso. |
| F9 | Payload poluído | `testing-history.md` (1.308 palavras, em português, dentro de `references/`); exemplo de catálogo com métricas de outro domínio (sell-in/sell-out) | Tokens desperdiçados e vazamento de domínio para usuários de outras áreas. |
| F10 | Snapshot periódico e fato agregado tratados como a mesma coisa | `decision-rules.md` | Estoque (estado) e vendas mensais (fluxo) recebem a mesma regra de agregação, o que está errado para um dos dois. |

### Riscos operacionais
- **Números errados em produção** (F5, F6, F10): o risco mais grave, porque a resposta parece correta.
- **Custo e latência** (F1): em escala corporativa, respostas 3–5× mais longas que o necessário.
- **Alucinação de evidência** (F3): profiling inventado é difícil de detectar por quem pediu.
- **Dívida técnica** (F7): templates dbt antigos se espalham por muitos projetos.

### Oportunidades
Modos de resposta proporcionais ao pedido; regras invioláveis com prioridade; artefatos legíveis por máquina (schema); assets copiáveis; suíte de testes versionada.

## 2. Desenho da v2 e justificativa

| Mudança | Por quê | Fragilidade resolvida |
|---|---|---|
| **4 modos** (A rápido ≤ 300 palavras, B componente, C completo, D revisão) com regra de desempate "use o menor e ofereça o maior" | Tamanho da resposta passa a ser decisão explícita, não interpretação de "substancial" | F1 |
| **Prioridade de regras** (regras invioláveis > restrições do usuário > regras de decisão > formato) e tabela "usuário insiste" | Determinismo em conflitos; o agente explica a consequência uma vez e ajuda com mitigação | F2 |
| **H1–H8**, incluindo rótulos *given/inferred/assumed/proposed* e "SQL não executado é rotulado" | Torna a origem de cada afirmação auditável | F3 |
| **Fallback de hand-off** (≤ 15 linhas, "Unreviewed sketch") | Nunca deixar o usuário sem o artefato necessário; manter fronteira de responsabilidade | F4 |
| Medida semi-aditiva com `MAX(snapshot_date)` no contexto do fato e alerta sobre `LASTDATE`/`LASTNONBLANK` | Correção técnica | F5 |
| Regra H4 única, convenção `_pct` restrita a medidas/views | Elimina a contradição | F6 |
| dbt atual (`data_tests`, unit tests, contratos, snapshots YAML, microbatch) | Código sem deprecação | F7 |
| Padrões novos e tabela de decisão ampliada | Cobre os casos que mais aparecem em BI corporativo | F8 |
| Histórico de testes movido para `tests/results/`; exemplos com nomes neutros | Payload mínimo e genérico | F9 |
| Distinção estado × fluxo com regra de agregação por tipo de fato | Correção conceitual | F10 |
| `assets/model_spec.schema.json` | Especificação validável por máquina para pipelines e revisões automatizadas | Oportunidade |
| Seções no SKILL.md na ordem pedida (Objetivo, Escopo, Prioridade, Regras, Modos, Fluxo, Contrato, Qualidade, Erros, Exemplo, Referências) | Manutenção previsível; mesma espinha dorsal nas 3 skills | — |

### Decisões deliberadas
- **SKILL.md em inglês**: conteúdo técnico genérico, nomes de objetos em inglês e melhor aderência entre modelos; a skill responde no idioma do usuário.
- **SKILL.md com ~2.000 palavras**: acima do ideal para skills de disciplina, mas esta é de referência técnica; tudo que não é regra ou decisão está em `references/` (progressive disclosure).
- **Não foi mantida compatibilidade** com o formato de saída da v1, por pedido explícito.

## 3. Evidência de testes
Ver `tests/results/2026-12-baseline-vs-v2.md`.
