# Exemplo 02 — Modo C (desenho completo a partir de colunas brutas)

**Entrada**

> Colunas do CSV: order_id, customer_id, customer_email, product_id, order_date, ship_date, quantity, unit_price, discount, status. Destino: Power BI. Modela.

**Saída esperada (condensada — as seções seguem o contrato §7)**

**1. Objetivo.** Modelo analítico de vendas para Power BI a partir de um extrato de pedidos, permitindo analisar receita, volume e prazo de envio por cliente, produto e data.

**2. Padrão.** Star schema com uma fato de itens de pedido; as duas datas viram uma dimensão de data com papéis (role-playing).

**3. Grain**

| Fato | Grain (1 linha =) | Tipo | Data de referência | Notas |
|---|---|---|---|---|
| `fact_order_line` | um produto em um pedido (*inferido*: não há `line_number`; chave assumida `order_id` + `product_id`) | Transacional | `order_date` | Validar com o teste de grain antes de seguir |

**4. Modelo**

| Tabela | Tipo | Grain | Chave | Descrição |
|---|---|---|---|---|
| `dim_customer` | Dimensão (SCD1) | um cliente | `customer_key` | `customer_email` é **dado pessoal** (LGPD): mascarar/hash no mart e restringir via RLS |
| `dim_product` | Dimensão (SCD1) | um produto | `product_key` | Atributos virão do cadastro (não estão no CSV) |
| `dim_date` | Dimensão | um dia | `date_key` | Contínua, marcada como tabela de datas |
| `fact_order_line` | Fato | ver grain | `order_line_id` (hash de `order_id`+`product_id`) | `status` como coluna degenerada; `gross_amount = quantity * unit_price`, `discount_amount`, `net_amount` |

**5. Relacionamentos** — `dim_date → fact_order_line` por `order_date_key` (ativa) e `ship_date_key` (inativa, usada via `USERELATIONSHIP` na medida de prazo); demais 1:* direção única.

**6. Métricas**

| Métrica | Definição | Fórmula | Aditividade | Data | Notas |
|---|---|---|---|---|---|
| Receita Líquida | Venda após desconto | `SUM(net_amount)` | Aditiva | `order_date` | Exclui `status = 'cancelled'` (*assumido*) |
| Pedidos | Pedidos distintos | `COUNT(DISTINCT order_id)` | Não aditiva | `order_date` | Não somar entre meses |
| Ticket Médio | Receita por pedido | `[Receita Líquida] / [Pedidos]` | Não aditiva | `order_date` | Calcular no nível da visualização |
| Prazo Médio de Envio (dias) | Dias entre pedido e envio | `AVG(ship_date - order_date)` por pedido | Não aditiva | `ship_date` | Ignorar pedidos sem envio |

**7. Implementação** — `stg_orders_csv` (tipagem, `discount` interpretado como *valor*, não %, *assumido*) → `int_order_lines` → dims e fato. **Consultas de profiling a rodar antes** (resultados não presumidos):

```sql
SELECT COUNT(*), COUNT(DISTINCT order_id), COUNT(DISTINCT order_id || '-' || product_id) FROM stg_orders_csv;
SELECT MIN(discount), MAX(discount) FROM stg_orders_csv;       -- valor ou percentual?
SELECT status, COUNT(*) FROM stg_orders_csv GROUP BY status;
```

**8. Testes** — grain único (*bloqueador*), FKs (*bloqueador*), `ship_date >= order_date` (*risco*), reconciliação de `net_amount` com o CSV (*bloqueador*).

**9. Premissas** — grain por pedido×produto; `discount` em valor; cancelados fora da receita. **Perguntas** — existe `line_number` na origem? Moeda única? Fuso das datas?

**10. Checklist** — rodar profiling → confirmar premissas → construir stg/int → dims → fato → testes → modelo semântico → medidas via `powerbi-dax`.
