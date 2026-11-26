import sqlite3
from pathlib import Path

import pandas as pd


PASTA_PROJETO = Path(__file__).resolve().parent
ARQUIVO_FONTE = PASTA_PROJETO / "ListaPro.xlsx"
ARQUIVO_BANCO = PASTA_PROJETO / "banco_hortifruti.db"
COLUNAS_OBRIGATORIAS = {
	"CATEGORIA",
	"PRODUTO",
	"QUANTIDADE",
	"PREÇO UNITARIO",
}


def normalizar_texto(valor: object) -> object:
	"""Padroniza espaços e capitalização, preservando outros tipos de valor."""
	if not isinstance(valor, str):
		return valor
	return " ".join(valor.split()).upper()


def carregar_dados(caminho_excel: Path) -> pd.DataFrame:
	"""Lê o Excel e valida sua estrutura e os dados de compra."""
	if not caminho_excel.is_file():
		raise FileNotFoundError(
			f"Planilha não encontrada: {caminho_excel}. "
			"Verifique o nome e a localização do arquivo."
		)

	df = pd.read_excel(caminho_excel)
	df.columns = [
		coluna.strip() if isinstance(coluna, str) else coluna
		for coluna in df.columns
	]

	colunas_ausentes = COLUNAS_OBRIGATORIAS - set(df.columns)
	if colunas_ausentes:
		nomes = ", ".join(sorted(colunas_ausentes))
		raise ValueError(f"Colunas obrigatórias ausentes no Excel: {nomes}")

	for coluna in ("CATEGORIA", "PRODUTO"):
		vazias = df[coluna].isna() | df[coluna].astype(str).str.strip().eq("")
		if vazias.any():
			linhas = (df.index[vazias] + 2).tolist()
			raise ValueError(
				f"A coluna '{coluna}' está vazia nas linhas do Excel: {linhas}"
			)

	for coluna in ("QUANTIDADE", "PREÇO UNITARIO"):
		valores_originais = df[coluna]
		valores_numericos = pd.to_numeric(valores_originais, errors="coerce")
		invalidos = valores_originais.notna() & valores_numericos.isna()
		if invalidos.any():
			linhas = (df.index[invalidos] + 2).tolist()
			raise ValueError(
				f"A coluna '{coluna}' contém valores não numéricos "
				f"nas linhas do Excel: {linhas}"
			)

		negativos = valores_numericos < 0
		if negativos.any():
			linhas = (df.index[negativos] + 2).tolist()
			raise ValueError(
				f"A coluna '{coluna}' contém valores negativos "
				f"nas linhas do Excel: {linhas}"
			)

		df[coluna] = valores_numericos

	# Quantidade vazia significa que o produto não foi comprado.
	df["QUANTIDADE"] = df["QUANTIDADE"].fillna(0)

	preco_ausente_em_compra = (
		df["QUANTIDADE"].gt(0) & df["PREÇO UNITARIO"].isna()
	)
	if preco_ausente_em_compra.any():
		linhas = (df.index[preco_ausente_em_compra] + 2).tolist()
		raise ValueError(
			"Preço unitário ausente para produtos comprados nas linhas do Excel: "
			f"{linhas}"
		)

	df["PREÇO UNITARIO"] = df["PREÇO UNITARIO"].fillna(0)
	for coluna, coluna_normalizada in (
		("CATEGORIA", "CATEGORIA_NORMALIZADA"),
		("PRODUTO", "PRODUTO_NORMALIZADO"),
	):
		coluna_alterada = f"{coluna}_ALTERADO"
		df[coluna_normalizada] = df[coluna].map(normalizar_texto)
		df[coluna_alterada] = df[coluna_normalizada].ne(df[coluna])

	return df


def main() -> None:
	"""Executa a transformação dos dados e grava a tabela no SQLite."""
	try:
		df = carregar_dados(ARQUIVO_FONTE)
	except (FileNotFoundError, ValueError) as erro:
		raise SystemExit(f"Erro ao carregar a planilha: {erro}") from erro

	df["VALOR TOTAL PYTHON"] = df["QUANTIDADE"] * df["PREÇO UNITARIO"]
	custo_por_categoria = df.groupby("CATEGORIA_NORMALIZADA")[
		"VALOR TOTAL PYTHON"
	].sum()
	total_geral = custo_por_categoria.sum()

	print("--- Custo por Categoria ---")
	print(custo_por_categoria)
	print(f"Total geral de todas as categorias: R$ {total_geral:.2f}")
	print("--- A iniciar a ligação ao Banco de Dados ---")

	conexao = sqlite3.connect(ARQUIVO_BANCO)
	try:
		df.to_sql("compras_ceasa", conexao, if_exists="replace", index=False)
	finally:
		conexao.close()

	print("Sucesso! Tabela 'compras_ceasa' criada e dados guardados no banco SQL.")


if __name__ == "__main__":
	main()