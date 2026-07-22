"""
Gerador de dados sintéticos SIGOR-MTR (CETESB/SP)
--------------------------------------------------
Baseado no "Manual de Integração Web Service SIGOR-MTR v1.15".

Os códigos de domínio (classes, unidades, tratamentos, estados físicos,
acondicionamentos, códigos IBAMA) seguem os valores reais documentados nas
APIs 2 a 9. Os MTRs em si são HIPOTÉTICOS - nenhum dado real é utilizado.

As regras de negócio do manual são respeitadas na geração:
  - marDensidade obrigatório quando unidade = Litro ou M3
  - marNumeroONU / marClasseRisco / marNomeEmbarque / greCodigo para perigosos
  - Residuo 200304 (lodo de fossa) -> sempre LIQUIDO
  - Residuo 200121(*) (lampadas) -> sempre em Unidade
  - RSS e 200132 -> sempre Quilograma ou Litro
  - marJustificativa obrigatoria quando quantidade recebida diverge da expedida
  - seuCodigo unico, max 30 caracteres
  - placaVeiculo sem hifen, max 7 caracteres

Saida: CSVs em modelo estrela, prontos para o Power BI.
"""

import random
import unicodedata
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

SEED = 42
N_MTR = 1200
DATA_INICIO = datetime(2024, 1, 1)
DATA_FIM = datetime(2025, 12, 31)
OUT = "data"

random.seed(SEED)
np.random.seed(SEED)

# ---------------------------------------------------------------------------
# 1. TABELAS DE DOMINIO (API 2 a 9 do manual)
# ---------------------------------------------------------------------------

CLASSES = [
    (1, "CLASSE I"), (2, "CLASSE II A"), (3, "CLASSE II B"),
    (11, "CLASSE A (RCC)"), (12, "CLASSE B (RCC)"),
    (13, "CLASSE C (RCC)"), (14, "CLASSE D (RCC)"),
    (21, "GRUPO A1 (RSS)"), (22, "GRUPO A2 (RSS)"), (23, "GRUPO A3 (RSS)"),
    (24, "GRUPO B (RSS)"), (25, "GRUPO D (RSS)"), (26, "GRUPO E (RSS)"),
    (42, "CLASSE II A - NAO INERTE"), (43, "CLASSE II B - INERTE"),
]

UNIDADES = [
    (1, "Quilograma", "KG"), (3, "Tonelada", "TON"),
    (20, "M3", "M3"), (21, "Litro", "Lt"), (22, "Unidade", "UN"),
]

TRATAMENTOS = [
    (4, "Aterro Residuos Classe I"),
    (17, "Aterro Residuos Classes IIA e IIB"),
    (23, "Reciclagem"),
    (24, "Coprocessamento"),
    (25, "Incineracao"),
    (26, "Autoclave"),
    (27, "Rerrefino"),
    (28, "Compostagem"),
    (29, "Blendagem"),
    (30, "Aterro Sanitario"),
]

ESTADOS_FISICOS = [
    (1, "SEMISSOLIDO"), (2, "LIQUIDO"), (3, "GASOSO"), (4, "SOLIDO"),
]

ACONDICIONAMENTOS = [
    (3, "CONTEINER"), (4, "CACAMBA ABERTA"), (14, "BOMBONA PLASTICA"),
    (21, "CAIXA"), (26, "TAMBOR METALICO"), (27, "BIG BAG"),
    (28, "TANQUE"), (29, "SACO PLASTICO"), (30, "A GRANEL"),
]

# Acondicionamentos validos por estado fisico (regra da API 9)
ACOND_POR_ESTADO = {
    1: [3, 26, 27, 28, 21],
    2: [14, 26, 28, 3],
    3: [3, 28],
    4: [4, 21, 27, 29, 30, 3, 26],
}

