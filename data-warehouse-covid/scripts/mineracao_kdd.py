#!/usr/bin/env python3
"""Experimentos de KDD para o DW COVID-19 ES.

Gera classificacao, clusterizacao e regras de associacao a partir do
dw_covid.sqlite criado na Unidade 3.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sqlite3
from pathlib import Path

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    davies_bouldin_score,
    f1_score,
    precision_score,
    recall_score,
    silhouette_score,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.cluster import KMeans


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "dw_covid.sqlite"
DEFAULT_OUTPUT = ROOT / "outputs" / "mineracao"


FEATURE_SQL = """
SELECT
    f.id_fato,
    f.idade_anos,
    f.flag_internado,
    f.flag_obito_covid,
    t.ano,
    t.mes,
    l.municipio,
    p.sexo,
    p.faixa_etaria,
    p.raca_cor,
    p.escolaridade,
    p.gestante,
    p.profissional_saude,
    p.morador_rua,
    p.possui_deficiencia,
    s.febre,
    s.dif_respiratoria,
    s.tosse,
    s.coriza,
    s.dor_garganta,
    s.diarreia,
    s.cefaleia,
    c.com_pulmao,
    c.com_cardio,
    c.com_renal,
    c.com_diabetes,
    c.com_tabagismo,
    c.com_obesidade,
    te.resultado_rt_pcr,
    te.resultado_teste_rap,
    te.resultado_sorologia,
    te.resultado_sorol_igg
FROM fato_notificacao_covid f
JOIN dim_tempo t ON t.sk_tempo = f.sk_data_notificacao
JOIN dim_localidade l ON l.sk_local = f.sk_local
JOIN dim_perfil_paciente p ON p.sk_perfil = f.sk_perfil
JOIN dim_sintomas s ON s.sk_sint = f.sk_sint
JOIN dim_comorbidade c ON c.sk_como = f.sk_como
JOIN dim_teste te ON te.sk_teste = f.sk_teste
WHERE f.flag_confirmado = 1
  AND t.ano IS NOT NULL
"""


MUNICIPIO_SQL = """
SELECT
    l.municipio,
    SUM(f.qtd_notificacao) AS notificacoes,
    SUM(f.flag_confirmado) AS confirmados,
    SUM(f.flag_internado) AS internacoes,
    SUM(f.flag_obito_covid) AS obitos,
    AVG(f.idade_anos) AS idade_media,
    AVG(CASE WHEN c.com_cardio = 'Sim' THEN 1.0 ELSE 0.0 END) AS pct_cardio,
    AVG(CASE WHEN c.com_diabetes = 'Sim' THEN 1.0 ELSE 0.0 END) AS pct_diabetes,
    AVG(CASE WHEN c.com_obesidade = 'Sim' THEN 1.0 ELSE 0.0 END) AS pct_obesidade,
    AVG(CASE WHEN s.dif_respiratoria = 'Sim' THEN 1.0 ELSE 0.0 END) AS pct_dif_respiratoria
FROM fato_notificacao_covid f
JOIN dim_localidade l ON l.sk_local = f.sk_local
JOIN dim_comorbidade c ON c.sk_como = f.sk_como
JOIN dim_sintomas s ON s.sk_sint = f.sk_sint
WHERE l.sk_local <> -1
GROUP BY l.municipio
HAVING SUM(f.qtd_notificacao) >= ?
"""


ASSOCIATION_SQL = """
SELECT
    f.flag_internado,
    f.flag_obito_covid,
    p.faixa_etaria,
    p.sexo,
    s.febre,
    s.dif_respiratoria,
    s.tosse,
    s.coriza,
    s.dor_garganta,
    c.com_pulmao,
    c.com_cardio,
    c.com_renal,
    c.com_diabetes,
    c.com_tabagismo,
    c.com_obesidade
