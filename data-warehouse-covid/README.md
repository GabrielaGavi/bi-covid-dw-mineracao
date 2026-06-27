# Data Warehouse, Mineração e Visualização de Dados - COVID-19 ES

Projeto da disciplina de Business Intelligence usando os microdados de COVID-19
do Espírito Santo. A solução cobre a construção de um Data Warehouse em modelo
estrela, consultas analíticas, dashboard OLAP e a etapa final de mineração de
dados da Unidade 4.

## Como Executar
 Para executar o
projeto localmente, coloque o CSV na raiz do projeto:

```text
MICRODADOS.csv
```

Para criar o banco SQLite:

```bash
python scripts/etl_sqlite_dw_covid.py --csv MICRODADOS.csv --reset
```

O comando gera:

```text
dw_covid.sqlite
```

O banco gerado também não deve ser versionado.

Para gerar o relatório de nulos:

```bash
python scripts/relatorio_nulos.py --csv MICRODADOS.csv
```

Para abrir o dashboard analítico do Data Warehouse:

```bash
streamlit run dashboard_streamlit.py
```

## Unidade 4: Mineração e Visualização de Dados

Depois de gerar o `dw_covid.sqlite`, execute o pipeline de KDD:

```bash
python scripts/mineracao_kdd.py
```

O script realiza:

- classificação supervisionada para prever `flag_internado` por padrão;
- clusterização de municípios com k-Means;
- regras de associação com algoritmo Apriori;
- avaliação com acurácia, precisão, recall, F1, matriz de confusão,
  silhueta, Davies-Bouldin, suporte, confiança e lift.

Os resultados são gravados em:

```text
outputs/mineracao/
```

Para abrir o dashboard da Unidade 4:

```bash
streamlit run dashboard_mineracao.py
```

O relatório da Unidade 4 está em:

```text
docs/relatorio_unidade4.md
```

## Arquivos

```text
scripts/etl_sqlite_dw_covid.py   ETL em Python
scripts/relatorio_nulos.py       Relatório de nulos do CSV
scripts/mineracao_kdd.py         Pipeline KDD da Unidade 4
dashboard_streamlit.py           Dashboard do Data Warehouse
dashboard_mineracao.py           Dashboard de mineração da Unidade 4
sql/schema_sqlite.sql            Tabelas do DW
sql/consultas_validacao.sql      Validações
sql/consultas_analiticas.sql     Consultas analíticas
docs/respostas_exercicios.md     Respostas dos exercícios
docs/relatorio_unidade4.md       Relatório de mineração de dados
docs/relatorio_nulos.csv         Percentual de nulos por coluna
outputs/mineracao/               Resultados gerados pela mineração
```

## Modelo do Data Warehouse

Grão da fato: uma notificação de COVID-19 por linha.

Dimensões:

- `dim_tempo`
- `dim_localidade`
- `dim_perfil_paciente`
- `dim_classificacao`
- `dim_sintomas`
- `dim_comorbidade`
- `dim_teste`

Fato:

- `fato_notificacao_covid`

Medidas principais:

- `qtd_notificacao`
- `flag_confirmado`
- `flag_obito_covid`
- `flag_internado`
- `flag_cura`
- `idade_anos`
- `dias_notif_encerramento`
- `dias_notif_obito`

## Validação

O ETL compara a quantidade de linhas da staging com a fato ao final da carga.
Para rodar as validações manualmente:

```bash
sqlite3 dw_covid.sqlite ".read sql/consultas_validacao.sql"
```

O data mart gerado é a tabela:

```text
mart_covid_municipio_mes
```
