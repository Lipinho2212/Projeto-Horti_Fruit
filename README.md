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

Para executar os testes automatizados:

```powershell
python -m unittest -v test_analise
```

O primeiro script valida os dados, cria colunas normalizadas para categoria e produto e recria a tabela `compras_ceasa` no banco SQLite. Os valores originais são preservados. O segundo script exporta essa tabela para `Base_PowerBI.xlsx`, que pode ser importado no Power BI.

## Estrutura esperada da planilha

| Coluna | Uso |
| --- | --- |
| `CATEGORIA` | Agrupamento dos produtos |
| `PRODUTO` | Nome do item |
| `QUANTIDADE` | Quantidade comprada; célula vazia é tratada como zero |
| `PREÇO UNITARIO` | Preço por unidade |

Na tabela SQLite e na exportação, `CATEGORIA` e `PRODUTO` mantêm os valores originais. Também são incluídas:

| Coluna | Uso |
| --- | --- |
| `CATEGORIA_NORMALIZADA` | Categoria com espaços consecutivos reduzidos a um espaço, espaços externos removidos e letras em maiúsculas |
| `PRODUTO_NORMALIZADO` | Produto com a mesma padronização de espaços e capitalização; acentos são preservados |
| `CATEGORIA_ALTERADO` | Valor booleano que indica se a categoria normalizada difere da original |
| `PRODUTO_ALTERADO` | Valor booleano que indica se o produto normalizado difere do original |

A normalização é textual: não remove acentos, não tenta aproximar nomes parecidos e não agrupa nem elimina linhas da tabela principal. O resumo de custos por categoria usa `CATEGORIA_NORMALIZADA`; as colunas originais `CATEGORIA` e `PRODUTO` permanecem preservadas.

O programa valida campos obrigatórios, valores numéricos e valores negativos. Produtos comprados precisam ter preço unitário preenchido.

## Relatório de qualidade de dados

Quando a planilha pode ser lida, `analise.py` gera ou substitui `relatorio_qualidade.csv` e exibe no terminal a quantidade de registros lidos, sem problemas, corrigidos e rejeitados, além das ocorrências por tipo. Se a planilha não existir ou não puder ser lida, não é possível gerar o relatório.

O CSV contém uma linha por ocorrência. Registros sem ocorrências recebem uma linha `SEM_PROBLEMAS`; registros com mais de um problema aparecem em várias linhas. As contagens do terminal são por registro único, e um registro rejeitado não é contado também como corrigido.

São classificados como correções os preenchimentos de quantidade ou preço ausentes com zero, conforme as regras existentes, e as mudanças de texto nas colunas normalizadas. As colunas originais de categoria e produto são preservadas. Se houver ao menos um registro rejeitado ou erro de estrutura, o relatório é gerado e o processamento é interrompido antes de alterar o banco SQLite. Sem rejeições, os cálculos e a gravação seguem o fluxo existente.

## Arquivos locais

Por segurança, a planilha de origem, o banco SQLite e a planilha exportada ficam fora do Git. Coloque seu próprio `ListaPro.xlsx` na pasta do projeto antes de executar os scripts. Não publique dados de compras sem confirmar que podem ser compartilhados.

## Estado do projeto

O fluxo principal está implementado. Testes automatizados para o relatório de qualidade estão em `test_analise.py`; análises adicionais e uma amostra pública de dados ainda podem ser adicionadas.
