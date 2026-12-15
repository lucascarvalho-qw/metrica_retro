import streamlit as st
import pandas as pd
import plotly.express as px
from io import BytesIO
import openai
from openai import OpenAI
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import re
import os
from contextlib import nullcontext
import requests

GOOGLE_SHEET_ID = "1B5L-N9Cw3YmlpTQMqY3TpB8kXVLIE2ITo5jEKLaFsxY"

# ==============================
# Constantes
# ==============================
COL_TIPO = "Tipo de item"
COL_CRIADO = "Criado"
COL_COMPONENTES = "Componentes"
COL_SPRINT = "Sprint Milvus"
COL_SIM_HOMOLOG = "Simulado em homologação"
COL_MELHORIA = "Bug de melhoria recente"
COL_BUG_INTERNO = "BUG Interno"
COL_BUG = "BUG"

TIPO_BUG = "Bug"
TIPO_TESTE = "Teste de Bugs"
TIPO_RETURN_BUG = "Return Bug"
TIPO_RETURN_SUBTASK = "Return Sub-task"
TIPO_ANALISE = "Análise"
TIPO_TAREFA = "Tarefa"

# ==============================
# Configurações da página
# ==============================
st.set_page_config(
    page_title="Painel de Retrospectiva",
    page_icon="🐛",
    layout="wide"
)

PREVIEW_MODE = os.getenv("DASHBOARD_VISUAL_PREVIEW", "1") == "1"
if PREVIEW_MODE:
    from visual_theme import apply_theme, render_hero, render_section, style_chart
    from st_rsuite import date_range_picker
    apply_theme()


def section_title(text):
    if PREVIEW_MODE:
        render_section(text)
    else:
        st.header(text)


def dashboard_title(text):
    if PREVIEW_MODE:
        render_hero(text)
    else:
        st.title(text)


def dashboard_chart(fig, **kwargs):
    if PREVIEW_MODE:
        style_chart(fig)
    st.plotly_chart(fig, **kwargs)

# ==============================
# Configuração da API
# ==============================
def obter_chave_openai():
    try:
        return st.secrets.get("OPENAI_API_KEY", os.getenv("OPENAI_API_KEY", ""))
    except FileNotFoundError:
        return os.getenv("OPENAI_API_KEY", "")


openai.api_key = obter_chave_openai()

# ==============================
# Funções utilitárias
# ==============================
@st.cache_data
def carregar_excel(file):
    return pd.read_excel(file)


def carregar_planilha_drive():
    """Lê a aba pública como CSV uma vez por sessão."""
    url = f"https://docs.google.com/spreadsheets/d/{GOOGLE_SHEET_ID}/export"
    response = requests.get(url, params={"format": "csv", "gid": 0}, timeout=30)
    response.raise_for_status()
    if "html" in response.headers.get("Content-Type", "").lower():
        raise ValueError("O Google retornou uma página de login em vez da planilha.")
    df = pd.read_csv(BytesIO(response.content), dtype=str, keep_default_na=False)
    colunas = list(df.columns[:10])
    if len(colunas) != 10 or colunas[:2] != ["Tipo de item", "Chave"] or colunas[-2:] != ["BUG Interno", "BUG"]:
        raise ValueError("As colunas da planilha do Drive foram alteradas.")
    return df.iloc[:, :10]


def _normalizar_colunas(df: pd.DataFrame) -> pd.DataFrame:
    # remove espaços e padroniza nomes (sem mudar o sentido)
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    # Aliases comuns
    aliases = {
        "BUG interno": COL_BUG_INTERNO,
        "Bug interno": COL_BUG_INTERNO,
        "bug interno": COL_BUG_INTERNO,
        "BUG Interno ": COL_BUG_INTERNO,

        " Criado": COL_CRIADO,
        "Criado ": COL_CRIADO,

        "Tipo de Item": COL_TIPO,
        "Tipo de item ": COL_TIPO,

        "Sprint": COL_SPRINT,

        # Aliases para Bug de melhoria recente
        "Bugs de melhoria recente": COL_MELHORIA,
        "Bugs de melhoria recente ": COL_MELHORIA,
        "Bug de melhoria recente": COL_MELHORIA,
        "Bug de melhoria recente ": COL_MELHORIA,

        # Aliases para nova coluna BUG
        "Bug": COL_BUG,
        "bug": COL_BUG,
        "BUG ": COL_BUG,
        " BUG": COL_BUG,
    }

    df = df.rename(
        columns={
            k: v
            for k, v in aliases.items()
            if k in df.columns
        }
    )

    return df


def _normalizar_sim_nao_serie(s: pd.Series) -> pd.Series:
    # padroniza valores Sim/Não tolerando variações comuns
    s = s.astype(str).fillna("").str.strip()
    s_lower = s.str.lower()

    map_sim = {
        "sim",
        "s",
        "yes",
        "y",
        "true",
        "1"
    }

    map_nao = {
        "não",
        "nao",
        "n",
        "no",
        "false",
        "0"
    }

    out = s.copy()

    out[s_lower.isin(map_sim)] = "Sim"
    out[s_lower.isin(map_nao)] = "Não"

    return out


# ==============================
# NOVO:
# Normalização específica da Sprint
# ==============================
def _normalizar_sprint_serie(s: pd.Series) -> pd.Series:
    """
    Mantém os tickets no DataFrame, mas converte valores
    vazios/nulos da Sprint para pd.NA.

    Assim:
    - o ticket continua existindo;
    - continua sendo contabilizado nos demais lugares;
    - não aparece uma Sprint chamada 'nan';
    - não aparece em gráficos de Sprint sem Sprint definida.
    """

    s = s.astype("string").str.strip()

    valores_nulos = {
        "",
        "nan",
        "none",
        "null",
        "undefined",
        "nat",
        "<na>"
    }

    mascara_nulos = (
        s.fillna("")
        .str.lower()
        .isin(valores_nulos)
    )

    s = s.mask(mascara_nulos, pd.NA)

    return s


def _extrair_numero(texto: str) -> int:
    if texto is None:
        return 10**9

    m = re.search(r"(\d+)", str(texto))

    return int(m.group(1)) if m else 10**9


def _componentes_lista(s: pd.Series) -> pd.Series:
    """
    Converte os componentes em listas individuais.

    Exemplos:

    WhatsApp
    -> ["WhatsApp"]

    WhatsApp;Chat
    -> ["WhatsApp", "Chat"]

    Chat;Email
    -> ["Chat", "Email"]

    Valores vazios/nulos são ignorados somente
    na contagem de componentes.

    O ticket NÃO é removido do DataFrame.
    """

    valores_nulos = {
        "",
        "nan",
        "none",
        "null",
        "undefined",
        "nat",
        "<na>"
    }

    def separar_componentes(valor):

        if pd.isna(valor):
            return []

        texto = str(valor).strip()

        if texto.lower() in valores_nulos:
            return []

        partes = re.split(
            r"[;,|]+",
            texto
        )

        componentes_validos = []

        for parte in partes:

            componente = parte.strip()

            if not componente:
                continue

            if componente.lower() in valores_nulos:
                continue

            componentes_validos.append(
                componente
            )

        return componentes_validos

    return s.apply(
        separar_componentes
    )