FROM fato_notificacao_covid f
JOIN dim_perfil_paciente p ON p.sk_perfil = f.sk_perfil
JOIN dim_sintomas s ON s.sk_sint = f.sk_sint
JOIN dim_comorbidade c ON c.sk_como = f.sk_como
WHERE f.flag_confirmado = 1
LIMIT ?
"""


def read_sql(db_path: Path, sql: str, params: tuple[object, ...] = ()) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def require_db(db_path: Path) -> None:
    if not db_path.exists():
        raise FileNotFoundError(
            f"Banco nao encontrado: {db_path}. Rode antes: "
            "python scripts/etl_sqlite_dw_covid.py --csv MICRODADOS.csv --reset"
        )


def load_balanced_classification_data(
    db_path: Path,
    target: str,
    max_rows_per_class: int,
) -> pd.DataFrame:
    frames = []
    for value in (0, 1):
        sql = f"{FEATURE_SQL} AND f.{target} = ? LIMIT ?"
        frames.append(read_sql(db_path, sql, (value, max_rows_per_class)))
    data = pd.concat(frames, ignore_index=True)
    if data[target].nunique() < 2:
        raise RuntimeError(f"Alvo {target} nao possui duas classes suficientes para treino.")
    return data.sample(frac=1, random_state=42).reset_index(drop=True)


def build_preprocessor(data: pd.DataFrame, target: str) -> tuple[ColumnTransformer, list[str], list[str]]:
    ignored = {"id_fato", "flag_internado", "flag_obito_covid"}
    feature_columns = [column for column in data.columns if column not in ignored]
    numeric_columns = [column for column in feature_columns if pd.api.types.is_numeric_dtype(data[column])]
    categorical_columns = [column for column in feature_columns if column not in numeric_columns]

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), numeric_columns),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical_columns),
        ]
    )
    return preprocessor, numeric_columns, categorical_columns


def run_classification(db_path: Path, output_dir: Path, target: str, max_rows_per_class: int) -> None:
    data = load_balanced_classification_data(db_path, target, max_rows_per_class)
    data["idade_anos"] = data["idade_anos"].fillna(data["idade_anos"].median())
    data = data.fillna("Desconhecido")

    preprocessor, _, _ = build_preprocessor(data, target)
    x = data.drop(columns=["id_fato", "flag_internado", "flag_obito_covid"])
    y = data[target].astype(int)

    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.25, random_state=42, stratify=y
    )

    models = {
        "arvore_decisao": DecisionTreeClassifier(max_depth=7, min_samples_leaf=50, random_state=42),
        "naive_bayes": GaussianNB(),
    }

    metrics = []
    reports = {}
    for name, estimator in models.items():
        pipeline = Pipeline([("preprocessador", preprocessor), ("modelo", estimator)])
        pipeline.fit(x_train, y_train)
        y_pred = pipeline.predict(x_test)

        metrics.append(
            {
                "modelo": name,
                "alvo": target,
                "amostras_treino": len(x_train),
                "amostras_teste": len(x_test),
                "acuracia": accuracy_score(y_test, y_pred),
                "precisao": precision_score(y_test, y_pred, zero_division=0),
                "recall": recall_score(y_test, y_pred, zero_division=0),
                "f1": f1_score(y_test, y_pred, zero_division=0),
            }
        )

        matrix = confusion_matrix(y_test, y_pred, labels=[0, 1])
        pd.DataFrame(
            matrix,
            index=["real_0", "real_1"],
            columns=["previsto_0", "previsto_1"],
        ).to_csv(output_dir / f"matriz_confusao_{name}.csv")
        reports[name] = classification_report(y_test, y_pred, zero_division=0, output_dict=True)

        if name == "arvore_decisao":
            feature_names = pipeline.named_steps["preprocessador"].get_feature_names_out()
            importances = pipeline.named_steps["modelo"].feature_importances_
            ranking = (
                pd.DataFrame({"variavel": feature_names, "importancia": importances})
                .sort_values("importancia", ascending=False)
                .head(25)
            )
            ranking.to_csv(output_dir / "importancia_variaveis_arvore.csv", index=False)

    pd.DataFrame(metrics).to_csv(output_dir / "metricas_classificacao.csv", index=False)
    (output_dir / "relatorio_classificacao.json").write_text(
        json.dumps(reports, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def run_clustering(db_path: Path, output_dir: Path, min_notifications: int, clusters: int) -> None:
    data = read_sql(db_path, MUNICIPIO_SQL, (min_notifications,))
    if len(data) < clusters:
        raise RuntimeError("Poucos municipios para a quantidade de clusters solicitada.")

    data["letalidade"] = data["obitos"] / data["confirmados"].replace(0, np.nan)
    data["taxa_internacao"] = data["internacoes"] / data["confirmados"].replace(0, np.nan)
    data = data.fillna(0)

    feature_columns = [
        "notificacoes",
        "confirmados",
        "taxa_internacao",
        "letalidade",
        "idade_media",
        "pct_cardio",
        "pct_diabetes",
        "pct_obesidade",
        "pct_dif_respiratoria",
    ]
    x_scaled = StandardScaler().fit_transform(data[feature_columns])
    model = KMeans(n_clusters=clusters, n_init=20, random_state=42)
    data["cluster"] = model.fit_predict(x_scaled)

    scores = {
        "clusters": clusters,
        "municipios": int(len(data)),
        "silhouette": float(silhouette_score(x_scaled, data["cluster"])),
        "davies_bouldin": float(davies_bouldin_score(x_scaled, data["cluster"])),
    }
    pd.DataFrame([scores]).to_csv(output_dir / "metricas_clusterizacao.csv", index=False)
    data.sort_values(["cluster", "confirmados"], ascending=[True, False]).to_csv(
        output_dir / "clusters_municipios.csv",
        index=False,
    )
    data.groupby("cluster")[feature_columns].mean().reset_index().to_csv(
        output_dir / "perfil_clusters.csv",
        index=False,
    )


def row_to_items(row: pd.Series) -> set[str]:
    items: set[str] = set()
    for column, value in row.items():
        if column in {"flag_internado", "flag_obito_covid"}:
            if int(value) == 1:
                items.add("internado" if column == "flag_internado" else "obito_covid")
            continue
        text = str(value).strip()
        if not text or text.lower() in {"nao", "não", "desconhecido", "desconhecida"}:
            continue
        if column in {"faixa_etaria", "sexo"}:
            items.add(f"{column}={text}")
        elif text.lower() == "sim":
            items.add(column)
    return items


def apriori_itemsets(
    transactions: list[set[str]],
    min_support: float,
    max_size: int = 3,
) -> dict[frozenset[str], int]:
    total = len(transactions)
    itemsets: dict[frozenset[str], int] = {}
    candidates = {frozenset([item]) for item in sorted(set().union(*transactions))}

    for size in range(1, max_size + 1):
        frequent: set[frozenset[str]] = set()
        for candidate in candidates:
            count = sum(1 for transaction in transactions if candidate.issubset(transaction))
            if count / total >= min_support:
                itemsets[candidate] = count
                frequent.add(candidate)

        if size == max_size or not frequent:
            break

        next_candidates: set[frozenset[str]] = set()
        frequent_list = sorted(frequent, key=lambda itemset: sorted(itemset))
        for left, right in itertools.combinations(frequent_list, 2):
            candidate = left | right
            if len(candidate) != size + 1:
                continue
            subsets = itertools.combinations(candidate, size)
            if all(frozenset(subset) in frequent for subset in subsets):
                next_candidates.add(candidate)
        candidates = next_candidates

    return itemsets


def run_association_rules(
    db_path: Path,
    output_dir: Path,
    max_rows: int,
    min_support: float,
    min_confidence: float,
) -> None:
    data = read_sql(db_path, ASSOCIATION_SQL, (max_rows,))
    transactions = [row_to_items(row) for _, row in data.iterrows()]
    total = len(transactions)
    if total == 0:
        raise RuntimeError("Nenhuma transacao encontrada para regras de associacao.")

    itemsets = apriori_itemsets(transactions, min_support=min_support, max_size=3)

    consequents = {"internado", "obito_covid"}
    rules = []
    for itemset, count in itemsets.items():
        for consequent in consequents.intersection(itemset):
            antecedent = frozenset(itemset - {consequent})
            if not antecedent or antecedent not in itemsets:
                continue
            if antecedent.intersection(consequents):
                continue
            support = count / total
            confidence = count / itemsets[antecedent]
            consequent_support = itemsets.get(frozenset({consequent}), 0) / total
            lift = confidence / consequent_support if consequent_support else 0
            if confidence >= min_confidence:
                rules.append(
                    {
                        "antecedente": " + ".join(sorted(antecedent)),
                        "consequente": consequent,
                        "suporte": support,
                        "confianca": confidence,
                        "lift": lift,
                        "ocorrencias": count,
                    }
                )

    columns = ["antecedente", "consequente", "suporte", "confianca", "lift", "ocorrencias"]
    rules_df = pd.DataFrame(rules, columns=columns)
    if not rules_df.empty:
        rules_df = rules_df.sort_values(["lift", "confianca", "suporte"], ascending=False)
    rules_df.to_csv(output_dir / "regras_associacao.csv", index=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Executa mineracao de dados sobre o DW COVID-19.")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="Caminho do SQLite do DW.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Pasta de saida dos resultados.")
    parser.add_argument(
        "--target",
        choices=["flag_internado", "flag_obito_covid"],
        default="flag_internado",
        help="Alvo do experimento de classificacao.",
    )
    parser.add_argument("--max-rows-per-class", type=int, default=40000)
    parser.add_argument("--min-notifications", type=int, default=500)
    parser.add_argument("--clusters", type=int, default=4)
    parser.add_argument("--association-rows", type=int, default=120000)
    parser.add_argument("--min-support", type=float, default=0.001)
    parser.add_argument("--min-confidence", type=float, default=0.05)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    db_path = Path(args.db).resolve()
    output_dir = Path(args.output).resolve()
    require_db(db_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    run_classification(db_path, output_dir, args.target, args.max_rows_per_class)
    run_clustering(db_path, output_dir, args.min_notifications, args.clusters)
    run_association_rules(
        db_path,
        output_dir,
        args.association_rows,
        args.min_support,
        args.min_confidence,
    )
    print(f"Resultados gerados em: {output_dir}")


if __name__ == "__main__":
    main()
