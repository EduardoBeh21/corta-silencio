import pytest

from corta_silencio.trechos import (
    Trecho,
    calcular_cortes,
    calcular_mantidos,
    formatar_tempo,
    ler_silencios,
)

SAIDA = """
  Metadata:
    title           : silence_start: 99
[silencedetect @ 0000021a] silence_start: 1.5
[silencedetect @ 0000021a] silence_end: 3.25 | silence_duration: 1.75
[silencedetect @ 0000021a] silence_start: 8
"""


def test_le_silencios_e_ignora_metadados():
    assert ler_silencios(SAIDA, 10) == [Trecho(1.5, 3.25), Trecho(8, 10)]


def test_inicio_negativo_vira_zero():
    saida = (
        "[silencedetect @ 0x1] silence_start: -0.002\n"
        "[silencedetect @ 0x1] silence_end: 1 | silence_duration: 1.002\n"
    )
    assert ler_silencios(saida, 5) == [Trecho(0, 1)]


def test_saida_sem_silencio():
    assert ler_silencios("frame=100 fps=25", 10) == []


def test_margem_encolhe_o_corte_dos_dois_lados():
    assert calcular_cortes([Trecho(1, 3)], margem=0.25) == [Trecho(1.25, 2.75)]


def test_margem_maior_que_o_silencio_descarta_o_corte():
    assert calcular_cortes([Trecho(1, 1.5)], margem=0.25) == []


@pytest.mark.parametrize(
    ("cortes", "esperado"),
    [
        ([], [Trecho(0, 10)]),
        ([Trecho(2, 4)], [Trecho(0, 2), Trecho(4, 10)]),
        ([Trecho(0, 4)], [Trecho(4, 10)]),
        ([Trecho(6, 10)], [Trecho(0, 6)]),
        ([Trecho(0, 10)], []),
    ],
)
def test_trechos_mantidos(cortes, esperado):
    assert calcular_mantidos(cortes, 10) == esperado


def test_formatar_tempo():
    assert formatar_tempo(0) == "00:00:00.000"
    assert formatar_tempo(3725.5) == "01:02:05.500"
    assert formatar_tempo(59.9996) == "00:01:00.000"
