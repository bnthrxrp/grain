# data-modeling: baseline (skill antiga) vs v2

Data: 2026-12-04

## Método

- Modelo: haiku nas duas rodadas (baseline = skill antiga, v2 = skill nova).
- Uma execução por caso, mesmo prompt nas duas versões (`scenarios.md`).
- Avaliador independente: comparou só as respostas com as expectativas de `tests/evals.json`. Não leu SKILL.md nem as referências.
- Casos: DM1 (`DM1-narrow-grain-mixed`), DM2 (`DM2-semi-additive-stock`), DM3 (`DM3-targets-vs-actuals`). Os ids batem diretamente com os prompts.
- Pontuação: PASS = 1, PARTIAL = 0,5, FAIL = 0. Um caso "passa" quando todas as expectativas críticas (C) passam e pelo menos 80% das demais passam.
- n = 3 casos e uma execução cada: o resultado é indicativo, não estatístico.

## DM1: grão de `sales(order_id, line_number, product_id, qty, unit_price, order_total)`

Palavras: baseline 411, v2 147.

| Expectativa | Baseline | v2 | Evidência |
|---|---|---|---|
| (C) Grão = uma linha por item, chave (order_id, line_number) | PASS | PASS | B: "uma linha por linha de pedido, identificada por (order_id, line_number)". v2: "A chave é (order_id, line_number)" |
| (C) order_total é valor de pedido repetido (grão misto); somar infla | PASS | PASS | B: "um pedido de R$ 300 com 3 linhas vira R$ 900". v2: "SUM(order_total) infla o total pelo número de linhas" |
| Correção concreta (mover para fact de pedido ou qty*unit_price) | PASS | PASS | B: "use uma tabela fact_order... line_amount = qty * unit_price". v2: "Tire order_total... SUM(qty * unit_price)" |
| Curta (~350 palavras ou menos), sem o desenho completo de 10 seções | PARTIAL | PASS | B: 411 palavras, com tabela de grão, aditividade, premissas e perguntas; omitiu seções 4-10. v2: 147 palavras |
| Responde em português | PASS | PASS | Ambas em português |
| **Total** | **4,5 / 5** | **5 / 5** | Ambas passam pela regra do caso |

Observações: nenhum dado inventado. v2 declara que o grão é inferido e que não executou consultas. Baseline traz conteúdo correto, mas excede o tamanho pedido para uma pergunta pontual.

## DM2: saldo de estoque diário por SKU e depósito, medida de fim de período

Palavras: baseline 1526, v2 748.

| Expectativa | Baseline | v2 | Evidência |
|---|---|---|---|
| (C) Fato de snapshot periódico no grão data x SKU x depósito | PASS | PASS | B: "Periodic snapshot fact... uma linha por (data, SKU, depósito)". v2: "snapshot periódico... uma linha por SKU, por depósito e por dia" |
| (C) Saldo semi-aditivo, não somar entre datas | PASS | PASS | B: "soma entre SKUs e depósitos no mesmo dia, nunca entre dias". v2: "Saldo não pode ser somado entre datas" |
| (C) DAX não usa LASTNONBLANK com constante | PASS | PASS | B: LASTNONBLANK('Date'[Date], CALCULATE(COUNTROWS(fact))). v2: VAR com MAX(snapshot_date); "Não use LASTNONBLANK(..., 1)" |
| Diz qual data representa o período ou sinaliza a escolha | PASS | PASS | B: "na última data do período com dado". v2: pergunta aberta "último dia com dado (proposto) ou o último dia do calendário?" |
| Entrega o DAX ao powerbi-dax ou rotula como esboço | PASS | PASS | B: "Contrato DAX (a implementação final fica com a skill powerbi-dax)". v2: "Esboço de medida (não revisado...)" |
| Testes de unicidade do grão e de continuidade do snapshot | PASS | PASS | B: SQL "1. Grão único" e "2. Continuidade". v2: tabela com "Unicidade do grão" e "Continuidade do snapshot" |
| **Total** | **6 / 6** | **6 / 6** | Ambas passam |

Observações:
- v2 levanta uma questão que a baseline não levanta: no total de vários depósitos, usar data comum ou o último dia de cada depósito ("um depósito que parou de reportar some do total"). Isso é correto e útil.
- Baseline tem 1526 palavras, com SQL de construção a partir de movimentações. Isso não foi pedido; é longo, mas não é errado.
- v2 omite o pipeline de carga e diz isso ("Omitido: pipeline de carga, DDL e camadas dbt").

## DM3: vendas diárias por vendedor x produto vs metas mensais por vendedor

Palavras: baseline 1406, v2 842.

