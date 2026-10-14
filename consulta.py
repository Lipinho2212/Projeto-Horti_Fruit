import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

PASTA_PROJETO = Path(__file__).resolve().parent
ARQUIVO_BANCO = PASTA_PROJETO / "banco_hortifruti.db"
ARQUIVO_EXPORTACAO = PASTA_PROJETO / "Base_PowerBI.xlsx"


def main() -> None:
	"""Exporta os dados processados para uma planilha compatível com Power BI."""
	if not ARQUIVO_BANCO.is_file():
		raise SystemExit(
			"Banco de dados não encontrado. Execute 'python analise.py' primeiro."
		)

	try:
		with closing(sqlite3.connect(ARQUIVO_BANCO)) as conexao:
			df_completo = pd.read_sql_query(
				"SELECT * FROM compras_ceasa", conexao
			)
	except sqlite3.Error as erro:
		raise SystemExit(
			"Não foi possível ler a tabela 'compras_ceasa'. "
			"Execute 'python analise.py' para gerar os dados. "
			f"Detalhe: {erro}"
		) from erro

	df_completo.to_excel(ARQUIVO_EXPORTACAO, index=False)
	print(
		f"Exportação concluída: {ARQUIVO_EXPORTACAO.name} "
		f"({len(df_completo)} registros)."
	)


if __name__ == "__main__":
	main()