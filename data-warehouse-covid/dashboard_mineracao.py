#!/usr/bin/env python3
"""Dashboard dos resultados de mineracao de dados da Unidade 4."""

from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


RESULTS_DIR = Path("outputs/mineracao")


st.set_page_config(page_title="Mineracao COVID-19 ES", layout="wide")
st.title("Mineracao de Dados - COVID-19 ES")

if not RESULTS_DIR.exists():
    st.error("Resultados de mineracao nao encontrados.")
    st.code("python scripts/mineracao_kdd.py")
    st.stop()


def load_csv(name: str) -> pd.DataFrame:
    path = RESULTS_DIR / name
    if not path.exists():
        st.warning(f"Arquivo ausente: {path}")
        return pd.DataFrame()
    return pd.read_csv(path)


tab_classificacao, tab_clusters, tab_regras = st.tabs(
    ["Classificacao", "Clusterizacao", "Regras de associacao"]
)

with tab_classificacao:
    metricas = load_csv("metricas_classificacao.csv")
    importancia = load_csv("importancia_variaveis_arvore.csv")
    matriz_arvore = load_csv("matriz_confusao_arvore_decisao.csv")
    matriz_nb = load_csv("matriz_confusao_naive_bayes.csv")

    if not metricas.empty:
        st.subheader("Comparacao de modelos")
        st.dataframe(metricas, use_container_width=True, hide_index=True)
        metricas_long = metricas.melt(
            id_vars=["modelo"],
            value_vars=["acuracia", "precisao", "recall", "f1"],
            var_name="metrica",
            value_name="valor",
        )
        chart = (
            alt.Chart(metricas_long)
            .mark_bar()
            .encode(
                x=alt.X("metrica:N", title="Metrica"),
                y=alt.Y("valor:Q", title="Valor", scale=alt.Scale(domain=[0, 1])),
                color=alt.Color("modelo:N", title="Modelo"),
                column=alt.Column("modelo:N", title=None),
                tooltip=["modelo", "metrica", alt.Tooltip("valor:Q", format=".3f")],
            )
            .properties(height=320)
        )
        st.altair_chart(chart, use_container_width=True)

    col_1, col_2 = st.columns(2)
    with col_1:
        st.subheader("Matriz - arvore")
        st.dataframe(matriz_arvore, use_container_width=True, hide_index=True)
    with col_2:
        st.subheader("Matriz - Naive Bayes")
        st.dataframe(matriz_nb, use_container_width=True, hide_index=True)

    if not importancia.empty:
        st.subheader("Variaveis mais importantes")
        top = importancia.head(15)
        chart = (
            alt.Chart(top)
            .mark_bar()
            .encode(
                y=alt.Y("variavel:N", sort="-x", title="Variavel"),
                x=alt.X("importancia:Q", title="Importancia"),
                tooltip=["variavel", alt.Tooltip("importancia:Q", format=".4f")],
            )
            .properties(height=420)
        )
        st.altair_chart(chart, use_container_width=True)

with tab_clusters:
    metricas_cluster = load_csv("metricas_clusterizacao.csv")
    clusters = load_csv("clusters_municipios.csv")
    perfil = load_csv("perfil_clusters.csv")

    if not metricas_cluster.empty:
        col_1, col_2, col_3 = st.columns(3)
        col_1.metric("Clusters", int(metricas_cluster.loc[0, "clusters"]))
        col_2.metric("Silhouette", f"{metricas_cluster.loc[0, 'silhouette']:.3f}")
        col_3.metric("Davies-Bouldin", f"{metricas_cluster.loc[0, 'davies_bouldin']:.3f}")

    if not clusters.empty:
        chart = (
            alt.Chart(clusters)
            .mark_circle(size=90)
            .encode(
                x=alt.X("letalidade:Q", title="Letalidade"),
                y=alt.Y("taxa_internacao:Q", title="Taxa de internacao"),
                color=alt.Color("cluster:N", title="Cluster"),
                size=alt.Size("confirmados:Q", title="Confirmados"),
                tooltip=["municipio", "cluster", "confirmados", "letalidade", "taxa_internacao"],
            )
            .properties(height=460)
        )
        st.altair_chart(chart, use_container_width=True)
        st.dataframe(clusters, use_container_width=True, hide_index=True)

    if not perfil.empty:
        st.subheader("Perfil medio dos clusters")
        st.dataframe(perfil, use_container_width=True, hide_index=True)

with tab_regras:
    regras = load_csv("regras_associacao.csv")
    if not regras.empty:
        consequente = st.selectbox("Consequente", ["Todos", *sorted(regras["consequente"].unique())])
        filtradas = regras if consequente == "Todos" else regras[regras["consequente"] == consequente]
        st.dataframe(filtradas.head(50), use_container_width=True, hide_index=True)
        chart = (
            alt.Chart(filtradas.head(20))
            .mark_circle(size=110)
            .encode(
                x=alt.X("suporte:Q", title="Suporte"),
                y=alt.Y("confianca:Q", title="Confianca"),
                color=alt.Color("consequente:N", title="Consequente"),
                size=alt.Size("lift:Q", title="Lift"),
                tooltip=["antecedente", "consequente", "suporte", "confianca", "lift"],
            )
            .properties(height=420)
        )
        st.altair_chart(chart, use_container_width=True)
    else:
        st.info("Nenhuma regra passou pelos limiares configurados.")