# Residuos: (codigo IBAMA, descricao, categoria, classes validas - API 8)
RESIDUOS = [
    ("010101",    "Residuos da extracao de minerios metalicos", "Industrial", [2, 42, 43]),
    ("010102",    "Residuos da extracao de minerios nao metalicos", "Industrial", [2, 42, 43]),
    ("060102(*)", "Acido cloridrico", "Perigoso", [1]),
    ("060103(*)", "Acido fluoridrico", "Perigoso", [1]),
    ("080111(*)", "Residuos de tintas e vernizes com solventes", "Perigoso", [1]),
    ("120109(*)", "Emulsoes e solucoes de maquinagem sem halogeneos", "Perigoso", [1]),
    ("130205(*)", "Oleos minerais nao clorados de motor", "Perigoso", [1]),
    ("150110(*)", "Embalagens contaminadas", "Perigoso", [1]),
    ("150102",    "Embalagens de plastico", "Reciclavel", [2, 42, 43]),
    ("150101",    "Embalagens de papel e cartao", "Reciclavel", [2, 42, 43]),
    ("160601(*)", "Baterias de chumbo", "Perigoso", [1]),
    ("170101",    "Betao (concreto)", "RCC", [11, 43]),
    ("170201",    "Madeira", "RCC", [12, 2]),
    ("170405",    "Ferro e aco", "RCC", [11, 43]),
    ("170504",    "Solos e rochas", "RCC", [11, 43]),
    ("170605(*)", "Materiais de construcao com amianto", "RCC", [1, 13]),
    ("180101(*)", "Objetos cortantes e perfurantes", "RSS", [1, 26]),
    ("180103(*)", "Residuos infectantes de servicos de saude", "RSS", [1, 21, 22, 23]),
    ("180109",    "Medicamentos fora de uso", "RSS", [24]),
    ("190805",    "Lamas do tratamento de aguas residuais urbanas", "Industrial", [2, 42]),
    ("200121(*)", "Lampadas fluorescentes e de vapor de mercurio", "Perigoso", [1]),
    ("200132",    "Medicamentos fora de validade", "RSS", [1, 24]),
    ("200301",    "Residuos solidos urbanos indiferenciados", "Urbano", [2, 42]),
    ("200304",    "Lodos de fossas septicas", "Urbano", [2, 42]),
    ("200307",    "Monstros (residuos volumosos)", "Urbano", [2, 42]),
]

GRUPOS_EMBALAGEM = [(1, "I"), (2, "II"), (3, "III"), (4, "N/A")]

SITUACOES = [
    (1, "Salvo"), (2, "Ativo"), (3, "Recebido"),
    (4, "Cancelado"), (5, "Recebido parcialmente"),
]

# ---------------------------------------------------------------------------
# 2. CADASTRO DE EMPREENDIMENTOS (ficticios)
# ---------------------------------------------------------------------------

MUNICIPIOS = [
    ("Sao Paulo", -23.5505, -46.6333), ("Campinas", -22.9099, -47.0626),
    ("Santos", -23.9608, -46.3336), ("Sao Jose dos Campos", -23.1896, -45.8841),
    ("Ribeirao Preto", -21.1775, -47.8103), ("Sorocaba", -23.5015, -47.4526),
    ("Guarulhos", -23.4538, -46.5333), ("Cubatao", -23.8955, -46.4253),
    ("Paulinia", -22.7614, -47.1543), ("Piracicaba", -22.7253, -47.6492),
    ("Bauru", -22.3145, -49.0605), ("Sao Bernardo do Campo", -23.6939, -46.5650),
]

def gera_cnpj():
    return "".join(str(random.randint(0, 9)) for _ in range(14))

def slug(txt):
    txt = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode()
    return txt.upper()

NOMES_GER = ["Metalurgica", "Quimica", "Hospital", "Construtora", "Industria Alimenticia",
             "Farmaceutica", "Automotiva", "Textil", "Papel e Celulose", "Prefeitura de"]
NOMES_TRA = ["Ambiental", "Logistica", "Transportes", "EcoTransporte", "Via Verde"]
NOMES_DES = ["Aterro", "Recicladora", "Coprocessamento", "Incineradora", "Central de Tratamento"]
SUFIXOS = ["Alfa", "Beta", "Gama", "Delta", "Omega", "Sigma", "Zeta", "Ipsilon", "Kappa", "Lambda"]


def gera_parceiros(prefixos, tipo, n, cod_ini):
    linhas = []
    for i in range(n):
        mun, lat, lon = random.choice(MUNICIPIOS)
        nome = f"{random.choice(prefixos)} {random.choice(SUFIXOS)} {tipo[:3].upper()}"
        linhas.append({
            "parCodigo": cod_ini + i,
            "parDescricao": nome,
            "parCnpj": gera_cnpj(),
            "tipoParceiro": tipo,
            "municipio": mun,
            "latitude": round(lat + random.uniform(-0.12, 0.12), 5),
            "longitude": round(lon + random.uniform(-0.12, 0.12), 5),
            "uf": "SP",
        })
    return linhas