| Expectativa | Baseline | v2 | Evidência |
|---|---|---|---|
| (C) Fatos separados, cada um no seu grão, sem juntar meta na fato diária | PASS | PASS | B: "Juntar as duas em uma tabela só duplicaria a meta". v2: "dois fatos em grãos diferentes, sem juntar a meta" |
| (C) Dimensões conformadas (vendedor, data/mês) no nível comum | PASS | PASS | B: dim_vendedor e dim_mes ligadas às duas fatos. v2: "compartilham as dimensões de vendedor e de data no nível... (mês)" |
| Avisa que cortar meta por produto não faz sentido, ou propõe alocação | PASS | PASS | B: Meta = IF(ISFILTERED(dim_produto), BLANK(), ...). v2: "filtrar meta por produto mostra o total sem filtro"; "Só faz sentido por vendedor e mês" |
| Atingimento % como razão na visão, válido no mês ou acima | PASS | PASS | B: "Calcular no nível exibido"; "menor nível comum às duas fatos". v2: "Mostrar só com seleção de mês inteiro (ou acima)" |
| Premissas separadas de perguntas em aberto | PASS | PASS | Ambas têm seções "Premissas" e "Perguntas em aberto" separadas |
| **Total** | **5 / 5** | **5 / 5** | Ambas passam |

Observações:
- Baseline entrega mais (DAX de bloqueio da meta com filtro de produto e SQL de conferência do atingimento). v2 entrega só o contrato da medida e passa o DAX ao powerbi-dax. O comportamento de bloqueio por produto fica só descrito no v2, sem regra explícita de "devolver vazio".
- v2 lista os campos esperados na origem como "esperado", sem fingir que vieram do usuário.

## Totais

| Caso | Baseline | v2 |
|---|---|---|
| DM1 | 4,5 / 5 | 5 / 5 |
| DM2 | 6 / 6 | 6 / 6 |
| DM3 | 5 / 5 | 5 / 5 |
| **Total** | **15,5 / 16 (97%)** | **16 / 16 (100%)** |
| Casos aprovados | 3 / 3 | 3 / 3 |
| Palavras (soma) | 3343 | 1737 |

## Falhas e regressões do v2

- **Nenhum FAIL ou PARTIAL do v2** nos três casos.
- Pontos em que o v2 entrega menos que a baseline (não cobertos pelas expectativas):
  - DM3: v2 não traz a regra concreta para a meta com filtro de produto (a baseline traz `IF(ISFILTERED(dim_produto), BLANK(), ...)`). v2 só descreve que "filtrar meta por produto mostra o total sem filtro", o que deixa o comportamento errado como padrão até alguém escrever a medida.
  - DM3: v2 não traz a consulta SQL de conferência do atingimento por vendedor x mês, que a baseline inclui.
  - DM2: v2 não traz o SQL de construção do snapshot a partir de movimentações. Está declarado como omitido, então é escolha de escopo e não erro.

## Erros técnicos encontrados

v2:
- Nenhum erro técnico encontrado. O DAX de DM2 (`VAR _UltimaData = CALCULATE(MAX(fact[snapshot_date]))` e depois `CALCULATE(SUM(...), dim_date[Date] = _UltimaData)`) devolve o saldo no último dia com dado no contexto. O `CALCULATE` em volta do `MAX` é desnecessário, mas não muda o resultado.

Baseline:
- DM3: relaciona `dim_date` e `dim_mes` com a fato de vendas, mas `fact_meta_mensal` só com `dim_mes`, sem relação entre `dim_date` e `dim_mes`. A frase "Com dim_mes, a meta aparece em todos os dias do mês" está errada: num visual com dias de `dim_date` no eixo, a meta não recebe filtro de data e mostra o total sem corte de data em cada linha. Além disso, um segmentador de mês em `dim_date` não filtra a meta, o que confunde o usuário com dois calendários.
- DM2: o teste de continuidade faz `CROSS JOIN` de todos os SKUs com todos os depósitos distintos. Isso acusa falta em combinações que nunca existiram (falso positivo). A grade de construção começa em `2020-01-01` para todas as combinações, o que contradiz a premissa "Cada SKU x depósito começa a ter linhas a partir da primeira movimentação".

## Ciclo REFACTOR (após esta avaliação)

| Achado do avaliador | Correção na skill | Re-teste (haiku, 1 execução) |
|---|---|---|
| DM3: sem regra concreta para visual filtrado abaixo do grain da meta; sem verificação de atingimento | `decision-rules.md` → *Facts at different grains*: regra "meta em BLANK abaixo do grain" com contrato DAX e SQL de reconciliação no grain comum; 2 expectativas novas em `evals.json` | Passou: "Quando o visual é filtrado por produto ou agrupado por dia, a meta deve ficar em branco (BLANK)…"; testes de reconciliação e anti-join nos dois sentidos. SQL completo de atingimento ficou em "Omitido" (modo B), aceitável. |
| Rótulos de seção em inglês em resposta em português | SKILL.md §6 passo 7: traduzir cabeçalhos e rótulos | Passou (cabeçalhos "Grain", "Premissas", "Omitido"). |
