import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


PASTA_PROJETO = Path(__file__).resolve().parent
ARQUIVO_FONTE = PASTA_PROJETO / "ListaPro.xlsx"
ARQUIVO_BANCO = PASTA_PROJETO / "banco_hortifruti.db"
ARQUIVO_RELATORIO_QUALIDADE = PASTA_PROJETO / "relatorio_qualidade.csv"
COLUNAS_OBRIGATORIAS = {
	"CATEGORIA",
	"PRODUTO",
	"QUANTIDADE",
	"PREÇO UNITARIO",
}
COLUNAS_RELATORIO_QUALIDADE = [
	"Linha da planilha",
	"Coluna",
	"Valor original",
	"Tipo de problema",
	"Classificação",
	"Descrição",
]


@dataclass(frozen=True)
class ResumoQualidade:
	registros_lidos: int
	sem_problemas: int
	corrigidos: int
	rejeitados: int
	total_ocorrencias: int
	ocorrencias_por_tipo: dict[str, int]
	problemas_estrutura: int


def normalizar_texto(valor: object) -> object:
	"""Padroniza espaços e capitalização, preservando outros tipos de valor."""
	if not isinstance(valor, str):
		return valor
	return " ".join(valor.split()).upper()


def carregar_dados(
	caminho_excel: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, ResumoQualidade]:
	"""Lê a planilha, registra todas as ocorrências e prepara os dados."""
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
	ocorrencias_por_linha: dict[int, list[dict[str, object]]] = {
		int(indice): [] for indice in df.index
	}
	linhas_rejeitadas: set[int] = set()
	linhas_corrigidas: set[int] = set()
	ocorrencias_estrutura: list[dict[str, object]] = []

	def registrar_ocorrencia(
		indice: int,
		coluna: str,
		valor_original: object,
		tipo: str,
		descricao: str,
		rejeita: bool,
	) -> None:
		ocorrencias_por_linha[indice].append(
			{
				"Coluna": coluna,
				"Valor original": valor_original,
				"Tipo de problema": tipo,
				"Descrição": descricao,
			}
		)
		if rejeita:
			linhas_rejeitadas.add(indice)
		else:
			linhas_corrigidas.add(indice)

	for coluna in sorted(colunas_ausentes):
		descricao = "Coluna obrigatória ausente no cabeçalho."
		if len(df.index):
			for indice in df.index:
				registrar_ocorrencia(
					int(indice),
					coluna,
					"",
					"COLUNA_OBRIGATORIA_AUSENTE",
					descricao,
					rejeita=True,
				)
		else:
			ocorrencias_estrutura.append(
				{
					"Linha da planilha": 1,
					"Coluna": coluna,
					"Valor original": "",
					"Tipo de problema": "COLUNA_OBRIGATORIA_AUSENTE",
					"Descrição": descricao,
				}
			)

	for coluna in ("CATEGORIA", "PRODUTO"):
		if coluna not in df.columns:
			continue
		valores_originais = df[coluna].copy()
		vazias = (
			valores_originais.isna()
			| valores_originais.astype(str).str.strip().eq("")
		)
		for indice in df.index[vazias]:
			registrar_ocorrencia(
				int(indice),
				coluna,
				valores_originais.loc[indice],
				"CAMPO_OBRIGATORIO_VAZIO",
				"Campo obrigatório vazio.",
				rejeita=True,
			)

	valores_originais_numericos: dict[str, pd.Series] = {}
	valores_numericos: dict[str, pd.Series] = {}
	mascaras_invalidas: dict[str, pd.Series] = {}
	mascaras_negativas: dict[str, pd.Series] = {}
	for coluna in ("QUANTIDADE", "PREÇO UNITARIO"):
		if coluna not in df.columns:
			continue
		originais = df[coluna].copy()
		numericos = pd.to_numeric(originais, errors="coerce")
		invalidos = originais.notna() & numericos.isna()
		negativos = numericos.lt(0).fillna(False)
		valores_originais_numericos[coluna] = originais
		valores_numericos[coluna] = numericos
		mascaras_invalidas[coluna] = invalidos
		mascaras_negativas[coluna] = negativos

		for indice in df.index[invalidos]:
			registrar_ocorrencia(
				int(indice),
				coluna,
				originais.loc[indice],
				"VALOR_NAO_NUMERICO",
				"Valor não pode ser convertido para número.",
				rejeita=True,
			)
		for indice in df.index[negativos]:
			registrar_ocorrencia(
				int(indice),
				coluna,
				originais.loc[indice],
				"VALOR_NEGATIVO",
				"Valores negativos não são aceitos.",
				rejeita=True,
			)

	if "QUANTIDADE" in valores_originais_numericos:
		quantidade_original = valores_originais_numericos["QUANTIDADE"]
		quantidade_numerica = valores_numericos["QUANTIDADE"]
		quantidade_ausente = quantidade_original.isna()
		for indice in df.index[quantidade_ausente]:
			registrar_ocorrencia(
				int(indice),
				"QUANTIDADE",
				quantidade_original.loc[indice],
				"QUANTIDADE_AUSENTE_CORRIGIDA",
				"Quantidade ausente será tratada como zero.",
				rejeita=False,
			)

	if (
		"QUANTIDADE" in valores_numericos
		and "PREÇO UNITARIO" in valores_originais_numericos
	):
		quantidade_original = valores_originais_numericos["QUANTIDADE"]
		quantidade_numerica = valores_numericos["QUANTIDADE"]
		preco_original = valores_originais_numericos["PREÇO UNITARIO"]
		quantidade_invalida = (
			mascaras_invalidas["QUANTIDADE"]
			| mascaras_negativas["QUANTIDADE"]
		)
		preco_ausente_em_compra = (
			quantidade_numerica.gt(0) & preco_original.isna()
		)
		for indice in df.index[preco_ausente_em_compra]:
			registrar_ocorrencia(
				int(indice),
				"PREÇO UNITARIO",
				preco_original.loc[indice],
				"PRECO_AUSENTE_EM_COMPRA",
				"Preço unitário ausente para quantidade maior que zero.",
				rejeita=True,
			)

		quantidade_para_decisao = quantidade_numerica.fillna(0)
		preco_ausente_sem_compra = (
			preco_original.isna()
			& quantidade_para_decisao.eq(0)
			& ~quantidade_invalida
		)
		for indice in df.index[preco_ausente_sem_compra]:
			registrar_ocorrencia(
				int(indice),
				"PREÇO UNITARIO",
				preco_original.loc[indice],
				"PRECO_AUSENTE_SEM_COMPRA_CORRIGIDO",
				"Preço ausente sem compra será tratado como zero.",
				rejeita=False,
			)

	for coluna, valores in valores_numericos.items():
		df[coluna] = valores
		df[coluna] = df[coluna].fillna(0)

	for coluna, coluna_normalizada in (
		("CATEGORIA", "CATEGORIA_NORMALIZADA"),
		("PRODUTO", "PRODUTO_NORMALIZADO"),
	):
		if coluna not in df.columns:
			continue
		valores_originais = df[coluna].copy()
		valores_normalizados = valores_originais.map(normalizar_texto)
		df[coluna_normalizada] = valores_normalizados
		valores_iguais = valores_normalizados.eq(
			valores_originais
		).fillna(False) | (
			valores_normalizados.isna() & valores_originais.isna()
		)
		df[f"{coluna}_ALTERADO"] = ~valores_iguais

		vazias = (
			valores_originais.isna()
			| valores_originais.astype(str).str.strip().eq("")
		)
		alterados = [
			isinstance(original, str)
			and not vazia
			and original != normalizado
			for original, normalizado, vazia in zip(
				valores_originais, valores_normalizados, vazias
			)
		]
		for indice in df.index[pd.Series(alterados, index=df.index)]:
			registrar_ocorrencia(
				int(indice),
				coluna,
				valores_originais.loc[indice],
				"TEXTO_NORMALIZADO",
				f"Texto padronizado em '{coluna_normalizada}'; valor original preservado.",
				rejeita=False,
			)

	relatorio_linhas: list[dict[str, object]] = []
	for indice in df.index:
		chave = int(indice)
		ocorrencias = ocorrencias_por_linha[chave]
		if chave in linhas_rejeitadas:
			classificacao = "Rejeitado"
		elif chave in linhas_corrigidas:
			classificacao = "Com correções aplicadas"
		else:
			classificacao = "Sem problemas"

		if ocorrencias:
			for ocorrencia in ocorrencias:
				relatorio_linhas.append(
					{
						"Linha da planilha": chave + 2,
						**ocorrencia,
						"Classificação": classificacao,
					}
				)
		else:
			relatorio_linhas.append(
				{
					"Linha da planilha": chave + 2,
					"Coluna": "",
					"Valor original": "",
					"Tipo de problema": "SEM_PROBLEMAS",
					"Classificação": classificacao,
					"Descrição": "Nenhum problema ou correção detectados.",
				}
			)

	relatorio_linhas.extend(
		{
			**ocorrencia,
			"Classificação": "Rejeitado",
		}
		for ocorrencia in ocorrencias_estrutura
	)
	relatorio = pd.DataFrame(
		relatorio_linhas,
		columns=COLUNAS_RELATORIO_QUALIDADE,
	)

	registros_rejeitados = len(linhas_rejeitadas)
	registros_corrigidos = len(linhas_corrigidas - linhas_rejeitadas)
	resumo = ResumoQualidade(
		registros_lidos=len(df),
		sem_problemas=(
			len(df) - registros_rejeitados - registros_corrigidos
		),
		corrigidos=registros_corrigidos,
		rejeitados=registros_rejeitados,
		total_ocorrencias=(
			sum(len(ocorrencias) for ocorrencias in ocorrencias_por_linha.values())
			+ len(ocorrencias_estrutura)
		),
		ocorrencias_por_tipo=dict(
			Counter(
				ocorrencia["Tipo de problema"]
				for ocorrencias in ocorrencias_por_linha.values()
				for ocorrencia in ocorrencias
			)
			+ Counter(
				ocorrencia["Tipo de problema"]
				for ocorrencia in ocorrencias_estrutura
			)
		),
		problemas_estrutura=len(colunas_ausentes),
	)
	return df, relatorio, resumo


