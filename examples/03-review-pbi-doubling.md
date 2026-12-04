# Exemplo 03 — Modo D (diagnóstico de sintoma no Power BI)

**Entrada**

> Meu fact_sales dobra a receita quando filtro por região. A relação com dim_region está bidirecional. O que está errado?

**Saída esperada**

Resumo: 1 bloqueador, 1 risco. Cobertura: apenas a relação `dim_region ↔ fact_sales` descrita; o restante do modelo não foi visto.

**[BLOQUEADOR] Chave de região não única ou caminho de filtro ambíguo**
- Onde: `dim_region` ↔ `fact_sales`
- O quê: receita "dobrando" ao filtrar indica que cada linha da fato casa com mais de uma linha de região (chave duplicada) ou que o filtro chega à fato por dois caminhos (o bidirecional abre um segundo caminho via outra tabela).
- Verificação: `SELECT region_key, COUNT(*) FROM dim_region GROUP BY region_key HAVING COUNT(*) > 1;` e, na exibição de modelo, confira a cardinalidade (deve ser 1:*) e se existe outro caminho entre as duas tabelas.
- Correção: chave única em `dim_region` (incluindo membro "Desconhecido"), relação **1:\*, direção única dim → fato**.
- Migração: troque a direção, valide os totais de 3 visuais conhecidos contra a origem antes de publicar.

**[RISCO] Bidirecional "por garantia"**
- Mesmo após a correção, filtros bidirecionais em várias relações criam ambiguidades e lentidão. Use bidirecional só em ponte justificada.

Ações: 1) testar unicidade; 2) ajustar cardinalidade/direção; 3) reconciliar totais. Medida DAX não deve ser usada para "compensar" o modelo.
