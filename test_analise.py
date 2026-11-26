import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import analise


PRECO = "PREÇO UNITARIO"


class TestRelatorioQualidade(unittest.TestCase):
	def setUp(self) -> None:
		self.temp_dir = tempfile.TemporaryDirectory()
		self.pasta_temp = Path(self.temp_dir.name)

	def tearDown(self) -> None:
		self.temp_dir.cleanup()

	def criar_planilha(self, nome: str, registros: list[dict[str, object]]) -> Path:
		caminho = self.pasta_temp / nome
		pd.DataFrame(registros).to_excel(caminho, index=False)
		return caminho

	def test_fluxo_valido_preserva_registros_e_grava_relatorio(self) -> None:
		registros = [
			{
				"CATEGORIA": "FRUTAS",
				"PRODUTO": "MAÇÃ",
				"QUANTIDADE": 2,
				PRECO: 3.0,
			},
			{
				"CATEGORIA": "FRUTAS",
				"PRODUTO": "MAÇÃ",
				"QUANTIDADE": 2,
				PRECO: 3.0,
			},
		]
		arquivo_fonte = self.criar_planilha("validos.xlsx", registros)
		arquivo_banco = self.pasta_temp / "valido.db"
		arquivo_relatorio = self.pasta_temp / "relatorio_valido.csv"
		saida = io.StringIO()

		with (
			patch.object(analise, "ARQUIVO_FONTE", arquivo_fonte),
			patch.object(analise, "ARQUIVO_BANCO", arquivo_banco),
			patch.object(
				analise,
				"ARQUIVO_RELATORIO_QUALIDADE",
				arquivo_relatorio,
			),
			contextlib.redirect_stdout(saida),
		):
			analise.main()

		self.assertIn("Registros lidos: 2", saida.getvalue())
		self.assertIn("Sem problemas: 2", saida.getvalue())
		conexao = sqlite3.connect(arquivo_banco)
		try:
			gravados = pd.read_sql_query(
				"SELECT * FROM compras_ceasa",
				conexao,
			)
		finally:
			conexao.close()

		self.assertEqual(len(gravados), 2)
		self.assertEqual(gravados["VALOR TOTAL PYTHON"].sum(), 12.0)
		self.assertTrue(arquivo_relatorio.is_file())
		relatorio = pd.read_csv(arquivo_relatorio, encoding="utf-8-sig")
		self.assertEqual(
			list(relatorio.columns),
			analise.COLUNAS_RELATORIO_QUALIDADE,
		)
		self.assertEqual(len(relatorio), 2)
		self.assertTrue(
			(relatorio["Classificação"] == "Sem problemas").all()
		)
		self.assertTrue(
			(relatorio["Tipo de problema"] == "SEM_PROBLEMAS").all()
		)

	def test_registros_corrigidos_e_ocorrencias(self) -> None:
		arquivo_fonte = self.criar_planilha(
			"corrigidos.xlsx",
			[
				{
					"CATEGORIA": "  Frutas   Frescas ",
					"PRODUTO": " Maçã ",
					"QUANTIDADE": None,
					PRECO: None,
				}
			],
		)

		dados, relatorio, resumo = analise.carregar_dados(arquivo_fonte)
		tipos = relatorio["Tipo de problema"].value_counts().to_dict()

		self.assertEqual(resumo.registros_lidos, 1)
		self.assertEqual(resumo.sem_problemas, 0)
		self.assertEqual(resumo.corrigidos, 1)
		self.assertEqual(resumo.rejeitados, 0)
		self.assertEqual(resumo.total_ocorrencias, 4)
		self.assertEqual(tipos["QUANTIDADE_AUSENTE_CORRIGIDA"], 1)
		self.assertEqual(tipos["PRECO_AUSENTE_SEM_COMPRA_CORRIGIDO"], 1)
		self.assertEqual(tipos["TEXTO_NORMALIZADO"], 2)
		self.assertEqual(
			relatorio.loc[
				relatorio["Tipo de problema"] == "TEXTO_NORMALIZADO",
				"Valor original",
			].tolist(),
			["  Frutas   Frescas ", " Maçã "],
		)
		self.assertEqual(dados.loc[0, "CATEGORIA"], "  Frutas   Frescas ")
		self.assertEqual(dados.loc[0, "PRODUTO"], " Maçã ")
		self.assertEqual(dados.loc[0, "CATEGORIA_NORMALIZADA"], "FRUTAS FRESCAS")
		self.assertEqual(dados.loc[0, "PRODUTO_NORMALIZADO"], "MAÇÃ")
		self.assertEqual(dados.loc[0, "QUANTIDADE"], 0)
		self.assertEqual(dados.loc[0, PRECO], 0)
		self.assertTrue(
			(relatorio["Classificação"] == "Com correções aplicadas").all()
		)

		arquivo_banco = self.pasta_temp / "corrigido.db"
		arquivo_relatorio = self.pasta_temp / "relatorio_corrigido.csv"
		saida = io.StringIO()
		with (
			patch.object(analise, "ARQUIVO_FONTE", arquivo_fonte),
			patch.object(analise, "ARQUIVO_BANCO", arquivo_banco),
			patch.object(
				analise,
				"ARQUIVO_RELATORIO_QUALIDADE",
				arquivo_relatorio,
			),
			contextlib.redirect_stdout(saida),
		):
			analise.main()

		self.assertIn("Com correções aplicadas: 1", saida.getvalue())
		conexao = sqlite3.connect(arquivo_banco)
		try:
			gravados = pd.read_sql_query(
				"SELECT * FROM compras_ceasa",
				conexao,
			)
		finally:
			conexao.close()
		self.assertEqual(len(gravados), 1)
		self.assertEqual(gravados.loc[0, "QUANTIDADE"], 0)
		self.assertEqual(gravados.loc[0, PRECO], 0)
		self.assertEqual(gravados.loc[0, "PRODUTO"], " Maçã ")
		self.assertEqual(gravados.loc[0, "PRODUTO_NORMALIZADO"], "MAÇÃ")

	def test_flags_textuais_tratam_valores_ausentes_como_iguais(self) -> None:
		arquivo_fonte = self.criar_planilha(
			"flags_ausentes.xlsx",
			[
				{
					"CATEGORIA": None,
					"PRODUTO": None,
					"QUANTIDADE": 0,
					PRECO: 0,
				},
				{
					"CATEGORIA": "  Frutas ",
					"PRODUTO": " Maçã ",
					"QUANTIDADE": 0,
					PRECO: 0,
				},
				{
					"CATEGORIA": "FRUTAS",
					"PRODUTO": "MAÇÃ",
					"QUANTIDADE": 0,
					PRECO: 0,
				},
			],
		)

		dados, _, _ = analise.carregar_dados(arquivo_fonte)

		self.assertTrue(pd.isna(dados.loc[0, "CATEGORIA"]))
		self.assertTrue(pd.isna(dados.loc[0, "PRODUTO"]))
		self.assertEqual(
			dados["CATEGORIA_ALTERADO"].tolist(),
			[False, True, False],
		)
		self.assertEqual(
			dados["PRODUTO_ALTERADO"].tolist(),
			[False, True, False],
		)
		self.assertEqual(dados.loc[1, "CATEGORIA"], "  Frutas ")
		self.assertEqual(dados.loc[1, "PRODUTO"], " Maçã ")

	def test_varias_rejeicoes_na_mesma_linha_e_contagens_unicas(self) -> None:
		arquivo_fonte = self.criar_planilha(
			"rejeitados.xlsx",
			[
				{
					"CATEGORIA": None,
					"PRODUTO": " ",
					"QUANTIDADE": "inválida",
					PRECO: -1,
				},
				{
					"CATEGORIA": "FRUTAS",
					"PRODUTO": "Maçã",
					"QUANTIDADE": 1,
					PRECO: None,
				},
				{
					"CATEGORIA": "VERDURAS",
					"PRODUTO": "COUVE",
					"QUANTIDADE": 1,
					PRECO: 2,
				},
			],
		)

		_, relatorio, resumo = analise.carregar_dados(arquivo_fonte)
		tipos = relatorio["Tipo de problema"].value_counts().to_dict()

		self.assertEqual(resumo.registros_lidos, 3)
		self.assertEqual(resumo.sem_problemas, 1)
		self.assertEqual(resumo.corrigidos, 0)
		self.assertEqual(resumo.rejeitados, 2)
		self.assertEqual(resumo.total_ocorrencias, 6)
		self.assertEqual(tipos["CAMPO_OBRIGATORIO_VAZIO"], 2)
		self.assertEqual(tipos["VALOR_NAO_NUMERICO"], 1)
		self.assertEqual(tipos["VALOR_NEGATIVO"], 1)
		self.assertEqual(tipos["PRECO_AUSENTE_EM_COMPRA"], 1)
		self.assertEqual(tipos["TEXTO_NORMALIZADO"], 1)
		self.assertEqual(
			relatorio.loc[
				relatorio["Linha da planilha"] == 2,
				"Classificação",
			].unique().tolist(),
			["Rejeitado"],
		)

	def test_normalizacao_e_valor_negativo_rejeitam_na_linha_dois(self) -> None:
		arquivo_fonte = self.criar_planilha(
			"normalizacao_e_rejeicao.xlsx",
			[
				{
					"CATEGORIA": "  Frutas ",
					"PRODUTO": "MAÇÃ",
					"QUANTIDADE": -1,
					PRECO: 3,
				}
			],
		)
		arquivo_banco = self.pasta_temp / "normalizacao_e_rejeicao.db"
		arquivo_relatorio = (
			self.pasta_temp / "relatorio_normalizacao_e_rejeicao.csv"
		)
		saida = io.StringIO()

		with (
			patch.object(analise, "ARQUIVO_FONTE", arquivo_fonte),
			patch.object(analise, "ARQUIVO_BANCO", arquivo_banco),
			patch.object(
				analise,
				"ARQUIVO_RELATORIO_QUALIDADE",
				arquivo_relatorio,
			),
			contextlib.redirect_stdout(saida),
		):
			with self.assertRaises(SystemExit):
				analise.main()

		relatorio = pd.read_csv(arquivo_relatorio, encoding="utf-8-sig")
		self.assertEqual(len(relatorio), 2)
		self.assertEqual(
			set(relatorio["Tipo de problema"]),
			{"TEXTO_NORMALIZADO", "VALOR_NEGATIVO"},
		)
		self.assertEqual(relatorio["Linha da planilha"].tolist(), [2, 2])
		self.assertTrue(
			(relatorio["Classificação"] == "Rejeitado").all()
		)
		self.assertIn("Registros lidos: 1", saida.getvalue())
		self.assertIn("Com correções aplicadas: 0", saida.getvalue())
		self.assertIn("Rejeitados: 1", saida.getvalue())
		self.assertFalse(arquivo_banco.exists())

	def test_coluna_obrigatoria_ausente_e_reportada(self) -> None:
		arquivo_fonte = self.criar_planilha(
			"coluna_ausente.xlsx",
			[
				{
					"CATEGORIA": "FRUTAS",
					"PRODUTO": "MAÇÃ",
					"QUANTIDADE": -1,
				}
			],
		)

		_, relatorio, resumo = analise.carregar_dados(arquivo_fonte)

		self.assertEqual(resumo.registros_lidos, 1)
		self.assertEqual(resumo.rejeitados, 1)
		self.assertEqual(resumo.problemas_estrutura, 1)
		self.assertEqual(resumo.total_ocorrencias, 2)
		self.assertEqual(
			relatorio["Tipo de problema"].tolist(),
			["COLUNA_OBRIGATORIA_AUSENTE", "VALOR_NEGATIVO"],
		)
		self.assertEqual(relatorio.loc[0, "Coluna"], PRECO)

	def test_rejeicoes_geram_csv_sem_alterar_sqlite(self) -> None:
		arquivo_fonte = self.criar_planilha(
			"com_rejeicao.xlsx",
			[
				{
					"CATEGORIA": "",
					"PRODUTO": "COUVE",
					"QUANTIDADE": 1,
					PRECO: 2,
				}
			],
		)
		arquivo_banco = self.pasta_temp / "existente.db"
		arquivo_relatorio = self.pasta_temp / "relatorio_rejeitado.csv"
		conexao = sqlite3.connect(arquivo_banco)
		try:
			conexao.execute("CREATE TABLE compras_ceasa (registro TEXT)")
			conexao.execute(
				"INSERT INTO compras_ceasa VALUES ('manter')"
			)
			conexao.commit()
		finally:
			conexao.close()

		saida = io.StringIO()
		with (
			patch.object(analise, "ARQUIVO_FONTE", arquivo_fonte),
			patch.object(analise, "ARQUIVO_BANCO", arquivo_banco),
			patch.object(
				analise,
				"ARQUIVO_RELATORIO_QUALIDADE",
				arquivo_relatorio,
			),
			contextlib.redirect_stdout(saida),
		):
			with self.assertRaises(SystemExit) as erro:
				analise.main()

		self.assertIn("Rejeitados: 1", saida.getvalue())
		self.assertIn("Ocorrências: 1", saida.getvalue())
		self.assertIn("banco SQLite não foi alterado", str(erro.exception))
		self.assertTrue(arquivo_relatorio.is_file())
		conexao = sqlite3.connect(arquivo_banco)
		try:
			registros = conexao.execute(
				"SELECT registro FROM compras_ceasa"
			).fetchall()
		finally:
			conexao.close()
		self.assertEqual(registros, [("manter",)])


if __name__ == "__main__":
	unittest.main()
