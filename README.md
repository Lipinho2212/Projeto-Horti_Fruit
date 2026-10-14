# Projeto-Horti_Fruit

Projeto em desenvolvimento para automatizar a análise de compras de hortifruti. O fluxo valida uma planilha Excel, calcula os custos por categoria, armazena os dados em SQLite e gera uma planilha para uso no Power BI.

## Fluxo de dados

```text
ListaPro.xlsx -> analise.py -> banco_hortifruti.db -> consulta.py -> Base_PowerBI.xlsx
```

## Requisitos

- Python 3.10 ou superior
- Uma planilha `ListaPro.xlsx` na pasta do projeto, com as colunas `CATEGORIA`, `PRODUTO`, `QUANTIDADE` e `PREÇO UNITARIO`

## Como executar

No terminal, dentro da pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python analise.py
python consulta.py
```

O primeiro script valida os dados e recria a tabela `compras_ceasa` no banco SQLite. O segundo exporta essa tabela para `Base_PowerBI.xlsx`, que pode ser importado no Power BI.

## Estrutura esperada da planilha

| Coluna | Uso |
| --- | --- |
| `CATEGORIA` | Agrupamento dos produtos |
| `PRODUTO` | Nome do item |
| `QUANTIDADE` | Quantidade comprada; célula vazia é tratada como zero |
| `PREÇO UNITARIO` | Preço por unidade |

O programa valida campos obrigatórios, valores numéricos e valores negativos. Produtos comprados precisam ter preço unitário preenchido.

## Arquivos locais

Por segurança, a planilha de origem, o banco SQLite e a planilha exportada ficam fora do Git. Coloque seu próprio `ListaPro.xlsx` na pasta do projeto antes de executar os scripts. Não publique dados de compras sem confirmar que podem ser compartilhados.

## Estado do projeto

O fluxo principal está implementado. Testes automatizados, configuração de análises adicionais e uma amostra pública de dados ainda podem ser adicionados.