geradores = gera_parceiros(NOMES_GER, "Gerador", 45, 10000)
transportadores = gera_parceiros(NOMES_TRA, "Transportador", 12, 20000)
destinadores = gera_parceiros(NOMES_DES, "Destinador", 9, 30000)
armazenadores = gera_parceiros(["Armazenador Temporario"], "Armazenador Temporario", 4, 40000)

dim_parceiro = pd.DataFrame(geradores + transportadores + destinadores + armazenadores)

# ---------------------------------------------------------------------------
# 3. REGRAS DE NEGOCIO (conforme observacoes da API 10 do manual)
# ---------------------------------------------------------------------------

def eh_perigoso(cod, categoria):
    """Manual: perigoso = codigo com '(*)', ou 200132, ou grupos A/B/C/D/E."""
    return "(*)" in cod or cod == "200132" or categoria == "RSS"


def escolhe_unidade(cod, categoria):
    # 200121(*) -> obrigatoriamente Unidade
    if cod == "200121(*)":
        return 22
    # RSS e 200132 -> obrigatoriamente Quilograma ou Litro
    if categoria == "RSS" or cod == "200132":
        return random.choice([1, 21])
    if categoria == "RCC":
        return random.choice([3, 20])
    if categoria == "Perigoso":
        return random.choice([1, 3, 21])
    return random.choice([1, 3, 20, 21])


def escolhe_estado(cod, categoria, uni):
    # 200304 -> obrigatoriamente Liquido
    if cod == "200304":
        return 2
    if uni in (20, 21):          # M3 ou Litro
        return random.choice([2, 1])
    if uni == 22:
        return 4
    if categoria in ("RCC", "Reciclavel", "Urbano"):
        return 4
    return random.choices([4, 1, 2, 3], weights=[55, 20, 22, 3])[0]


def escolhe_tratamento(categoria, classe):
    if categoria == "RSS":
        return random.choices([26, 25, 4], weights=[55, 30, 15])[0]
    if categoria == "Perigoso" or classe == 1:
        return random.choices([4, 24, 25, 27, 29], weights=[35, 30, 15, 12, 8])[0]
    if categoria == "RCC":
        return random.choices([23, 17, 30], weights=[55, 30, 15])[0]
    if categoria == "Reciclavel":
        return 23
    return random.choices([17, 23, 28, 30], weights=[40, 30, 10, 20])[0]


def quantidade(uni, categoria):
    if uni == 3:                       # Tonelada
        return round(abs(np.random.lognormal(1.4, 0.9)) + 0.1, 2)
    if uni == 1:                       # Quilograma
        return round(abs(np.random.lognormal(4.2, 1.0)) + 1, 1)
    if uni in (20, 21):
        return round(abs(np.random.lognormal(3.0, 1.1)) + 1, 1)
    return float(random.randint(5, 800))   # Unidade


def gera_placa():
    letras = "".join(random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(3))
    return f"{letras}{random.randint(1000, 9999)}"      # sem hifen, 7 caracteres


# ---------------------------------------------------------------------------
# 4. GERACAO DOS MTRs
# ---------------------------------------------------------------------------

fato_mtr, fato_residuo = [], []
seus_codigos = set()
dias_periodo = (DATA_FIM - DATA_INICIO).days