def normalizar_dados(df: pd.DataFrame) -> pd.DataFrame:
    df = _normalizar_colunas(df)

    for col in [
        COL_TIPO,
        COL_SIM_HOMOLOG,
        COL_COMPONENTES,
        "Resumo",
        COL_SPRINT,
        "Chave",
        COL_MELHORIA,
        COL_BUG_INTERNO,
        COL_BUG
    ]:

        if col in df.columns:
            df[col] = (
                df[col]
                .astype(str)
                .fillna("")
                .str.strip()
            )

    # ==============================
    # CORREÇÃO DA SPRINT
    # ==============================
    # Converte "nan", vazio, null etc. novamente
    # para um nulo real, SEM excluir o ticket.
    if COL_SPRINT in df.columns:
        df[COL_SPRINT] = _normalizar_sprint_serie(
            df[COL_SPRINT]
        )

    # Padroniza Sim/Não
    for col in [
        COL_SIM_HOMOLOG,
        COL_MELHORIA,
        COL_BUG_INTERNO,
        COL_BUG
    ]:

        if col in df.columns:
            df[col] = _normalizar_sim_nao_serie(
                df[col]
            )

    if COL_CRIADO in df.columns:
        df[COL_CRIADO] = pd.to_datetime(
            df[COL_CRIADO],
            dayfirst=True,
            errors="coerce"
        )

    # Coluna auxiliar de componentes
    if COL_COMPONENTES in df.columns:

        df["_componentes_lista"] = (
            _componentes_lista(
                df[COL_COMPONENTES]
            )
        )

    else:

        df["_componentes_lista"] = [
            []
            for _ in range(len(df))
        ]

    return df


def aplicar_filtros(df: pd.DataFrame):

    st.sidebar.header("🔍 Filtros")

    # Segurança
    if COL_TIPO not in df.columns:

        st.sidebar.error(
            f'Coluna obrigatória ausente: "{COL_TIPO}"'
        )

        return df.iloc[0:0], 10, [], df.iloc[0:0]

    # ==============================
    # Tipo de item
    # ==============================
    tipo_item_unique = (
        df[COL_TIPO]
        .dropna()
        .unique()
    )

    tipo_item_filter = (
        st.sidebar.multiselect(
            "Tipo de item",
            options=tipo_item_unique,
            default=[],
            placeholder="Selecione os tipos de item"
        )
    )

    # ==============================
    # Componentes
    # ==============================
    componentes_unique = sorted({

        c

        for lst in df.get(
            "_componentes_lista",
            pd.Series(
                [[]] * len(df)
            )
        ).tolist()

        for c in lst
    })

    componentes_filter = (
        st.sidebar.multiselect(
            "Componentes",
            options=componentes_unique,
            default=[],
            placeholder="Selecione os componentes"
        )
    )

    # ==============================
    # Sprint
    # ==============================
    if COL_SPRINT in df.columns:

        sprint_unique = (
            df[COL_SPRINT]
            .dropna()
            .unique()
        )

    else:

        sprint_unique = []

    sprint_filter = (
        st.sidebar.multiselect(
            "Sprint Milvus",
            options=sprint_unique,
            default=[],
            placeholder="Selecione as sprints"
        )
    )

    # ==============================
    # Período
    # ==============================
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    periodo_inicial = (hoje - timedelta(days=29), hoje)

    if COL_CRIADO in df.columns:

        datas_validas = (
            df[COL_CRIADO]
            .dropna()
        )

        if not datas_validas.empty:

            min_date = min(datas_validas.min().date(), periodo_inicial[0])

            max_date = (
                datas_validas
                .max()
                .date()
            )

        else:

            min_date = periodo_inicial[0]
            max_date = hoje

    else:

        min_date = periodo_inicial[0]
        max_date = hoje

    max_date_picker = (
        max(
            max_date,
            hoje
        )
        +
        timedelta(
            days=3650
        )
    )

    if PREVIEW_MODE:
        with st.sidebar:
            date_filter = date_range_picker(
                label="Período",
                value=periodo_inicial,
                min_date=min_date,
                max_date=max_date_picker,
                default_calendar_value=(hoje, hoje),
                format="dd/MM/yyyy",
                character=" até ",
                locale="pt_BR",
                ranges=[],
                show_one_calendar=False,
                placement="rightEnd",
                block=True,
                key="periodo_pt_br_30d",
            )
        if not date_filter or not all(date_filter):
            date_filter = periodo_inicial
    else:
        date_filter = st.sidebar.date_input(
            "Período", value=periodo_inicial,
            min_value=min_date, max_value=max_date_picker, format="DD/MM/YYYY"
        )

    top_n = st.sidebar.slider(
        "Quantidade de componentes no ranking" if PREVIEW_MODE else "Top N Componentes",
        5,
        20,
        10
    )

    filtered_df = df.copy()

    # ==============================
    # Filtro de data
    # ==============================
    if (
        COL_CRIADO in filtered_df.columns
        and
        isinstance(
            date_filter,
            tuple
        )
        and
        len(date_filter) == 2
    ):

        start_date, end_date = (
            date_filter
        )

        filtered_df = filtered_df[

            (
                filtered_df[
                    COL_CRIADO
                ].notna()
            )

            &

            (
                filtered_df[
                    COL_CRIADO
                ].dt.date
                >= start_date
            )

            &

            (
                filtered_df[
                    COL_CRIADO
                ].dt.date
                <= end_date
            )
        ]

    # ==============================
    # Sprint
    # ==============================
    if (
        sprint_filter
        and
        COL_SPRINT in filtered_df.columns
    ):

        filtered_df = filtered_df[
            filtered_df[
                COL_SPRINT
            ].isin(
                sprint_filter
            )
        ]

    # ==============================
    # Componentes
    # ==============================
    if componentes_filter:

        filtered_df = filtered_df[
            filtered_df[
                "_componentes_lista"
            ].apply(
                lambda lst:
                any(
                    c in lst
                    for c in componentes_filter
                )
            )
        ]

    # O resumo de Bug também considera Tarefas, sob os mesmos filtros gerais.
    df_escopo = filtered_df.copy()

    # ==============================
    # Tipo
    # ==============================
    if tipo_item_filter:
        filtered_df = filtered_df[
            filtered_df[COL_TIPO].isin(tipo_item_filter)
        ]

    # ==============================
    # BUG Interno
    # ==============================
    if COL_BUG_INTERNO in filtered_df.columns:

        df_bug_tmp = filtered_df[
            filtered_df[
                COL_TIPO
            ] == TIPO_BUG
        ]

        if not df_bug_tmp.empty:

            only_internal = (
                st.sidebar.checkbox(
                    "Apenas BUG Interno = Sim (somente Bugs)",
                    value=False
                )
            )

            if only_internal:

                filtered_df = filtered_df[

                    (
                        filtered_df[
                            COL_TIPO
                        ] == TIPO_BUG
                    )

                    &

                    (
                        filtered_df[
                            COL_BUG_INTERNO
                        ] == "Sim"
                    )
                ]
                df_escopo = filtered_df.copy()

    return (
        filtered_df,
        top_n,
        tipo_item_filter,
        df_escopo
    )


