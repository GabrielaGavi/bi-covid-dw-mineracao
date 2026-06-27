# Unidade 4 - Mineracao e Visualizacao de Dados

## Problema de negocio

O projeto usa o Data Warehouse de COVID-19 do Espirito Santo para apoiar a
gestao publica de saude. A pergunta principal e: quais perfis de pacientes e
municipios indicam maior risco de internacao ou obito, e como esses padroes
podem ser apresentados para tomada de decisao?

## Processo KDD

1. Selecao: os dados sao lidos do `dw_covid.sqlite`, principalmente da tabela
   fato `fato_notificacao_covid` e das dimensoes de tempo, localidade, perfil,
   sintomas, comorbidades e testes.
2. Pre-processamento: registros confirmados sao selecionados, valores ausentes
   de idade sao imputados pela mediana e categorias vazias sao tratadas como
   `Desconhecido`.
3. Transformacao: variaveis categoricas sao codificadas por one-hot encoding e
   variaveis numericas sao padronizadas.
4. Mineracao: sao executados experimentos de classificacao, clusterizacao e
   regras de associacao.
5. Avaliacao: classificacao usa acuracia, precisao, recall, F1 e matriz de
   confusao; clusterizacao usa silhueta e Davies-Bouldin; regras usam suporte,
   confianca e lift.
6. Visualizacao: os resultados sao publicados em `dashboard_mineracao.py`.

## Classificacao

O script `scripts/mineracao_kdd.py` treina dois modelos supervisionados:

- Arvore de decisao
- Naive Bayes

O alvo padrao e `flag_internado`, representando risco de internacao entre casos
confirmados. Tambem e possivel executar com `--target flag_obito_covid`.
Para reduzir o efeito do desbalanceamento entre classes, o experimento usa uma
amostra balanceada entre casos positivos e negativos do alvo.

As metricas geradas ficam em:

- `outputs/mineracao/metricas_classificacao.csv`
- `outputs/mineracao/matriz_confusao_arvore_decisao.csv`
- `outputs/mineracao/matriz_confusao_naive_bayes.csv`
- `outputs/mineracao/importancia_variaveis_arvore.csv`

Resultado obtido com o alvo `flag_internado`:

| Modelo | Acuracia | Precisao | Recall | F1 |
| --- | ---: | ---: | ---: | ---: |
| Arvore de decisao | 0,990 | 1,000 | 0,963 | 0,981 |
| Naive Bayes | 0,813 | 0,922 | 0,324 | 0,480 |

A arvore de decisao teve melhor equilibrio entre precisao e recall para este
recorte. O Naive Bayes manteve alta precisao, mas recuperou menos casos
positivos de internacao.

## Clusterizacao

A clusterizacao agrupa municipios por perfil epidemiologico. As variaveis
consideram volume de notificacoes, confirmados, internacoes, obitos,
letalidade, taxa de internacao, idade media e proporcoes de comorbidades ou
sintomas relevantes.

O algoritmo usado e k-Means. Os resultados ficam em:

- `outputs/mineracao/clusters_municipios.csv`
- `outputs/mineracao/perfil_clusters.csv`
- `outputs/mineracao/metricas_clusterizacao.csv`

Resultado obtido:

- municipios analisados: 89;
- clusters: 4;
- silhueta: 0,297;
- Davies-Bouldin: 0,830.

## Regras de associacao

As regras usam uma implementacao simples do algoritmo Apriori, adaptando a
ideia de cesta de mercado para eventos de saude. Cada
paciente confirmado e tratado como uma transacao contendo sintomas,
comorbidades e caracteristicas demograficas. Os consequentes avaliados sao:

- `internado`
- `obito_covid`

As regras sao avaliadas por suporte, confianca e lift, e gravadas em:

- `outputs/mineracao/regras_associacao.csv`

Exemplos de regras encontradas:

| Antecedente | Consequente | Suporte | Confianca | Lift |
| --- | --- | ---: | ---: | ---: |
| `com_cardio + dif_respiratoria` | `internado` | 0,0014 | 0,104 | 14,224 |
| `dif_respiratoria + sexo=M` | `internado` | 0,0018 | 0,070 | 9,592 |

## Como executar

Primeiro, gere o banco do DW caso ele ainda nao exista:

```bash
python scripts/etl_sqlite_dw_covid.py --csv MICRODADOS.csv --reset
```

Depois execute a mineracao:

```bash
python scripts/mineracao_kdd.py
```

Para abrir o dashboard da Unidade 4:

```bash
streamlit run dashboard_mineracao.py
```

## Entregaveis

- Pipeline KDD implementado em Python.
- Experimentos de classificacao com metricas completas.
- Clusterizacao de municipios com metricas de qualidade.
- Regras de associacao com suporte, confianca e lift.
- Dashboard analitico integrado aos resultados de mineracao.