def imprimir_relatorio_qualidade(
	resumo: ResumoQualidade,
) -> None:
	"""Exibe as contagens e ocorrências identificadas na validação."""
	print("--- Relatório de Qualidade ---")
	print(f"Registros lidos: {resumo.registros_lidos}")
	print(f"Sem problemas: {resumo.sem_problemas}")
	print(f"Com correções aplicadas: {resumo.corrigidos}")
	print(f"Rejeitados: {resumo.rejeitados}")
	print(f"Ocorrências: {resumo.total_ocorrencias}")
	if resumo.ocorrencias_por_tipo:
		print("Ocorrências por tipo:")
		for tipo, quantidade in sorted(resumo.ocorrencias_por_tipo.items()):
			print(f"- {tipo}: {quantidade}")
	if resumo.problemas_estrutura:
		print(f"Colunas obrigatórias ausentes: {resumo.problemas_estrutura}")
	print(f"Relatório CSV: {ARQUIVO_RELATORIO_QUALIDADE}")


def main() -> None:
	"""Executa a transformação dos dados e grava a tabela no SQLite."""
	try:
		df, relatorio, resumo = carregar_dados(ARQUIVO_FONTE)
	except (FileNotFoundError, ValueError) as erro:
		raise SystemExit(f"Erro ao carregar a planilha: {erro}") from erro

	relatorio.to_csv(
		ARQUIVO_RELATORIO_QUALIDADE,
		index=False,
		encoding="utf-8-sig",
	)
	imprimir_relatorio_qualidade(resumo)
	if resumo.rejeitados or resumo.problemas_estrutura:
		raise SystemExit(
			"Processamento interrompido: existem registros rejeitados "
			"ou problemas estruturais. O banco SQLite não foi alterado."
		)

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