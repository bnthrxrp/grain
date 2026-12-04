<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/marca/lockup-escuro.svg">
    <img src="docs/marca/lockup-claro.svg" alt="Grain" width="400">
  </picture>
</p>

<p align="center">
  <b>Modelo de dados que começa pelo grão.</b><br>
  Fatos, dimensões, camadas dbt, testes de qualidade e catálogo de métricas.<br>
  Skill para o Claude Code que declara o que é uma linha antes de somar qualquer coisa.
</p>

<p align="center">
  <img alt="Skill para Claude Code" src="https://img.shields.io/badge/skill-Claude%20Code-F2B544">
  <img alt="Versão 2.0.0" src="https://img.shields.io/badge/vers%C3%A3o-2.0.0-F2B544">
  <img alt="Testada no Haiku" src="https://img.shields.io/badge/testada-Haiku%20e%20acima-F2B544">
  <a href="LICENSE"><img alt="Licença MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-A86A06"></a>
</p>

<p align="center">
  <img src="docs/capa.jpg" alt="Grain: resposta sobre o grão de uma tabela de vendas no terminal" width="100%">
</p>

Quase todo total errado em BI tem a mesma origem: uma tabela em que ninguém sabe dizer o que uma linha representa. O valor do pedido repetido em cada item, a meta mensal ligada à venda diária, o saldo de estoque somado no trimestre. O **Grain** ensina o Claude Code a desenhar, revisar e consertar modelos analíticos começando por essa pergunta, e a entregar coisa que dá para implementar: tabelas, SQL, YAML do dbt e testes.

*English summary at the end.*

## O que muda

- **O grão vem primeiro.** Toda fato tem o grão declarado, em uma frase e com a chave, antes de qualquer métrica. Tabela com grão misturado é apontada como defeito, com a correção.
- **Nada inventado.** O Claude não cria colunas, volumes nem resultados de profiling que você não mostrou. O que é premissa aparece como premissa.
- **Tamanho de resposta proporcional à pergunta.** Uma pergunta pontual recebe uma resposta curta e um artefato. O desenho completo só vem quando é isso que você pediu.
- **Artefatos prontos para o projeto.** SQL ANSI de teste (zero linhas = passou), YAML do dbt com documentação, testes e contrato, catálogo de métricas em CSV e, se quiser, uma especificação do modelo validável por JSON Schema.

## Quatro modos

| Modo | Quando | O que sai |
|---|---|---|
| **A** · resposta rápida | "qual o grão desta tabela?" | resposta direta, um teste e o que ficou de fora |
| **B** · componente | uma dimensão, uma ponte, um snapshot | a peça com chaves, SCD e testes |
| **C** · desenho completo | "desenha o modelo de vendas" | modelo inteiro, camadas dbt, catálogo de métricas, checklist |
| **D** · revisão | "meus totais dobram depois do join" | diagnóstico pelo sintoma, correção e o teste que prova |

Cobre esquema estrela, snowflake e tabela única, pontes muitos-para-muitos, snapshots periódicos e acumulativos, SCD, datas com vários papéis, metas contra realizado em grãos diferentes, medidas semi-aditivas e a estrutura do modelo semântico do Power BI.

Fica de fora: DAX de produção, Power Query M, escolha de gráfico e modelagem transacional.

## Exemplo

> Qual o grão desta tabela: `sales(order_id, line_number, product_id, qty, unit_price, order_total)`?

Uma linha por **item de pedido**, chave (`order_id`, `line_number`). `order_total` quebra esse grão: é um valor do pedido repetido em cada item, e `SUM(order_total)` multiplica a receita pelo número de itens. A correção é tirar `order_total` da fato de itens e calcular `qty * unit_price`, com uma `fact_order` para frete e desconto de cabeçalho. Junto vem o teste:

```sql
SELECT order_id, line_number, COUNT(*)
FROM sales
GROUP BY order_id, line_number
HAVING COUNT(*) > 1;   -- deve voltar vazio
```

Outros três casos completos estão em [`examples/`](examples).

## Instalação

```bash
git clone https://github.com/bnthrxrp/grain.git ~/.claude/skills/data-modeling
```

A pasta instalada precisa se chamar `data-modeling`, que é o nome interno da skill. O Claude Code identifica a skill por esse nome, e `tests/validate_skill.py` falha se a pasta e o nome não baterem.

