# Dashboard SIGOR-MTR — Guia de montagem

Dados **hipotéticos** gerados por `gerador_mtr.py`, seguindo os domínios e as regras de negócio do *Manual de Integração Web Service SIGOR-MTR v1.15* (CETESB/SP).

CSVs: separador `;`, decimal `,`, encoding UTF-8 com BOM → importam direto no Power BI (Português-Brasil) sem ajuste.

---

## 1. Modelo de dados (estrela)

`fato_mtr_residuo` é a tabela de fatos principal (grão = 1 resíduo dentro de 1 MTR).

| De | Para | Cardinalidade |
|---|---|---|
| fato_mtr_residuo[manNumero] | fato_mtr[manNumero] | * : 1 |
| fato_mtr_residuo[resCodigoIbama] | dim_residuo[resCodigoIbama] | * : 1 |
| fato_mtr_residuo[claCodigo] | dim_classe[claCodigo] | * : 1 |
| fato_mtr_residuo[uniCodigo] | dim_unidade[uniCodigo] | * : 1 |
| fato_mtr_residuo[traCodigo] | dim_tratamento[traCodigo] | * : 1 |
| fato_mtr_residuo[tieCodigo] | dim_estado_fisico[tieCodigo] | * : 1 |
| fato_mtr_residuo[tiaCodigo] | dim_acondicionamento[tiaCodigo] | * : 1 |
| fato_mtr[simCodigo] | dim_situacao[simCodigo] | * : 1 |
| fato_mtr[parCodigoGerador] | dim_parceiro[parCodigo] | * : 1 (ativa) |
| fato_mtr[dataExpedicao] | dim_calendario[Data] | * : 1 |

**Atenção — role-playing dimensions:** `dim_parceiro` se conecta 4x (gerador, transportador, destinador, armazenador). O Power BI só deixa 1 relação ativa. Duas saídas:
- Simples: duplicar a tabela no Power Query → `dim_gerador`, `dim_transportador`, `dim_destinador`.
- Elegante: manter as inativas e ativar com `USERELATIONSHIP()` dentro das medidas. Rende um parágrafo bom no artigo.

Marque `dim_calendario` como *Tabela de Datas* (Data → Data).

---

## 2. Medidas DAX essenciais

```dax
Massa Expedida (t) = SUM(fato_mtr_residuo[quantidadeTon])

Massa Recebida (t) = SUM(fato_mtr_residuo[quantidadeRecebidaTon])

Qtd MTR = DISTINCTCOUNT(fato_mtr_residuo[manNumero])

MTRs Recebidos =
CALCULATE([Qtd MTR], fato_mtr[simCodigo] IN {3, 5})

Taxa de Recebimento % =
DIVIDE([MTRs Recebidos], CALCULATE([Qtd MTR], fato_mtr[simCodigo] <> 4))

MTRs Pendentes =
CALCULATE([Qtd MTR], fato_mtr[simCodigo] = 2)

Divergência de Massa (t) = [Massa Recebida (t)] - [Massa Expedida (t)]

Divergência % =
DIVIDE([Divergência de Massa (t)], [Massa Expedida (t)])

Taxa de Recuperação % =
DIVIDE(
    CALCULATE([Massa Expedida (t)], dim_tratamento[destinacaoFinal] = "Recuperacao"),
    [Massa Expedida (t)]
)

Massa Perigosa (t) =
CALCULATE([Massa Expedida (t)], dim_residuo[perigoso] = "Sim")

Tempo Médio em Trânsito =
AVERAGE(fato_mtr[diasEmTransito])

Massa Expedida YTD =
TOTALYTD([Massa Expedida (t)], dim_calendario[Data])
```

---

## 3. Layout sugerido (3 páginas)

**Página 1 — Visão Geral**
Cartões: Massa Expedida (t) · Qtd MTR · Taxa de Recebimento % · Taxa de Recuperação % · MTRs Pendentes.
Linha: massa por AnoMes. Barras: massa por classe. Rosca: destinação final (Recuperação vs Disposição). Mapa: geradores por município (bolha = massa).

**Página 2 — Conformidade e Divergências**
Coluna: Massa Expedida vs Recebida por destinador. Tabela: MTRs com divergência (manNumero, resíduo, expedida, recebida, justificativa) com formatação condicional. Cartão: MTRs pendentes há mais de 30 dias (aqui mora a história do artigo — o MTR "ativo" que ninguém recebeu é o passivo ambiental invisível).

**Página 3 — Perigosos**
Matriz: classe de risco × grupo de embalagem. Barras: top 10 resíduos perigosos por massa. Segmentação por categoria.

Paleta: verde/cinza (ambiental), vermelho reservado só para divergência e pendência.

---

## 4. Ângulo do artigo no LinkedIn

Não venda "fiz um dashboard". Venda a pergunta que ele responde:

> *"Sua empresa emitiu 1.200 MTRs no ano. Quantos foram efetivamente recebidos pelo destinador? Se você precisa abrir 1.200 PDFs para saber, você não tem gestão — tem arquivo morto."*

Estrutura: (1) o problema — o SIGOR gera o dado mas não o analisa; (2) a solução — API + modelo estrela + Power BI; (3) 3 insights que só aparecem no agregado (taxa de recebimento, divergência de massa por destinador, taxa de recuperação vs aterro); (4) como reproduzir — link do GitHub; (5) o disclaimer.

**Disclaimer obrigatório, no corpo do texto:** dados 100% fictícios, gerados sinteticamente; apenas as tabelas de domínio seguem o manual público v1.15. Nenhuma credencial ou dado de empreendimento real foi utilizado.

---

## 5. Plugando na API de verdade (opcional, mas rende +1 parágrafo)

As dimensões podem vir das APIs reais em vez dos CSVs — elas não exigem dado sensível, só o token:

| Tabela | Endpoint |
|---|---|
| dim_classe | `POST /retornaListaClasse` |
| dim_unidade | `POST /retornaListaUnidade` |
| dim_tratamento | `POST /retornaListaTratamento` |
| dim_estado_fisico | `POST /retornaListaEstadoFisico` |
| dim_acondicionamento | `POST /retornaListaAcondicionamento` |
| dim_residuo | `POST /retornaListaResiduo` |

Fluxo: `POST /gettoken` com cpfCnpj + senha + unidade → guarda o `objetoResposta` (já vem com o prefixo `Bearer`) → manda no header `Authorization` das demais chamadas. Em Power Query isso é `Web.Contents` com `Content` (POST) e `Headers`.

Para os fatos, a API `13 - retornaManifesto/{manNumero}` devolve o MTR completo, e a `20 - retornaManifestoSeuCodigo` permite varrer por código próprio. Em produção: extrair via Python → Parquet/SQL → Power BI. Chamada por MTR não escala para milhares de registros, e vale dizer isso no artigo — mostra maturidade de engenharia.
