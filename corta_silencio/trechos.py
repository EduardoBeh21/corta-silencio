"""Cálculo dos trechos. Aqui só há funções puras: nada chama o ffmpeg."""

import re
from dataclasses import dataclass

# Linhas que o filtro silencedetect escreve:
#   [silencedetect @ 0x55d0] silence_start: 1.5
#   [silencedetect @ 0x55d0] silence_end: 3.2 | silence_duration: 1.7
_LINHA_SILENCIO = re.compile(
    r"^\[[^\]]*silencedetect[^\]]*\]\s+silence_(start|end):\s*(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)",
    re.MULTILINE,
)


@dataclass(frozen=True)
class Trecho:
    """Intervalo de tempo em segundos."""

    inicio: float
    fim: float

    @property
    def duracao(self) -> float:
        return self.fim - self.inicio


def ler_silencios(saida_ffmpeg: str, duracao_total: float) -> list[Trecho]:
    """Transforma o texto do silencedetect em uma lista de trechos silenciosos."""
    silencios = []
    inicio = None

    for tipo, valor in _LINHA_SILENCIO.findall(saida_ffmpeg):
        segundos = float(valor)
        if tipo == "start":
            inicio = max(segundos, 0.0)
        elif inicio is not None:
            silencios.append(Trecho(inicio, min(segundos, duracao_total)))
            inicio = None

    # O arquivo terminou em silêncio e o ffmpeg não informou o fim.
    if inicio is not None and inicio < duracao_total:
        silencios.append(Trecho(inicio, duracao_total))

    return silencios


def calcular_cortes(silencios: list[Trecho], margem: float) -> list[Trecho]:
    """Encolhe cada silêncio pela margem, para não cortar rente à fala."""
    cortes = []
    for silencio in silencios:
        corte = Trecho(silencio.inicio + margem, silencio.fim - margem)
        if corte.duracao > 0:
            cortes.append(corte)
    return cortes


def calcular_mantidos(cortes: list[Trecho], duracao_total: float) -> list[Trecho]:
    """Devolve o que sobra do arquivo depois de tirar os cortes."""
    mantidos = []
    posicao = 0.0
    for corte in cortes:
        if corte.inicio > posicao:
            mantidos.append(Trecho(posicao, corte.inicio))
        posicao = corte.fim
    if posicao < duracao_total:
        mantidos.append(Trecho(posicao, duracao_total))
    return mantidos


def formatar_tempo(segundos: float) -> str:
    """Formata como HH:MM:SS.mmm."""
    milissegundos = round(segundos * 1000)
    horas, resto = divmod(milissegundos, 3_600_000)
    minutos, resto = divmod(resto, 60_000)
    segundos_inteiros, milissegundos = divmod(resto, 1000)
    return f"{horas:02}:{minutos:02}:{segundos_inteiros:02}.{milissegundos:03}"