Depois disso a skill entra sozinha em pedidos como "qual o grão desta tabela", "meus totais dobram no join" ou "desenha um esquema estrela para…".

## O que vem dentro

```
SKILL.md                    instruções que o Claude carrega (o núcleo, cerca de 2 mil palavras)
references/                 lidas só quando o caso pede
  decision-rules.md         escolha de padrão, SCD, pontes, snapshots, metas contra realizado
  metrics.md                aditividade, razões, semi-aditivas, janelas de tempo
  sql-and-pipelines.md      camadas, dbt, incremental, validação, source-to-target
  quality-and-naming.md     biblioteca de testes, YAML do dbt, severidade, nomes, dados pessoais
  output-templates.md       cabeçalhos fixos, diagrama em texto, relatório de revisão
  playbooks.md              refatorar SQL, colunas brutas, sintomas no Power BI, revisão
assets/
  model_spec.schema.json    schema da especificação do modelo
  dq_tests_template.sql     testes SQL ANSI
  dbt_model_template.yml    documentação, testes e contrato do dbt
  metric_catalog_template.csv
examples/                   entradas e respostas de referência
tests/                      validador estrutural, evals de gatilho e de comportamento, resultados
docs/review-v2.md           o que estava errado na v1 e por que mudou
```

`examples/`, `tests/` e `docs/` não são carregados em uso normal. Servem para quem mantém a skill.

## Resultados dos testes

Rodada de dezembro de 2026, no Haiku, comparando a versão anterior com a 2.0 em três casos (detalhes em [`tests/results/`](tests/results/2026-12-baseline-vs-v2.md)). Um avaliador independente leu só as respostas e as expectativas, sem abrir a skill.

| | Versão anterior | 2.0 |
|---|---|---|
| Expectativas atendidas | 15,5 de 16 | 16 de 16 |
| Casos aprovados | 3 de 3 | 3 de 3 |
| Palavras somadas | 3.343 | 1.737 |

A 2.0 acerta o mesmo com metade do texto. Em um caso (meta contra realizado) ela entrega menos que a anterior: descreve o comportamento da meta filtrada por produto, mas não traz a regra pronta. São três casos com uma execução cada, então o resultado é indicativo.

## Manutenção

1. Toda mudança começa por um caso em `tests/evals.json` que falha na versão atual.
2. Rode `python3 tests/validate_skill.py` e os evals (veja `tests/README.md`).
3. Atualize o `CHANGELOG.md` em SemVer: maior quando muda o contrato de saída ou os modos, menor para regra ou referência nova, correção para texto.
4. A cada seis meses, revise `metadata.last_reviewed` no SKILL.md e a sintaxe de dbt e Power BI citada.

## Marca

<img src="docs/marca/icone.svg" alt="Ícone do Grain" width="72" align="left">

*Grain*, grão em português, é o termo de modelagem para o que uma linha da tabela representa. O símbolo é um grão cortado em cinco faixas, uma delas em destaque: a linha que define a tabela. Os arquivos estão em [`docs/marca`](docs/marca): símbolo em uma cor, para fundo escuro e claro, ícone e as versões com o nome. O nome foi desenhado a partir da [Schibsted Grotesk](https://github.com/schibsted/schibsted-grotesk) (SIL Open Font License), convertida em contornos.

<br clear="left">

## Licença

[MIT](LICENSE).

---

## English summary

**Grain. Data models that start with the grain.** A Claude Code skill for designing, reviewing and fixing analytical data models: facts and dimensions, many-to-many bridges, periodic and accumulating snapshots, slowly changing dimensions, dbt layers, metric catalogs, data-quality tests and Power BI semantic-model structure. It declares the grain of every fact before any metric, never invents columns or profiling results, sizes the answer to the question (quick answer, component, full design or review) and ships implementable artifacts: SQL tests, dbt YAML, a metric catalog and an optional JSON-Schema model spec.

Install with `git clone https://github.com/bnthrxrp/grain.git ~/.claude/skills/data-modeling`. The folder must be named `data-modeling`, the skill's internal name. Instructions are in English and it answers in the user's language. December 2026 test round on Haiku: 16/16 expectations met with about half the words of the previous version (n = 3, indicative). MIT licensed.