@st.cache_data
def preparar_derivados(
    df_filtrado: pd.DataFrame,
    top_n: int
):

    df_bug = (

        df_filtrado[
            df_filtrado[
                COL_TIPO
            ] == TIPO_BUG
        ]

        if COL_TIPO in df_filtrado.columns

        else df_filtrado.iloc[0:0]
    )

    tipo_counts = (

        df_filtrado[
            COL_TIPO
        ].value_counts()

        if COL_TIPO in df_filtrado.columns

        else pd.Series(
            dtype=int
        )
    )

    # ==============================
    # Componentes
    # ==============================
    comp_series = pd.Series([

        c

        for lst in df_filtrado.get(
            "_componentes_lista",
            pd.Series(
                [[]] * len(df_filtrado)
            )
        ).tolist()

        for c in lst
        if str(c).strip().lower() not in {"", "undefined", "nan", "none", "null"}
    ])

    df_comp = (
        comp_series
        .value_counts()
        .head(top_n)
    )

    # ==============================
    # Evolução BUG
    # ==============================
    evol = pd.DataFrame()

    if (
        COL_CRIADO in df_bug.columns
        and
        not df_bug.empty
    ):

        df_evol = df_bug[
            [COL_CRIADO]
        ].copy()

        df_evol = df_evol[
            df_evol[
                COL_CRIADO
            ].notna()
        ]

        evol = (
            df_evol
            .groupby(
                df_evol[
                    COL_CRIADO
                ].dt.date
            )
            .size()
            .reset_index(
                name="Total"
            )
        )

        if not evol.empty:

            evol[
                "Média Móvel (7d)"
            ] = (
                evol[
                    "Total"
                ]
                .rolling(7)
                .mean()
            )

    # ==============================
    # Sprint
    # ==============================
    df_sprint_count = pd.DataFrame()

    if COL_SPRINT in df_filtrado.columns:

        # IMPORTANTE:
        # remove Sprint vazia SOMENTE para
        # construção do gráfico de Sprint.
        #
        # O ticket permanece no filtered_df.
        df_sprint_filtered = (
            df_filtrado[
                df_filtrado[
                    COL_SPRINT
                ].notna()
            ].copy()
        )

        if not df_sprint_filtered.empty:

            df_sprint_count = (
                df_sprint_filtered
                .groupby(
                    [
                        COL_SPRINT,
                        COL_TIPO
                    ]
                )
                .size()
                .reset_index(
                    name="Total"
                )
            )

    return (
        df_bug,
        tipo_counts,
        df_comp,
        evol,
        df_sprint_count
    )


def plotar_metricas(
    df,
    show_bug_only: bool,
    tipo_item_filter,
    df_escopo
):

    section_title("📊 Visão Geral")

    df_bug = (

        df[
            df[
                COL_TIPO
            ] == TIPO_BUG
        ]

        if COL_TIPO in df.columns

        else df.iloc[0:0]
    )

    resumo_bug = calcular_resumo_bug(df, tipo_item_filter, df_escopo)
    if resumo_bug is not None:
        cards_bug, total_ajustado = resumo_bug
        colunas = st.columns(len(cards_bug) + 2)
        colunas[0].metric("Total de Itens", len(df))
        for coluna, (rotulo, quantidade) in zip(colunas[1:-1], cards_bug):
            coluna.metric(rotulo, quantidade)
        colunas[-1].metric("Total ajustado", total_ajustado)
    else:
        st.metric("Total de Itens", len(df))

    if show_bug_only:

        (
            col2,
            col3,
            col4,
            col5,
            col6
        ) = ([*st.columns(3), *st.columns(2)] if PREVIEW_MODE else st.columns(5))

        # Média bugs/dia
        if (
            not df_bug.empty
            and
            COL_CRIADO in df_bug.columns
        ):

            media_data = (
                df_bug
                .groupby(
                    df_bug[
                        COL_CRIADO
                    ].dt.date
                )
                .size()
                .mean()
            )

            col2.metric(
                "📅 Média de Bugs Criados/Dia",
                round(
                    media_data,
                    2
                )
            )

        else:

            col2.metric(
                "📅 Média de Bugs Criados/Dia",
                "N/A"
            )

        # Simulado
        if (
            not df_bug.empty
            and
            COL_SIM_HOMOLOG
            in df_bug.columns
        ):

            sim_counts = (
                df_bug[
                    COL_SIM_HOMOLOG
                ]
                .value_counts()
            )

            col3.metric(
                "✅ Simulado em homologação (Sim)",
                sim_counts.get(
                    "Sim",
                    0
                )
            )

            col4.metric(
                "❌ Simulado em homologação (Não)",
                sim_counts.get(
                    "Não",
                    0
                )
            )

        else:

            col3.metric(
                "✅ Simulado em homologação (Sim)",
                0
            )

            col4.metric(
                "❌ Simulado em homologação (Não)",
                0
            )

        # Melhoria recente
        if COL_MELHORIA in df.columns:

            total_melhoria = 0

            if not df_bug.empty:

                total_melhoria = (
                    df_bug[
                        COL_MELHORIA
                    ] == "Sim"
                ).sum()

            col5.metric(
                "🛠 Bugs de Melhoria Recente (Sim)",
                total_melhoria
            )

        # BUG Interno
        if (
            COL_BUG_INTERNO in df.columns
            and
            not df_bug.empty
        ):

            total_interno_card = (
                df_bug[
                    COL_BUG_INTERNO
                ] == "Sim"
            ).sum()

            col6.metric(
                "🐞 BUG Interno (Sim)",
                int(
                    total_interno_card
                )
            )

        else:

            col6.metric(
                "🐞 BUG Interno (Sim)",
                0
            )

# ==============================
# Cards da coluna BUG
# ==============================
def calcular_resumo_bug(
    df,
    tipo_item_filter,
    df_escopo
):

    if tipo_item_filter not in ([TIPO_TAREFA], [TIPO_BUG]):
        return None

    if COL_BUG not in df.columns:
        return None

    if tipo_item_filter == [TIPO_TAREFA]:
        total_sim_tarefa = int((df[COL_BUG] == "Sim").sum())
        return [("BUG = Sim", total_sim_tarefa)], len(df) - total_sim_tarefa

    total_nao_bug = int((df[COL_BUG] == "Não").sum())
    tarefas = df_escopo[df_escopo[COL_TIPO] == TIPO_TAREFA]
    total_sim_tarefa = int((tarefas[COL_BUG] == "Sim").sum())
    return (
        [("BUG = Não", total_nao_bug),
         ("BUG = Sim (Tarefa)", total_sim_tarefa)],
        len(df) - total_nao_bug + total_sim_tarefa,
    )


def calcular_fluxo_bug(df: pd.DataFrame):
    """Compara os tipos no período filtrado, sem assumir status de correção."""
    if COL_TIPO not in df.columns:
        return 0, 0, None, 0
    criados = int((df[COL_TIPO] == TIPO_BUG).sum())
    testes = int((df[COL_TIPO] == TIPO_TESTE).sum())
    percentual = round(testes / criados * 100, 1) if criados else None
    diferenca = criados - testes
    return criados, testes, percentual, diferenca


