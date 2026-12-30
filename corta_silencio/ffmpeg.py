"""Chamadas ao ffmpeg e ao ffprobe.

Os comandos são sempre listas, sem shell: um nome de arquivo com espaços ou
caracteres especiais chega ao programa como um único argumento.
"""

import json
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .trechos import Trecho


class ErroFfmpeg(Exception):
    """Falha ao executar o ffmpeg ou o ffprobe."""


@dataclass(frozen=True)
class Midia:
    duracao: float
    tem_video: bool
    tem_audio: bool


def _executar(comando: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        resultado = subprocess.run(
            comando,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError as erro:
        raise ErroFfmpeg(f"'{comando[0]}' não foi encontrado. Instale o ffmpeg.") from erro

    if resultado.returncode != 0:
        ultimas_linhas = "\n".join(resultado.stderr.strip().splitlines()[-5:])
        raise ErroFfmpeg(f"{comando[0]} falhou:\n{ultimas_linhas}")
    return resultado


def analisar_midia(entrada: Path) -> Midia:
    campos = "format=duration:stream=codec_type:stream_disposition=attached_pic"
    resultado = _executar(
        ["ffprobe", "-v", "error", "-show_entries", campos, "-of", "json", str(entrada)]
    )
    dados = json.loads(resultado.stdout)
    faixas = dados.get("streams", [])

    try:
        duracao = float(dados["format"]["duration"])
    except (KeyError, ValueError) as erro:
        raise ErroFfmpeg("Não foi possível descobrir a duração do arquivo.") from erro

    return Midia(
        duracao=duracao,
        # A capa de um MP3 aparece como faixa de vídeo, mas é só uma imagem.
        tem_video=any(
            faixa.get("codec_type") == "video"
            and not faixa.get("disposition", {}).get("attached_pic")
            for faixa in faixas
        ),
        tem_audio=any(faixa.get("codec_type") == "audio" for faixa in faixas),
    )


def detectar_silencios(entrada: Path, limiar_db: float, duracao_minima: float) -> str:
    """Roda o silencedetect e devolve o texto que ele escreve em stderr."""
    filtro = f"silencedetect=noise={limiar_db}dB:duration={duracao_minima}"
    comando = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(entrada)]
    comando += ["-map", "0:a:0", "-af", filtro, "-f", "null", "-"]
    return _executar(comando).stderr


def montar_filtro(mantidos: list[Trecho], tem_video: bool) -> str:
    """Monta o filtro que recorta cada trecho (trim/atrim) e junta tudo (concat).

    setpts/asetpts fazem cada pedaço recomeçar do tempo zero, exigência do concat.
    """
    partes = []
    entradas_concat = ""
    for i, trecho in enumerate(mantidos):
        intervalo = f"start={trecho.inicio:.6f}:end={trecho.fim:.6f}"
        if tem_video:
            partes.append(f"[0:V:0]trim={intervalo},setpts=PTS-STARTPTS[v{i}]")
            entradas_concat += f"[v{i}]"
        partes.append(f"[0:a:0]atrim={intervalo},asetpts=PTS-STARTPTS[a{i}]")
        entradas_concat += f"[a{i}]"

    saidas = "[v][a]" if tem_video else "[a]"
    partes.append(f"{entradas_concat}concat=n={len(mantidos)}:v={int(tem_video)}:a=1{saidas}")
    return ";\n".join(partes)


def _opcao_filtro_em_arquivo() -> str:
    """O ffmpeg 7 trocou a opção usada para ler o filtro de um arquivo."""
    versao = re.match(r"ffmpeg version n?(\d+)\.", _executar(["ffmpeg", "-version"]).stdout)
    if versao and int(versao[1]) < 7:
        return "-filter_complex_script"
    return "-/filter_complex"


def cortar(entrada: Path, saida: Path, mantidos: list[Trecho], tem_video: bool) -> None:
    """Gera a saída só com os trechos mantidos."""
    # Um vídeo longo pode ter centenas de cortes, e o filtro passaria do tamanho
    # máximo de uma linha de comando no Windows. Por isso ele vai em um arquivo.
    with tempfile.TemporaryDirectory() as pasta:
        arquivo_filtro = Path(pasta) / "filtro.txt"
        arquivo_filtro.write_text(montar_filtro(mantidos, tem_video), encoding="utf-8")

        comando = ["ffmpeg", "-hide_banner", "-nostats", "-y", "-i", str(entrada)]
        comando += [_opcao_filtro_em_arquivo(), str(arquivo_filtro)]
        if tem_video:
            comando += ["-map", "[v]"]
        comando += ["-map", "[a]", str(saida)]
        _executar(comando)
