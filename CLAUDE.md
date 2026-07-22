# CLAUDE.md

Contexto do projeto para o Claude Code. Leia antes de qualquer alteração.

## O que é este projeto

Dashboard de rastreabilidade de resíduos baseado no **SIGOR-MTR** (Manifesto de
Transporte de Resíduos da CETESB/SP). O objetivo é transformar MTRs — que no
sistema oficial existem como PDFs individuais — em uma visão analítica única:
quanto resíduo foi expedido, quanto foi recebido, o que está pendente, onde houve
divergência de peso e quanto foi recuperado em vez de aterrado.

Entregável final: um painel Power BI (`.pbix`) + este repositório reprodutível +
um artigo de divulgação.

> **Importante:** todos os dados de MTR são **hipotéticos**, gerados por script.
> Apenas as tabelas de domínio (classes, unidades, tratamentos etc.) seguem o
> manual público da API. Nenhuma credencial ou dado real de empreendimento é
> usado. Não introduza dados reais em nenhuma circunstância.

## Estrutura do repositório

```
.
├── CLAUDE.md                 # este arquivo
├── README.md                 # descrição pública do projeto
├── gerador_mtr.py            # gera todos os CSVs sintéticos
├── GUIA_POWERBI.md           # modelo de dados, medidas DAX e layout do painel
├── data/                     # saída do gerador (CSV; ; como separador, , decimal)
│   ├── fato_mtr.csv          # cabeçalho do MTR (1 linha por manifesto)
│   ├── fato_mtr_residuo.csv  # grão = 1 resíduo dentro de 1 MTR (fato principal)
│   └── dim_*.csv             # dimensões (parceiro, residuo, classe, calendario...)
└── dashboard.pbix            # painel Power BI (não versionável como texto)
```

Se a pasta `data/` não existir ou estiver vazia, rode o gerador (ver abaixo).

## Como rodar

```bash
pip install pandas numpy
python gerador_mtr.py          # escreve os CSVs em data/ (ou no caminho configurado)
```

O script é determinístico (`SEED = 42`): a mesma entrada gera sempre a mesma base.
Ao alterar volume ou período, ajuste `N_MTR`, `DATA_INICIO` e `DATA_FIM` no topo
do arquivo.

## Modelo de dados (esquema estrela)

- **Fatos:** `fato_mtr` (cabeçalho) e `fato_mtr_residuo` (grão = resíduo por MTR).
- **Dimensões:** parceiro, residuo, classe, unidade, tratamento, estado físico,
  acondicionamento, grupo de embalagem, situação e calendário.
- Ligação principal: `fato_mtr_residuo[manNumero]` → `fato_mtr[manNumero]`.
- `dim_parceiro` é role-playing (gerador, transportador, destinador, armazenador) —
  ver GUIA_POWERBI.md para o tratamento das relações inativas.

Detalhamento completo de relações, medidas DAX e layout está em **GUIA_POWERBI.md**.
Consulte-o antes de mexer em lógica de métrica.

## Regras de negócio (do manual SIGOR-MTR v1.15)

O gerador respeita estas regras; qualquer alteração na geração deve mantê-las:

- `marDensidade` obrigatório quando a unidade é Litro ou M³.
- Resíduos perigosos (código com `(*)`, `200132`, ou grupos RSS) exigem
  `marNumeroONU`, `marClasseRisco`, `marNomeEmbarque` e `greCodigo`.
- Código `200304` (lodo de fossa) → sempre estado físico Líquido.
- Código `200121(*)` (lâmpadas) → sempre unidade Unidade.
- RSS e `200132` → unidade sempre Quilograma ou Litro.
- `marJustificativa` obrigatório quando a quantidade recebida diverge da expedida.
- `seuCodigo` único, máximo 30 caracteres. `placaVeiculo` sem hífen, máx. 7.
- MTR com armazenador temporário permite apenas 1 resíduo.

A conversão de quantidades para tonelada (coluna `quantidadeTon`) usa densidade
para Litro/M³ e não se aplica a Unidade — não some quantidades brutas de unidades
diferentes.

## Convenções

- CSVs em UTF-8 com BOM, separador `;`, decimal `,` (compatível com Power BI PT-BR).
- Nomes de coluna seguem os campos da API (`manNumero`, `resCodigoIbama`,
  `marQuantidade` etc.) para rastreabilidade com o manual — preserve-os.
- Comentários e texto em português.

## Fonte de dados real (opcional, não implementado)

As dimensões podem vir das APIs reais (`/retornaListaClasse`, `/retornaListaResiduo`
etc.), autenticando via `/gettoken`. Os fatos viriam de `/retornaManifesto/{manNumero}`.
Chamada por MTR não escala para milhares de registros — se for implementar,
extrair via Python para Parquet/SQL antes de levar ao Power BI. Ver GUIA_POWERBI.md.

## O que evitar

- Não versione o `.pbix` esperando diff legível — é binário.
- Não substitua os dados sintéticos por dados reais.
- Não altere nomes de campo que espelham a API sem atualizar o GUIA e o README.
- Não remova as regras de negócio do gerador em nome de simplificar o código.