def exportar_dados(
    df: pd.DataFrame
):

    section_title(
        "📋 Itens Filtrados (Detalhes)"
    )

    if df.empty:

        st.info(
            "Nenhum item corresponde aos filtros aplicados."
        )

        return

    cols = list(
        df.columns
    )

    cols_visiveis_default = [
        c
        for c in cols
        if not c.startswith("_")
    ]

    cols_visiveis = (
        st.multiselect(
            "Colunas visíveis na tabela",
            options=cols_visiveis_default,
            default=cols_visiveis_default
        )
    )

    # ==============================
    # AJUSTE VISUAL DA TABELA
    # ==============================
    # Mantém os dados originais em df.
    #
    # Cria somente uma cópia para
    # apresentação.
    #
    # Sprint vazia aparece em branco,
    # nunca "nan".
    df_visualizacao = (
        df[
            cols_visiveis
        ].copy()
    )

    if (
        COL_SPRINT
        in df_visualizacao.columns
    ):

        df_visualizacao[
            COL_SPRINT
        ] = (
            df_visualizacao[
                COL_SPRINT
            ]
            .fillna("")
        )

    st.dataframe(
        df_visualizacao,
        use_container_width=True
    )

    # ==============================
    # CSV
    # ==============================
    towrite_csv = BytesIO()

    df.to_csv(
        towrite_csv,
        index=False
    )

    towrite_csv.seek(0)

    st.download_button(
        "📥 Baixar CSV da Tabela Filtrada",
        data=towrite_csv,
        file_name="tabela_filtrada.csv",
        mime="text/csv"
    )

    # ==============================
    # Excel
    # ==============================
    towrite_excel = BytesIO()

    with pd.ExcelWriter(
        towrite_excel,
        engine="xlsxwriter"
    ) as writer:

        df.to_excel(
            writer,
            index=False,
            sheet_name="Itens Filtrados"
        )

    towrite_excel.seek(0)

    st.download_button(
        "📥 Baixar Excel da Tabela Filtrada",
        data=towrite_excel,
        file_name="tabela_filtrada.xlsx",
        mime=(
            "application/vnd."
            "openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )
    )


# ==============================
# Upload de arquivo ou dataset exemplo
# ==============================
uploaded_file = (
    (st.sidebar if PREVIEW_MODE else st).file_uploader(
        "📂 Escolha um arquivo Excel",
        type=["xlsx"]
    )
)

if (st.sidebar if PREVIEW_MODE else st).button("Atualizar dados do Drive"):
    st.session_state.pop("dados_drive", None)

if uploaded_file is None and "dados_drive" not in st.session_state:
    try:
        st.session_state["dados_drive"] = carregar_planilha_drive()
    except Exception as erro:
        st.warning(f"Não foi possível carregar a planilha do Drive: {erro}")

if uploaded_file is None and "dados_drive" in st.session_state:
    df = normalizar_dados(st.session_state["dados_drive"].copy())
    dashboard_title("Dashboard Retrospective: Dados para Retro (Drive)")

elif uploaded_file is not None:

    df = carregar_excel(
        uploaded_file
    )

    df = normalizar_dados(
        df
    )

    dashboard_title(
        f"🐛 Dashboard Retrospective: "
        f"{uploaded_file.name}"
    )

else:

    st.info(
        "Nenhum arquivo carregado. "
        "Usando dataset de exemplo."
    )

    df = pd.DataFrame({

        COL_TIPO: [
            TIPO_BUG,
            TIPO_TESTE,
            TIPO_BUG
        ],

        "Chave": [
            "ABC-1",
            "ABC-2",
            "ABC-3"
        ],

        "Resumo": [
            "Bug na tela X",
            "Teste de Bugs Y",
            "Bug crítico"
        ],

        COL_SPRINT: [
            "Sprint 1",
            "Sprint 1",
            "Sprint 2"
        ],

        COL_COMPONENTES: [
            "Frontend",
            "Backend",
            "API"
        ],

        COL_CRIADO: (
            pd.to_datetime(
                [
                    "2025-09-01",
                    "2025-09-02",
                    "2025-09-05"
                ]
            )
        ),

        COL_SIM_HOMOLOG: [
            "Sim",
            "Não",
            "Sim"
        ],

        COL_MELHORIA: [
            "Sim",
            "Não",
            "Sim"
        ],

        COL_BUG_INTERNO: [
            "Sim",
            "Não",
            "Sim"
        ],

        COL_BUG: [
            "Sim",
            "Não",
            "Sim"
        ]
    })

    df = normalizar_dados(
        df
    )

    dashboard_title(
        "🐛 Dashboard: Dataset de Exemplo"
    )


# ==============================
# Aplicar filtros
# ==============================
(
    filtered_df,
    top_n,
    tipo_item_filter,
    df_escopo
) = aplicar_filtros(
    df
)


# ==============================
# Flags de exibição
# ==============================

show_bug_only = (
    len(tipo_item_filter) == 1
    and
    tipo_item_filter[0]
    == TIPO_BUG
)


show_tipo_item_pie = (
    len(tipo_item_filter) > 1
    and COL_TIPO in filtered_df.columns
    and filtered_df[COL_TIPO].nunique() > 1
)


if PREVIEW_MODE:
    overview_tab, details_tab = st.tabs(["01  Panorama e tendências", "02  Dados e IA"])

with (overview_tab if PREVIEW_MODE else nullcontext()):
    # ==============================
    # Métricas gerais
    # ==============================
    plotar_metricas(
        filtered_df,
        show_bug_only,
        tipo_item_filter,
        df_escopo
    )


    # ==============================
    # Derivados
    # ==============================
    (
        df_bug,
        tipo_counts,
        df_comp,
        evol,
        df_sprint_count
    ) = preparar_derivados(
        filtered_df,
        top_n
    )


    # ==============================
    # Gráficos
    # ==============================

    # ==============================
    # Linha 1
    # ==============================
    if show_bug_only:

        colA, colB = (
            st.columns(2)
        )

        with colA:

            if (
                not df_bug.empty
                and
                COL_SIM_HOMOLOG
                in df_bug.columns
            ):

                sim_counts = (
                    df_bug[
                        COL_SIM_HOMOLOG
                    ]
                    .value_counts()
                    .reindex(
                        [
                            "Sim",
                            "Não"
                        ],
                        fill_value=0
                    )
                )

                fig_simulado = (
                    px.pie(
                        names=sim_counts.index,
                        values=sim_counts.values,
                        title=(
                            "Bugs Simulados "
                            "em Homologação"
                        ),
                        color=sim_counts.index,
                        color_discrete_map={
                            "Sim": "green",
                            "Não": "red"
                        }
                    )
                )

                fig_simulado.update_layout(
                    template="plotly_white"
                )

                dashboard_chart(
                    fig_simulado,
                    use_container_width=True
                )

        with colB:

            if (
                COL_BUG_INTERNO
                in filtered_df.columns
                and
                not df_bug.empty
            ):

                total_itens = (
                    df_bug.shape[0]
                )

                total_interno = (
                    df_bug[
                        COL_BUG_INTERNO
                    ] == "Sim"
                ).sum()

                percentual_interno = (
                    round(
                        (
                            total_interno
                            /
                            total_itens
                        )
                        * 100,
                        2
                    )
                    if total_itens > 0
                    else 0
                )

                if not PREVIEW_MODE:
                    st.subheader(
                        "📊 BUG Interno vs Total de Bugs"
                    )

                df_comp_interno = (
                    pd.DataFrame({
                        "Categoria": [
                            "BUGS captados internamente",
                            "Demais bugs"
                        ],
                        "Total": [
                            int(
                                total_interno
                            ),
                            int(
                                max(
                                    total_itens
                                    -
                                    total_interno,
                                    0
                                )
                            )
                        ]
                    })
                )

                fig_interno = px.pie(
                    df_comp_interno,
                    names="Categoria",
                    values="Total",
                    title=(
                        "Comparativo: "
                        "BUG Interno (Sim) "
                        "x Total de Bugs"
                    )
                )

                fig_interno.update_layout(
                    template="plotly_white"
                )

                dashboard_chart(
                    fig_interno,
                    use_container_width=True
                )

                if PREVIEW_MODE:
                    st.markdown(
                        '<div class="dash-chart-summary">'
                        f'<strong>{percentual_interno}%</strong>'
                        f'<span>BUG interno · {int(total_interno)} de {total_itens} bugs</span>'
                        '</div>', unsafe_allow_html=True
                    )
                else:
                    st.metric(
                        "BUG Interno (%)",
                        f"{percentual_interno}%"
                    )

                    st.info(
                        f"Do total de itens "
                        f"{total_itens}, "
                        f"{int(total_interno)} "
                        f"são BUGS captados "
                        f"internamente "
                        f"({percentual_interno}%)."
                    )

    # ==============================
    # Top N Componentes
    # ==============================
    section_title(
        f"📊 Top {top_n} Componentes "
        f"que mais apresentaram problemas"
    )

    if not df_comp.empty:

        fig_comp = px.bar(
            x=df_comp.values[::-1],
            y=df_comp.index[::-1],
            orientation="h",
            labels={
                "x": "Quantidade",
                "y": "Componente"
            },
            title=(
                f"Top {top_n} Componentes"
            )
        )

        fig_comp.update_layout(
            template="plotly_white"
        )

        if PREVIEW_MODE:
            fig_comp.update_layout(
                title_text="", xaxis_title_text="", yaxis_title_text=""
            )

        dashboard_chart(
            fig_comp,
            use_container_width=True
        )

    else:

        st.info(
            "Sem dados para Top Componentes."
        )


    # ==============================
    # Evolução de Bugs
    # ==============================
    if (
        show_bug_only
        and
        not evol.empty
    ):

        fig_evol = px.line(
            evol,
            x=COL_CRIADO,
            y=[
                "Total",
                "Média Móvel (7d)"
            ],
            markers=True,
            labels={
                "value": "Quantidade",
                "variable": "Métrica"
            },
            title="Evolução de Bugs Criados"
        )

        fig_evol.update_layout(
            template="plotly_white"
        )

        dashboard_chart(
            fig_evol,
            use_container_width=True
        )


    # ==============================
    # Bugs criados x Testes de Bugs
    # ==============================
    if {TIPO_BUG, TIPO_TESTE}.issubset(set(tipo_item_filter)):
        criados, testes, percentual, diferenca = calcular_fluxo_bug(filtered_df)

        df_fluxo = pd.DataFrame({
            "Categoria": ["Bugs criados", "Testes de Bugs"],
            "Total": [criados, testes],
        })
        fig_fluxo = px.bar(
            df_fluxo,
            x="Categoria",
            y="Total",
            color="Categoria",
            text="Total",
            color_discrete_map={
                "Bugs criados": "#db618c",
                "Testes de Bugs": "#7147dc",
            },
            title="Bugs criados x Testes de Bugs",
            labels={"Total": "Quantidade", "Categoria": ""},
        )
        fig_fluxo.update_traces(textposition="outside", cliponaxis=False)
        fig_fluxo.update_layout(template="plotly_white", showlegend=False)
        if PREVIEW_MODE:
            fig_fluxo.update_layout(title_text="")
        dashboard_chart(fig_fluxo, use_container_width=True)

        col_criados, col_testes, col_percentual, col_diferenca = st.columns(4)
        col_criados.metric("Bugs criados", criados)
        col_testes.metric("Testes de Bugs", testes)
        col_percentual.metric(
            "Testes / Bugs criados",
            f"{percentual:.1f}%" if percentual is not None else "N/A",
        )
        col_diferenca.metric("Diferença (criados − testes)", f"{diferenca:+d}")
        st.caption(
            "Teste de Bugs é uma aproximação das correções. A diferença compara "
            "contagens do período; para medir a fila real são necessários o saldo "
            "inicial e a confirmação de quais bugs foram corrigidos."
        )


    # ==============================
    # Itens por Sprint
    # ==============================
    section_title(
        "📊 Itens por Sprint (filtrados)"
    )

    if not df_sprint_count.empty:

        sprints = sorted(
            df_sprint_count[
                COL_SPRINT
            ]
            .dropna()
            .unique(),
            key=_extrair_numero
        )

        fig_sprint = px.bar(
            df_sprint_count,
            x=COL_SPRINT,
            y="Total",
            color=COL_TIPO,
            barmode="group",
            labels={
                "Total": "Quantidade",
                COL_SPRINT: "Sprint",
                COL_TIPO: "Tipo de item"
            },
            title=(
                "Contagem de Itens por Sprint"
            ),
            color_discrete_map={
                TIPO_BUG: "red",
                TIPO_TESTE: "green"
            },
            category_orders={
                COL_SPRINT: sprints
            }
        )

        fig_sprint.update_layout(
            template="plotly_white"
        )

        dashboard_chart(
            fig_sprint,
            use_container_width=True
        )

    else:

        st.info(
            "Nenhum item encontrado "
            "para as Sprints filtradas."
        )


    # ==============================
    # Itens por Tipo
    # ==============================
    if show_tipo_item_pie:

        section_title(
            "📈 Itens por Tipo de item"
        )

        if not tipo_counts.empty:

            fig_tipo = px.pie(
                names=tipo_counts.index,
                values=tipo_counts.values,
                title=(
                    "Total de Itens "
                    "por Tipo de item"
                )
            )

            fig_tipo.update_layout(
                template="plotly_white"
            )

            dashboard_chart(
                fig_tipo,
                use_container_width=True
            )

        else:

            st.info(
                "Sem dados para Tipo de item."
            )


    # ==============================
    # Tabela e exportação

with (details_tab if PREVIEW_MODE else nullcontext()):
    # ==============================
    exportar_dados(
        filtered_df
    )


    # ==============================
    # Análise IA
    # ==============================
    section_title("🧠 Análise Inteligente para Sprint Retrospective")

    st.markdown(
        """
        A análise utiliza os dados atualmente filtrados no dashboard e busca
        identificar tendências, riscos, possíveis gargalos de qualidade e
        oportunidades de melhoria para discussão na Sprint Retrospective.
        """
    )


    # ==============================
    # Configuração do modelo
    # ==============================
    col_modelo, col_profundidade = st.columns(2)

    with col_modelo:

        modelo_ia_label = st.selectbox(
            "Modelo de análise",
            options=[
                "GPT-5.6 Terra - Equilíbrio entre qualidade e custo",
                "GPT-5.6 Sol - Máxima qualidade de análise"
            ],
            index=0
        )

    with col_profundidade:

        profundidade_ia = st.selectbox(
            "Profundidade da análise",
            options=[
                "Equilibrada",
                "Profunda",
                "Muito profunda"
            ],
            index=1
        )


    if modelo_ia_label.startswith("GPT-5.6 Sol"):
        MODELO_IA = "gpt-5.6-sol"
    else:
        MODELO_IA = "gpt-5.6-terra"


    if profundidade_ia == "Equilibrada":

        REASONING_EFFORT = "medium"

    elif profundidade_ia == "Muito profunda":

        REASONING_EFFORT = "xhigh"

    else:

        REASONING_EFFORT = "high"


    # ==============================
    # Funções auxiliares para IA
    # ==============================
    def _percentual_ia(parte, total):

        if total == 0:
            return 0

        return round(
            (parte / total) * 100,
            2
        )


    def _contagem_sim_nao_ia(
        dataframe,
        coluna
    ):

        if (
            coluna not in dataframe.columns
            or dataframe.empty
        ):

            return {
                "Sim": 0,
                "Não": 0,
                "Sem classificação": 0,
                "Cobertura (%)": 0
            }

        serie = dataframe[
            coluna
        ]

        total_sim = int(
            (
                serie == "Sim"
            ).sum()
        )

        total_nao = int(
            (
                serie == "Não"
            ).sum()
        )

        total_classificado = (
            total_sim
            +
            total_nao
        )

        total_dataframe = (
            dataframe.shape[0]
        )

        sem_classificacao = max(
            total_dataframe
            -
            total_classificado,
            0
        )

        cobertura = _percentual_ia(
            total_classificado,
            total_dataframe
        )

        return {
            "Sim": total_sim,
            "Não": total_nao,
            "Sem classificação": sem_classificacao,
            "Cobertura (%)": cobertura
        }


    def _top_componentes_ia(
        dataframe,
        limite=10
    ):

        if dataframe.empty:
            return {}

        componentes = pd.Series([

            componente

            for lista
            in dataframe.get(
                "_componentes_lista",
                pd.Series(
                    [[]]
                    * len(dataframe)
                )
            ).tolist()

            for componente
            in lista

        ])

        if componentes.empty:
            return {}

        return (
            componentes
            .value_counts()
            .head(limite)
            .to_dict()
        )


    def _componentes_por_tipo_ia(
        dataframe,
        limite=5
    ):

        resultado = {}

        if (
            dataframe.empty
            or
            COL_TIPO not in dataframe.columns
        ):

            return resultado

        tipos = (
            dataframe[
                COL_TIPO
            ]
            .dropna()
            .unique()
        )

        for tipo in tipos:

            df_tipo = dataframe[
                dataframe[
                    COL_TIPO
                ] == tipo
            ]

            top_componentes = (
                _top_componentes_ia(
                    df_tipo,
                    limite
                )
            )

            if top_componentes:

                resultado[
                    str(tipo)
                ] = top_componentes

        return resultado


    def _evolucao_semanal_ia(
        dataframe
    ):

        if (
            dataframe.empty
            or
            COL_CRIADO not in dataframe.columns
        ):

            return {}

        df_temporal = dataframe[
            dataframe[
                COL_CRIADO
            ].notna()
        ].copy()

        if df_temporal.empty:
            return {}

        # Semana iniciando na segunda-feira
        df_temporal[
            "_semana_ia"
        ] = (
            df_temporal[
                COL_CRIADO
            ]
            .dt
            .to_period("W-SUN")
            .apply(
                lambda periodo:
                periodo.start_time.strftime(
                    "%d/%m/%Y"
                )
            )
        )

        if COL_TIPO in df_temporal.columns:

            semanal = (
                df_temporal
                .groupby(
                    [
                        "_semana_ia",
                        COL_TIPO
                    ]
                )
                .size()
                .unstack(
                    fill_value=0
                )
            )

            # Mantém somente as últimas
            # 12 semanas do período filtrado
            semanal = (
                semanal
                .tail(12)
            )

            return (
                semanal
                .to_dict(
                    orient="index"
                )
            )

        semanal = (
            df_temporal
            .groupby(
                "_semana_ia"
            )
            .size()
            .tail(12)
        )

        return (
            semanal
            .to_dict()
        )


    def _amostra_tickets_ia(
        dataframe,
        limite=80
    ):

        if dataframe.empty:
            return "Nenhum ticket disponível."

        df_amostra = (
            dataframe.copy()
        )

        # Ordena pelos mais recentes
        if COL_CRIADO in df_amostra.columns:

            df_amostra = (
                df_amostra
                .sort_values(
                    COL_CRIADO,
                    ascending=False
                )
            )

        partes_amostra = []

        # ==============================
        # Prioridade 1:
        # registros classificados
        # como BUG = Sim
        # ==============================
        if COL_BUG in df_amostra.columns:

            df_bug_sim = df_amostra[
                df_amostra[
                    COL_BUG
                ] == "Sim"
            ].head(30)

            partes_amostra.append(
                df_bug_sim
            )

        # ==============================
        # Prioridade 2:
        # tickets do tipo Bug
        # ==============================
        if COL_TIPO in df_amostra.columns:

            df_tipo_bug = df_amostra[
                df_amostra[
                    COL_TIPO
                ] == TIPO_BUG
            ].head(30)

            partes_amostra.append(
                df_tipo_bug
            )

        # ==============================
        # Prioridade 3:
        # itens recentes em geral
        # ==============================
        partes_amostra.append(
            df_amostra.head(40)
        )

        amostra = pd.concat(
            partes_amostra,
            ignore_index=False
        )

        # Remove duplicidades
        if "Chave" in amostra.columns:

            amostra = (
                amostra
                .drop_duplicates(
                    subset=[
                        "Chave"
                    ]
                )
            )

        else:

            amostra = (
                amostra
                .drop_duplicates()
            )

        amostra = (
            amostra
            .head(limite)
        )

        linhas = []

        for _, row in amostra.iterrows():

            chave = (
                str(
                    row.get(
                        "Chave",
                        ""
                    )
                )
            )

            tipo = (
                str(
                    row.get(
                        COL_TIPO,
                        ""
                    )
                )
            )

            resumo = (
                str(
                    row.get(
                        "Resumo",
                        ""
                    )
                )
            )

            componentes = (
                str(
                    row.get(
                        COL_COMPONENTES,
                        ""
                    )
                )
            )

            sprint = row.get(
                COL_SPRINT,
                ""
            )

            if pd.isna(sprint):
                sprint = ""

            bug_classificacao = (
                str(
                    row.get(
                        COL_BUG,
                        ""
                    )
                )
                if COL_BUG in amostra.columns
                else ""
            )

            bug_interno = (
                str(
                    row.get(
                        COL_BUG_INTERNO,
                        ""
                    )
                )
                if COL_BUG_INTERNO
                in amostra.columns
                else ""
            )

            simulado_homolog = (
                str(
                    row.get(
                        COL_SIM_HOMOLOG,
                        ""
                    )
                )
                if COL_SIM_HOMOLOG
                in amostra.columns
                else ""
            )

            melhoria = (
                str(
                    row.get(
                        COL_MELHORIA,
                        ""
                    )
                )
                if COL_MELHORIA
                in amostra.columns
                else ""
            )

            linhas.append(
                f"- {chave} | "
                f"Tipo: {tipo} | "
                f"Resumo: {resumo} | "
                f"Componentes: {componentes} | "
                f"Sprint: {sprint} | "
                f"BUG: {bug_classificacao} | "
                f"BUG Interno: {bug_interno} | "
                f"Simulado homologação: {simulado_homolog} | "
                f"Melhoria recente: {melhoria}"
            )

        return "\n".join(
            linhas
        )


    def preparar_contexto_retro_ia(
        df_filtered
    ):

        total_itens = int(
            df_filtered.shape[0]
        )

        # ==============================
        # Período analisado
        # ==============================
        periodo_inicio = "Não disponível"
        periodo_fim = "Não disponível"
        dias_com_registro = 0

        if COL_CRIADO in df_filtered.columns:

            datas_validas = (
                df_filtered[
                    COL_CRIADO
                ]
                .dropna()
            )

            if not datas_validas.empty:

                periodo_inicio = (
                    datas_validas
                    .min()
                    .strftime(
                        "%d/%m/%Y"
                    )
                )

                periodo_fim = (
                    datas_validas
                    .max()
                    .strftime(
                        "%d/%m/%Y"
                    )
                )

                dias_com_registro = int(
                    datas_validas
                    .dt
                    .date
                    .nunique()
                )

        # ==============================
        # Tipos de item
        # ==============================
        if COL_TIPO in df_filtered.columns:

            tipo_counts = (
                df_filtered[
                    COL_TIPO
                ]
                .value_counts()
            )

            tipos_quantidade = (
                tipo_counts
                .to_dict()
            )

            tipos_percentual = {

                str(tipo):
                    _percentual_ia(
                        int(quantidade),
                        total_itens
                    )

                for tipo, quantidade
                in tipo_counts.items()
            }

        else:

            tipos_quantidade = {}
            tipos_percentual = {}

        # ==============================
        # Bugs
        # ==============================
        if COL_TIPO in df_filtered.columns:

            bugs = df_filtered[
                df_filtered[
                    COL_TIPO
                ] == TIPO_BUG
            ]

            testes_bug = df_filtered[
                df_filtered[
                    COL_TIPO
                ] == TIPO_TESTE
            ]

        else:

            bugs = (
                df_filtered.iloc[0:0]
            )

            testes_bug = (
                df_filtered.iloc[0:0]
            )

        total_bugs = int(
            bugs.shape[0]
        )

        total_testes_bug = int(
            testes_bug.shape[0]
        )

        relacao_teste_bug = (
            round(
                total_testes_bug
                /
                total_bugs,
                2
            )
            if total_bugs > 0
            else 0
        )

        # ==============================
        # Simulado em homologação
        # ==============================
        homologacao = (
            _contagem_sim_nao_ia(
                bugs,
                COL_SIM_HOMOLOG
            )
        )

        # ==============================
        # Melhoria recente
        # ==============================
        melhoria_recente = (
            _contagem_sim_nao_ia(
                bugs,
                COL_MELHORIA
            )
        )

        # ==============================
        # BUG Interno
        # ==============================
        bug_interno = (
            _contagem_sim_nao_ia(
                bugs,
                COL_BUG_INTERNO
            )
        )

        # ==============================
        # Nova coluna BUG
        # Considera todos os itens
        # atualmente filtrados
        # ==============================
        classificacao_bug = (
            _contagem_sim_nao_ia(
                df_filtered,
                COL_BUG
            )
        )

        # ==============================
        # Indicadores adicionais
        # ==============================
        bugs_nao_simulados = (
            homologacao[
                "Não"
            ]
        )

        percentual_bugs_nao_simulados = (
            _percentual_ia(
                bugs_nao_simulados,
                total_bugs
            )
        )

        bugs_melhoria_sim = (
            melhoria_recente[
                "Sim"
            ]
        )

        percentual_melhoria_recente = (
            _percentual_ia(
                bugs_melhoria_sim,
                total_bugs
            )
        )

        bugs_internos_sim = (
            bug_interno[
                "Sim"
            ]
        )

        percentual_bug_interno = (
            _percentual_ia(
                bugs_internos_sim,
                total_bugs
            )
        )

        # ==============================
        # Sprints
        # ==============================
        sprints = {}

        if COL_SPRINT in df_filtered.columns:

            sprint_valida = (
                df_filtered[
                    COL_SPRINT
                ]
                .dropna()
            )

            if not sprint_valida.empty:

                sprints = (
                    sprint_valida
                    .value_counts()
                    .to_dict()
                )

        # ==============================
        # Componentes
        # ==============================
        top_componentes = (
            _top_componentes_ia(
                df_filtered,
                10
            )
        )

        componentes_por_tipo = (
            _componentes_por_tipo_ia(
                df_filtered,
                5
            )
        )

        # ==============================
        # Evolução semanal
        # ==============================
        evolucao_semanal = (
            _evolucao_semanal_ia(
                df_filtered
            )
        )

        # ==============================
        # Amostra qualitativa
        # ==============================
        amostra_tickets = (
            _amostra_tickets_ia(
                df_filtered,
                limite=80
            )
        )

        contexto = f"""
    DADOS DA RETROSPECTIVA

    PERÍODO
    - Início: {periodo_inicio}
    - Fim: {periodo_fim}
    - Dias com registros: {dias_com_registro}
    - Total de itens considerados: {total_itens}

    DISTRIBUIÇÃO DOS TIPOS DE ITEM
    Quantidade:
    {tipos_quantidade}

    Percentual sobre o total:
    {tipos_percentual}

    INDICADORES RELACIONADOS A BUGS
    - Total de itens do tipo Bug: {total_bugs}
    - Total de Teste de Bugs: {total_testes_bug}
    - Relação Teste de Bugs / Bug: {relacao_teste_bug}

    SIMULADO EM HOMOLOGAÇÃO - APENAS TIPO BUG
    {homologacao}

    - Bugs marcados como Não em Simulado em homologação:
      {bugs_nao_simulados}

    - Percentual desses Bugs sobre o total de Bugs:
      {percentual_bugs_nao_simulados}%

    BUG DE MELHORIA RECENTE - APENAS TIPO BUG
    {melhoria_recente}

    - Percentual Bug de melhoria recente = Sim:
      {percentual_melhoria_recente}%

    BUG INTERNO - APENAS TIPO BUG
    {bug_interno}

    - Percentual BUG Interno = Sim:
      {percentual_bug_interno}%

    CLASSIFICAÇÃO DA NOVA COLUNA "BUG"
    Considerando todos os itens filtrados:
    {classificacao_bug}

    SPRINTS
    Valores vazios foram desconsiderados somente nesta distribuição:
    {sprints}

    TOP 10 COMPONENTES
    Um ticket com múltiplos componentes é contabilizado em cada componente:
    {top_componentes}

    TOP COMPONENTES POR TIPO DE ITEM
    {componentes_por_tipo}

    EVOLUÇÃO SEMANAL DOS ITENS
    Últimas 12 semanas disponíveis dentro do período filtrado:
    {evolucao_semanal}

    AMOSTRA QUALITATIVA DE TICKETS
    A amostra abaixo possui no máximo 80 registros.
    Ela prioriza itens BUG = Sim, itens do tipo Bug
    e tickets recentes.

    A amostra serve para identificação qualitativa de temas.
    Não deve ser usada sozinha para concluir frequência estatística.

    {amostra_tickets}
    """

        return contexto


    def gerar_analise_ia(
        df_filtered
    ):

        if df_filtered.empty:

            return (
                "Sem dados para análise IA."
            )

        api_key = obter_chave_openai()

        if not api_key:

            return (
                "A chave OPENAI_API_KEY "
                "não foi configurada."
            )

        contexto = (
            preparar_contexto_retro_ia(
                df_filtered
            )
        )

        # ==============================
        # Instruções permanentes da IA
        # ==============================
        instrucoes = """
    Você atua como um Analista Sênior de Qualidade de Software,
    Quality Engineering e melhoria contínua.

    Sua função é auxiliar um Analista de Testes e Qualidade na
    preparação de uma Sprint Retrospective.

    Você receberá indicadores quantitativos e uma amostra de tickets
    de um produto de software.

    Sua análise deve ser adequada para apresentação em reunião com
    QA, Desenvolvimento, Produto, Suporte e liderança técnica.

    REGRAS IMPORTANTES

    1. Trabalhe exclusivamente com os dados fornecidos.

    2. Nunca invente números, causas, acontecimentos ou relações que
    não sejam sustentadas pelos dados.

    3. Diferencie claramente:
       - fato observado;
       - interpretação;
       - hipótese que merece investigação.

    4. Correlação não significa causa.
    Não declare causa-raiz apenas porque determinado componente
    possui mais bugs.

    5. Quando uma informação não estiver disponível ou tiver baixa
    cobertura, mencione essa limitação.

    6. Não trate automaticamente "Teste de Bugs" como bug corrigido.
    Apresente a relação entre Bugs e Teste de Bugs como um indicador,
    a menos que os dados fornecidos comprovem outra interpretação.

    7. Considere especialmente os seguintes sinais de qualidade:
       - concentração de problemas em componentes;
       - bugs não simulados em homologação;
       - bugs associados a melhorias recentes;
       - bugs captados internamente;
       - itens classificados com BUG = Sim;
       - crescimento ou redução dos problemas ao longo do tempo;
       - recorrência de assuntos nos resumos dos tickets;
       - concentração por Sprint;
       - possíveis áreas de regressão;
       - padrões entre Bugs, Tarefas, Análises e Teste de Bugs.

    8. A amostra de tickets é qualitativa.
    Não use a quantidade de ocorrências da amostra para substituir
    as métricas agregadas.

    9. Evite recomendações genéricas como:
       "melhorar os testes",
       "aumentar a cobertura"
    ou
       "ter mais atenção".

    Sempre transforme recomendações em ações concretas e
    mensuráveis.

    10. Escreva em português do Brasil.

    11. O texto deve parecer uma análise realizada por um
    profissional de QA para uma Retrospective, não uma resposta
    genérica de chatbot.

    12. Sempre utilize números e percentuais disponíveis para
    sustentar os principais argumentos.
    """

        # ==============================
        # Solicitação específica
        # ==============================
        prompt = f"""
    Prepare uma análise de qualidade para apresentação em uma
    Sprint Retrospective utilizando os dados abaixo.

    {contexto}

    ESTRUTURA OBRIGATÓRIA DA RESPOSTA

    ## 1. Resumo Executivo

    Comece com 4 a 6 pontos realmente relevantes para a reunião.

    Priorize:
    - mudanças importantes;
    - concentração de problemas;
    - indicadores preocupantes;
    - sinais positivos;
    - assuntos que merecem discussão.

    Sempre sustente os pontos com números quando possível.


    ## 2. Panorama da Qualidade

    Explique a composição dos itens no período.

    Analise:
    - Bugs;
    - Teste de Bugs;
    - Tarefas;
    - Análises;
    - Return Bug;
    - Return Sub-task;
    - outros tipos presentes.

    Não apenas repita os números.
    Explique o que a distribuição pode indicar sobre o período.


    ## 3. Indicadores de Bugs

    Avalie:

    - quantidade de Bugs;
    - relação Teste de Bugs / Bugs;
    - BUG = Sim e BUG = Não;
    - cobertura da classificação BUG;
    - BUG Interno;
    - Bug de melhoria recente;
    - Simulado em homologação.

    Destaque indicadores que merecem acompanhamento.


    ## 4. Efetividade da Homologação e Risco de Escape

    Analise especificamente os Bugs com:

    Simulado em homologação = Não.

    Discuta o que esse indicador pode significar para o processo
    de QA.

    Não declare falha de QA automaticamente.

    Apresente possíveis hipóteses como:

    - cenário não coberto;
    - regressão indireta;
    - diferença entre ambientes;
    - combinação de configurações;
    - integração externa;
    - dados específicos;
    - comportamento difícil de reproduzir.

    Somente utilize essas possibilidades como hipóteses,
    não como fatos.


    ## 5. Impacto de Melhorias Recentes

    Avalie os Bugs classificados como:

    Bug de melhoria recente = Sim.

    Analise se esse número sugere necessidade de:

    - regressão direcionada;
    - revisão de impacto;
    - melhoria na estratégia de testes;
    - validação de áreas relacionadas;
    - acompanhamento pós-release.

    Novamente, diferencie evidência de hipótese.


    ## 6. Componentes com Maior Incidência

    Analise o Top Componentes.

    Para os componentes mais representativos:

    - informe quantidade;
    - compare sua participação;
    - identifique se aparecem em diferentes tipos de item;
    - indique possíveis áreas de atenção.

    Considere corretamente que um ticket pode possuir
    mais de um componente.


    ## 7. Padrões Encontrados nos Tickets

    Utilize os resumos dos tickets da amostra para procurar
    temas qualitativos recorrentes.

    Exemplos:

    - WhatsApp;
    - Chat;
    - Email;
    - Portal Cliente;
    - Relatórios;
    - automações;
    - integrações;
    - inventário;
    - acesso remoto;
    - IA;
    - permissões;
    - filtros;
    - performance;
    - regressões de interface.

    Não fique limitado a essa lista.

    Agrupe assuntos semelhantes quando fizer sentido.

    Para cada padrão relevante informe:

    Tema
    Evidências observadas
    Possível impacto
    Hipótese para investigação


    ## 8. Tendência Temporal

    Analise a evolução semanal.

    Identifique:

    - crescimento;
    - redução;
    - picos;
    - períodos atípicos;
    - mudança na composição dos tipos de item.

    Não invente explicações para os picos.

    Quando houver um pico, indique quais perguntas devem ser
    investigadas pela equipe.


    ## 9. Pontos Positivos

    Identifique também sinais positivos.

    Por exemplo:

    - redução de bugs;
    - maior quantidade de problemas captados internamente;
    - maior simulação em homologação;
    - redução de regressões;
    - estabilização de determinados componentes.

    Só apresente um ponto positivo quando os dados sustentarem
    essa interpretação.


    ## 10. Riscos para a Próxima Sprint

    Liste no máximo 5 riscos.

    Para cada risco utilize:

    **Risco:**
    **Evidência:**
    **Impacto possível:**
    **O que acompanhar:**


    ## 11. Recomendações para QA

    Crie recomendações diretamente aplicáveis ao processo de
    Qualidade.

    Priorize ações como:

    - regressão orientada pelos componentes mais incidentes;
    - criação de cenários adicionais;
    - melhoria de análise de impacto;
    - automação de cenários recorrentes;
    - revisão de cobertura;
    - monitoramento de áreas instáveis;
    - testes de integração;
    - testes exploratórios;
    - critérios de aceite;
    - observabilidade.

    Não recomende tudo.

    Escolha somente as ações justificadas pelos dados.


    ## 12. Plano de Ação Sugerido

    Monte uma tabela Markdown:

    | Prioridade | Ação | Evidência que motivou | Responsável sugerido | Métrica de acompanhamento |

    Utilize prioridades:

    Alta
    Média
    Baixa

    O responsável deve ser um papel, não uma pessoa:

    QA
    Desenvolvimento
    Produto
    Suporte
    DevOps
    QA + Desenvolvimento
    Produto + QA


    ## 13. Métricas para acompanhar na próxima Sprint

    Sugira entre 4 e 7 indicadores mensuráveis.

    Dê preferência a métricas que possam ser comparadas entre
    Sprints.

    Exemplos:

    - Bugs criados;
    - Bugs não simulados em homologação;
    - Bugs de melhoria recente;
    - BUG Interno;
    - distribuição por componente;
    - Return Bugs;
    - relação Teste de Bugs / Bug.


    ## 14. Perguntas para levar à Retrospective

    Crie entre 5 e 8 perguntas objetivas que o Analista de QA
    possa fazer à equipe.

    As perguntas devem surgir dos dados encontrados.

    Evite perguntas genéricas.


    ## 15. Conclusão para apresentação

    Finalize com um texto de aproximadamente 1 a 2 minutos de fala.

    Esse texto deve ser escrito como se o Analista de Qualidade
    estivesse apresentando os resultados verbalmente durante a
    Sprint Retrospective.

    Use linguagem profissional, simples e objetiva.

    Não diga que a análise foi produzida por IA.
    """

        try:

            client = OpenAI(
                api_key=api_key
            )

            response = (
                client.responses.create(
                    model=MODELO_IA,

                    instructions=instrucoes,

                    input=prompt,

                    reasoning={
                        "effort":
                            REASONING_EFFORT
                    },

                    max_output_tokens=6000,

                    # A análise é independente a cada execução.
                    store=False
                )
            )

            return (
                response.output_text
            )

        except Exception as e:

            return (
                "Erro ao gerar análise IA: "
                f"{e}"
            )


    # ==============================
    # Execução da análise
    # ==============================
    if st.button(
        "🔎 Gerar análise para Retrospective",
        type="primary"
    ):

        with st.spinner(
            "Analisando indicadores de qualidade, "
            "tendências e padrões dos tickets..."
        ):

            analise = (
                gerar_analise_ia(
                    filtered_df
                )
            )

        st.markdown(
            analise
        )
