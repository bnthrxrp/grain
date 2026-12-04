# Exemplo 04 — Modo B (fatos em grains diferentes)

**Entrada**

> Tenho uma tabela de vendas diárias por vendedor e produto, e uma de metas mensais por vendedor. Como modelo isso pra comparar realizado vs meta?

**Saída esperada**

**Padrão:** duas fatos com dimensões conformadas — nunca junte a meta na fato diária.

| Fato | Grain (1 linha =) | Tipo | Data de referência |
|---|---|---|---|
| `fact_sales` | dia × vendedor × produto | Transacional/agregada diária | `sale_date` |
| `fact_sales_target` | mês × vendedor | Meta (agregada) | `month_start_date` |

- `dim_seller` com a **mesma chave** nas duas fatos; `dim_date` diária; a meta liga em `month_start_date` (primeiro dia do mês) — filtros de dia dentro do mês não fazem sentido para meta.
- **Produto não existe na meta:** ao fatiar por produto, a meta mostra o total do vendedor. Esconda produto nos visuais de meta ou defina uma regra explícita de rateio (ex.: mix do ano anterior) em um modelo próprio.
- **Atingimento %** = `[Realizado] / [Meta]`, calculado no nível da visualização, válido para mês ou acima e só por dimensões comuns (vendedor, data).

**Testes:** grain único em `fact_sales_target` (mês, vendedor) — *bloqueador*; todo vendedor com meta existe em `dim_seller` — *bloqueador*; metas para meses futuros permitidas, vendas futuras não — *risco*.

**Premissas:** meta em valor (R$), não em unidades. **Perguntas:** metas mudam durante o mês (versionar)? Há meta por equipe além de vendedor?

*Omitido: SQL de implementação e checklist — peça o desenho completo se for útil.*
