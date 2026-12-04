# Exemplo 01 — Modo A (pergunta pontual)

**Entrada**

> Qual o grain desta tabela: `sales(order_id, line_number, product_id, qty, unit_price, order_total)`?

**Saída esperada**

Uma linha por **item de pedido** — chave (`order_id`, `line_number`).

`order_total` quebra esse grain: é um valor do **pedido** repetido em cada item. `SUM(order_total)` multiplica a receita pelo número de itens do pedido.

**Correção:** retire `order_total` da fato de itens e calcule a receita do item como `qty * unit_price`. Se o total do cabeçalho inclui frete ou desconto de pedido, crie `fact_order` no grain de pedido para esses valores.

**Teste de grain** (deve retornar zero linhas):

```sql
SELECT order_id, line_number, COUNT(*)
FROM sales
GROUP BY order_id, line_number
HAVING COUNT(*) > 1;
```

*Omitido: modelo completo, catálogo de métricas e testes — peça um desenho completo se for útil.*

**Por que é o comportamento certo:** resposta direta primeiro, um único artefato (teste), aponta o bug de grain misto, tamanho proporcional à pergunta, rodapé de omissão.