for i in range(N_MTR):
    ger = random.choice(geradores)
    tra = random.choice(transportadores)
    des = random.choice(destinadores)
    usa_at = random.random() < 0.12
    arm = random.choice(armazenadores) if usa_at else None

    data_exp = DATA_INICIO + timedelta(
        days=int(np.random.triangular(0, dias_periodo * 0.65, dias_periodo)),
        hours=random.randint(6, 18),
    )

    # seuCodigo: unico, max 30 caracteres
    while True:
        sc = f"OS-{data_exp.year}-{random.randint(1, 999999):06d}"
        if sc not in seus_codigos:
            seus_codigos.add(sc)
            break

    # Situacao do MTR
    dias_desde = (DATA_FIM - data_exp).days
    if random.random() < 0.04:
        situacao = 4                                    # Cancelado
    elif dias_desde < 8:
        situacao = 2                                    # Ativo (em transito)
    else:
        situacao = random.choices([3, 5, 2], weights=[80, 8, 12])[0]

    recebido = situacao in (3, 5)
    data_receb = data_exp + timedelta(days=random.randint(0, 6)) if recebido else None

    man_numero = f"{25}{random.randint(10**9, 10**10 - 1)}"

    # MTR de Armazenador Temporario permite apenas 1 residuo (retorno 007 da API 10)
    n_res = 1 if usa_at else random.choices([1, 2, 3, 4], weights=[58, 24, 12, 6])[0]

    for res_cod, res_desc, categoria, classes_ok in random.sample(RESIDUOS, n_res):
        cla = random.choice(classes_ok)
        uni = escolhe_unidade(res_cod, categoria)
        tie = escolhe_estado(res_cod, categoria, uni)
        tia = random.choice(ACOND_POR_ESTADO[tie])
        tra_cod = escolhe_tratamento(categoria, cla)
        qtd = quantidade(uni, categoria)
        perigoso = eh_perigoso(res_cod, categoria)

        # Densidade obrigatoria quando unidade = Litro ou M3
        densidade = round(random.uniform(0.75, 1.35), 3) if uni in (20, 21) else None

        # Recebimento: 14% dos casos com divergencia -> exige marJustificativa
        qtd_receb, justif = None, None
        if recebido:
            if random.random() < 0.14:
                fator = random.choice([0.80, 0.88, 0.93, 1.06, 1.12, 1.25])
                qtd_receb = round(qtd * fator, 2)
                justif = random.choice([
                    "Divergencia de pesagem na balanca do destinador",
                    "Perda de carga durante o transporte",
                    "Umidade absorvida no percurso",
                    "Erro de estimativa na expedicao",
                    "Reconferencia de volume no recebimento",
                ])
            else:
                qtd_receb = qtd

        fato_residuo.append({
            "manNumero": man_numero,
            "resCodigoIbama": res_cod,
            "claCodigo": cla,
            "uniCodigo": uni,
            "tieCodigo": tie,
            "tiaCodigo": tia,
            "traCodigo": tra_cod,
            "marQuantidade": qtd,
            "marQuantidadeRecebida": qtd_receb,
            "marDensidade": densidade,
            "marNumeroONU": f"UN{random.randint(1000, 3500)}" if perigoso else None,
            "marClasseRisco": random.choice(["3", "4.1", "5.1", "6.1", "8", "9"]) if perigoso else None,
            "marNomeEmbarque": slug(res_desc)[:40] if perigoso else None,
            "greCodigo": random.choice([1, 2, 3, 4]) if perigoso else None,
            "marJustificativa": justif,
            "residuoPerigoso": "Sim" if perigoso else "Nao",
        })

    fato_mtr.append({
        "manNumero": man_numero,
        "seuCodigo": sc,
        "dataExpedicao": data_exp.strftime("%Y-%m-%d %H:%M"),
        "dataRecebimento": data_receb.strftime("%Y-%m-%d %H:%M") if data_receb else None,
        "diasEmTransito": (data_receb - data_exp).days if data_receb else None,
        "parCodigoGerador": ger["parCodigo"],
        "parCodigoTransportador": tra["parCodigo"],
        "parCodigoDestinador": des["parCodigo"],
        "parCodigoArmazenador": arm["parCodigo"] if arm else None,
        "possuiArmazenadorTemporario": "Sim" if arm else "Nao",
        "simCodigo": situacao,
        "nomeMotorista": f"Motorista {random.randint(1, 60):02d}",
        "placaVeiculo": gera_placa(),
        "nomeResponsavel": f"Responsavel {random.randint(1, 40):02d}",
        "manJustificativaCancelamento": "Erro de digitacao no MTR" if situacao == 4 else None,
    })

df_mtr = pd.DataFrame(fato_mtr)
df_res = pd.DataFrame(fato_residuo)

# ---------------------------------------------------------------------------
# 5. NORMALIZACAO: quantidade convertida para toneladas (metrica comparavel)
# ---------------------------------------------------------------------------

def para_toneladas(row, campo):
    q = row[campo]
    if pd.isna(q):
        return None
    uni, dens = row["uniCodigo"], row["marDensidade"]
    if uni == 3:                    # Tonelada
        return q
    if uni == 1:                    # Quilograma
        return q / 1000
    if uni == 21:                   # Litro -> kg via densidade -> ton
        return q * (dens or 1.0) / 1000
    if uni == 20:                   # M3 -> ton via densidade
        return q * (dens or 1.0)
    return None                     # Unidade nao converte

