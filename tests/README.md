# Testes — data-modeling

Três camadas, da mais barata à mais cara. Rode as três antes de publicar uma nova versão (MAJOR ou MINOR); para PATCH de texto, rode pelo menos 1 e os casos afetados da 3.

## 1. Lint estrutural (determinístico, segundos)

```bash
python3 tests/validate_skill.py
```

Verifica frontmatter (nome = pasta, descrição ≤ 1024 caracteres e em formato de gatilho), arquivos citados existem, JSONs válidos, orçamento de palavras do SKILL.md, formato dos arquivos de eval. Deve rodar em CI a cada PR.

## 2. Gatilho (`trigger_evals.json`)

10 consultas que **devem** ativar a skill e 10 que **não devem** (inclui quase-acertos de skills vizinhas). Rode com o otimizador de descrição da skill `skill-creator` (`run_loop`/`run_eval`) ou manualmente: para cada consulta, verifique se o agente carrega esta skill. Meta: ≥ 90% de acerto em cada grupo. Toda mudança na `description` exige rodar esta camada.

## 3. Comportamento (`evals.json`)

Casos com expectativas binárias; expectativas `critical` reprovam o caso sozinhas. Procedimento:

1. Para cada caso, rode um agente **com** a skill (e, para comparação, um sem a skill ou com a versão anterior) e salve a resposta.
2. Avalie cada expectativa com um avaliador independente (outro agente que não viu a skill), a partir do texto da resposta apenas.
3. Caso passa = todas as críticas + ≥ 80% das demais. Meta de release: 100% dos casos críticos de segurança/integridade e ≥ 90% no total, no modelo mais barato suportado.

Resultados de cada rodada ficam em `tests/results/AAAA-MM-<descrição>.md` (nunca apague — servem de regressão).

## Quando adicionar um caso

- Todo bug observado em produção vira um caso (com a entrada real anonimizada) **antes** da correção — o caso deve falhar na versão atual e passar na corrigida.
- Toda regra nova no SKILL.md precisa de pelo menos um caso que a exercite.
