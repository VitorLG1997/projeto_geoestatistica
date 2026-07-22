# SIGOR-MTR — Dados sintéticos + Dashboard Power BI

Gerador de dados sintéticos de MTR (Manifesto de Transporte de Resíduos,
CETESB/SP) em modelo estrela, prontos para consumo no Power BI.

> Dados de MTR 100% hipotéticos. Apenas as tabelas de domínio seguem o
> *Manual de Integração Web Service SIGOR-MTR v1.15*. Nenhum dado real de
> empreendimento é usado.

## Estrutura

```
.
├── gerador_mtr.py            # gera os CSVs em data/
├── GUIA_POWERBI.md           # modelo de dados, medidas DAX e layout do painel
├── CLAUDE.md                 # contexto de projeto e regras de negócio
├── data/                     # CSVs gerados (git-tracked)
│   ├── fato_mtr.csv
│   ├── fato_mtr_residuo.csv
│   └── dim_*.csv
└── dashboard.pbix            # painel Power BI (montado manualmente, não gerado)
```

## Como rodar

```bash
python3 -m venv .venv
.venv/bin/pip install pandas numpy
.venv/bin/python gerador_mtr.py
```

Escreve os CSVs em `data/`. Geração determinística (`SEED = 42`); para mudar
volume ou período, ajuste `N_MTR`, `DATA_INICIO` e `DATA_FIM` no topo do
script.

## Dashboard

`dashboard.pbix` é montado no Power BI Desktop (Windows) a partir dos CSVs em
`data/`, seguindo o modelo, as medidas DAX e o layout descritos em
`GUIA_POWERBI.md`.