df_res["quantidadeTon"] = df_res.apply(lambda r: para_toneladas(r, "marQuantidade"), axis=1)
df_res["quantidadeRecebidaTon"] = df_res.apply(lambda r: para_toneladas(r, "marQuantidadeRecebida"), axis=1)
df_res["quantidadeTon"] = df_res["quantidadeTon"].round(4)
df_res["quantidadeRecebidaTon"] = df_res["quantidadeRecebidaTon"].round(4)
df_res["temDivergencia"] = np.where(df_res["marJustificativa"].notna(), "Sim", "Nao")

# ---------------------------------------------------------------------------
# 6. DIMENSOES
# ---------------------------------------------------------------------------

dim_classe = pd.DataFrame(CLASSES, columns=["claCodigo", "claDescricao"])
dim_unidade = pd.DataFrame(UNIDADES, columns=["uniCodigo", "uniDescricao", "uniSigla"])
dim_tratamento = pd.DataFrame(TRATAMENTOS, columns=["traCodigo", "traDescricao"])
dim_tratamento["destinacaoFinal"] = dim_tratamento["traCodigo"].map(
    lambda c: "Recuperacao" if c in (23, 24, 27, 28, 29) else "Disposicao/Eliminacao"
)
dim_estado = pd.DataFrame(ESTADOS_FISICOS, columns=["tieCodigo", "tieDescricao"])
dim_acond = pd.DataFrame(ACONDICIONAMENTOS, columns=["tiaCodigo", "tiaDescricao"])
dim_grupo = pd.DataFrame(GRUPOS_EMBALAGEM, columns=["greCodigo", "greDescricao"])
dim_situacao = pd.DataFrame(SITUACOES, columns=["simCodigo", "simDescricao"])
dim_residuo = pd.DataFrame(
    [(c, d, cat, "Sim" if eh_perigoso(c, cat) else "Nao") for c, d, cat, _ in RESIDUOS],
    columns=["resCodigoIbama", "resDescricao", "categoria", "perigoso"],
)

# Dimensao calendario
datas = pd.date_range(DATA_INICIO, DATA_FIM, freq="D")
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
dim_calendario = pd.DataFrame({
    "Data": datas.strftime("%Y-%m-%d"),
    "Ano": datas.year,
    "Mes": datas.month,
    "NomeMes": [MESES[m - 1] for m in datas.month],
    "AnoMes": datas.strftime("%Y-%m"),
    "Trimestre": "T" + datas.quarter.astype(str),
    "Semana": datas.isocalendar().week.values,
})

# ---------------------------------------------------------------------------
# 7. EXPORTACAO
# ---------------------------------------------------------------------------

arquivos = {
    "fato_mtr.csv": df_mtr,
    "fato_mtr_residuo.csv": df_res,
    "dim_parceiro.csv": dim_parceiro,
    "dim_residuo.csv": dim_residuo,
    "dim_classe.csv": dim_classe,
    "dim_unidade.csv": dim_unidade,
    "dim_tratamento.csv": dim_tratamento,
    "dim_estado_fisico.csv": dim_estado,
    "dim_acondicionamento.csv": dim_acond,
    "dim_grupo_embalagem.csv": dim_grupo,
    "dim_situacao.csv": dim_situacao,
    "dim_calendario.csv": dim_calendario,
}

for nome, df in arquivos.items():
    df.to_csv(f"{OUT}/{nome}", index=False, encoding="utf-8-sig", sep=";", decimal=",")
    print(f"{nome:32s} {len(df):>6} linhas")

print("\n--- Resumo ---")
print(f"MTRs gerados: {len(df_mtr)} | Linhas de residuo: {len(df_res)}")
print(f"Massa expedida total: {df_res['quantidadeTon'].sum():,.1f} ton")
print(f"Taxa de recebimento: {(df_mtr['simCodigo'].isin([3,5]).mean()):.1%}")
print(f"MTRs com divergencia: {(df_res['temDivergencia'] == 'Sim').mean():.1%}")
print(f"Massa perigosa: {df_res.loc[df_res['residuoPerigoso']=='Sim','quantidadeTon'].sum():,.1f} ton")
