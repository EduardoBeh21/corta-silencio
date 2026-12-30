"""Interface de linha de comando."""

import argparse
import math
import sys
from pathlib import Path

from .ffmpeg import ErroFfmpeg, analisar_midia, cortar, detectar_silencios
from .trechos import Trecho, calcular_cortes, calcular_mantidos, formatar_tempo, ler_silencios


class ErroUso(Exception):
    """Pedido que não pode ser atendido, com uma mensagem para o usuário."""


def _limiar(texto: str) -> float:
    valor = float(texto)
    if not -100 <= valor < 0:
        raise argparse.ArgumentTypeError("use um valor em dB entre -100 e 0, por exemplo -35")
    return valor


def _positivo(texto: str) -> float:
    valor = float(texto)
    if not math.isfinite(valor) or valor <= 0:
        raise argparse.ArgumentTypeError("use um número maior que zero")
    return valor


def _nao_negativo(texto: str) -> float:
    valor = float(texto)
    if not math.isfinite(valor) or valor < 0:
        raise argparse.ArgumentTypeError("use zero ou um número maior")
    return valor


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="corta-silencio",
        description="Corta os trechos silenciosos de um vídeo ou áudio.",
    )
    parser.add_argument("entrada", type=Path, help="arquivo de vídeo ou áudio")
    parser.add_argument(
        "-o",
        "--saida",
        type=Path,
        help="arquivo gerado (padrão: <entrada>-cortado.<ext>)",
    )
    parser.add_argument(
        "-l",
        "--limiar",
        type=_limiar,
        default=-35.0,
        metavar="DB",
        help="volume, em dB, abaixo do qual o som conta como silêncio (padrão: -35)",
    )
    parser.add_argument(
        "-d",
        "--duracao-minima",
        type=_positivo,
        default=0.5,
        metavar="SEG",
        help="menor silêncio considerado, em segundos (padrão: 0.5)",
    )
    parser.add_argument(
        "-m",
        "--margem",
        type=_nao_negativo,
        default=0.1,
        metavar="SEG",
        help="silêncio preservado em cada ponta do corte, em segundos (padrão: 0.1)",
    )
    parser.add_argument("--listar", action="store_true", help="só mostra os cortes, sem gerar nada")
    parser.add_argument("--sobrescrever", action="store_true", help="substitui a saída se existir")
    return parser


def imprimir_cortes(cortes: list[Trecho], duracao_total: float) -> None:
    for numero, corte in enumerate(cortes, start=1):
        print(
            f"{numero:>3}  {formatar_tempo(corte.inicio)} -> {formatar_tempo(corte.fim)}"
            f"  ({corte.duracao:.2f} s)"
        )
    duracao_final = duracao_total - sum(corte.duracao for corte in cortes)
    print(
        f"{len(cortes)} corte(s). Duração: {formatar_tempo(duracao_total)}"
        f" -> {formatar_tempo(duracao_final)}"
    )


def executar(opcoes: argparse.Namespace) -> None:
    # Com o caminho absoluto, um nome como "-y.mp4" não é lido como opção do ffmpeg.
    entrada = opcoes.entrada.resolve()
    saida = (opcoes.saida or entrada.with_stem(f"{entrada.stem}-cortado")).resolve()

    if not entrada.is_file():
        raise ErroUso(f"Arquivo não encontrado: {entrada}")
    if not opcoes.listar and saida.exists():
        if saida.samefile(entrada):
            raise ErroUso("A saída não pode ser o próprio arquivo de entrada.")
        if not opcoes.sobrescrever:
            raise ErroUso(f"{saida} já existe. Use --sobrescrever para substituir.")

    midia = analisar_midia(entrada)
    if not midia.tem_audio:
        raise ErroUso("O arquivo não tem áudio.")

    texto = detectar_silencios(entrada, opcoes.limiar, opcoes.duracao_minima)
    cortes = calcular_cortes(ler_silencios(texto, midia.duracao), opcoes.margem)
    if not cortes:
        print("Nenhum silêncio para cortar com esses parâmetros.")
        return

    imprimir_cortes(cortes, midia.duracao)
    if opcoes.listar:
        return

    mantidos = calcular_mantidos(cortes, midia.duracao)
    if not mantidos:
        raise ErroUso("O arquivo inteiro foi considerado silêncio. Tente um limiar menor.")

    cortar(entrada, saida, mantidos, midia.tem_video)
    print(f"Arquivo gerado: {saida}")


def main(argumentos: list[str] | None = None) -> int:
    opcoes = criar_parser().parse_args(argumentos)
    try:
        executar(opcoes)
    except (ErroUso, ErroFfmpeg) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrompido.", file=sys.stderr)
        return 130
    return 0
