"""Testes com o ffmpeg de verdade, sobre arquivos que ele mesmo gera."""

import json
import subprocess

import pytest

from corta_silencio.cli import main
from corta_silencio.ffmpeg import analisar_midia

# Som de 0 a 2 s, silêncio de 2 a 4 s e som de 4 a 6 s.
AUDIO = "aevalsrc='0.5*sin(880*PI*t)*(lt(t,2)+gte(t,4))':d=6:s=48000"
VIDEO = "testsrc2=size=160x120:rate=30:duration=6"


def gerar(*argumentos):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, argumentos)], check=True)


@pytest.fixture
def video(tmp_path):
    caminho = tmp_path / "aula 1; $(teste).mp4"
    gerar("-f", "lavfi", "-i", VIDEO, "-f", "lavfi", "-i", AUDIO, "-shortest", caminho)
    return caminho


@pytest.fixture
def audio(tmp_path):
    caminho = tmp_path / "audio.wav"
    gerar("-f", "lavfi", "-i", AUDIO, caminho)
    return caminho


def duracao_das_faixas(caminho):
    comando = ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration"]
    comando += ["-of", "json", str(caminho)]
    saida = subprocess.run(comando, check=True, capture_output=True, text=True).stdout
    return {f["codec_type"]: float(f["duration"]) for f in json.loads(saida)["streams"]}


def test_corta_video_e_mantem_audio_e_imagem_com_a_mesma_duracao(video):
    assert main([str(video), "--margem", "0.1"]) == 0

    # 6 s menos o silêncio de 2 s, que preserva 0,1 s em cada ponta: 4,2 s.
    faixas = duracao_das_faixas(video.with_stem(f"{video.stem}-cortado"))
    assert faixas["video"] == pytest.approx(4.2, abs=0.1)
    assert faixas["audio"] == pytest.approx(4.2, abs=0.1)


def test_resultado_nao_tem_mais_silencio(audio, tmp_path, capsys):
    saida = tmp_path / "saida.wav"
    assert main([str(audio), "-o", str(saida)]) == 0

    capsys.readouterr()
    assert main([str(saida), "--listar"]) == 0
    assert "Nenhum silêncio" in capsys.readouterr().out


def test_listar_nao_gera_arquivo(audio, capsys):
    assert main([str(audio), "--listar"]) == 0
    assert "1 corte(s). Duração: 00:00:06.000 -> 00:00:04.200" in capsys.readouterr().out
    assert [arquivo.name for arquivo in audio.parent.iterdir()] == ["audio.wav"]


def test_so_sobrescreve_quando_pedido(audio, tmp_path, capsys):
    saida = tmp_path / "saida.wav"
    saida.write_text("importante")
    assert main([str(audio), "-o", str(saida)]) == 1
    assert "já existe" in capsys.readouterr().err
    assert saida.read_text() == "importante"

    assert main([str(audio), "-o", str(saida), "--sobrescrever"]) == 0
    assert analisar_midia(saida).duracao == pytest.approx(4.2, abs=0.05)


def test_recusa_usar_a_entrada_como_saida(audio):
    antes = audio.read_bytes()
    assert main([str(audio), "-o", str(audio), "--sobrescrever"]) == 1
    assert audio.read_bytes() == antes


def test_video_sem_audio(tmp_path, capsys):
    caminho = tmp_path / "mudo.mp4"
    gerar("-f", "lavfi", "-i", VIDEO, caminho)
    assert main([str(caminho)]) == 1
    assert "não tem áudio" in capsys.readouterr().err


def test_arquivo_todo_em_silencio(tmp_path, capsys):
    caminho = tmp_path / "vazio.wav"
    gerar("-f", "lavfi", "-i", "anullsrc=d=3", caminho)
    assert main([str(caminho), "--margem", "0"]) == 1
    assert "arquivo inteiro" in capsys.readouterr().err


def test_centenas_de_cortes(tmp_path):
    # O filtro gerado aqui não caberia em uma linha de comando do Windows.
    caminho = tmp_path / "longo.wav"
    gerar(
        "-f", "lavfi", "-i", "aevalsrc='0.5*sin(880*PI*t)*lt(mod(t,1),0.5)':d=400:s=8000", caminho
    )
    saida = tmp_path / "saida.wav"
    assert main([str(caminho), "-o", str(saida), "-d", "0.3", "-m", "0"]) == 0
    assert analisar_midia(saida).duracao == pytest.approx(200, abs=2)


@pytest.mark.parametrize(
    "opcoes", [["-l", "10"], ["-l", "nan"], ["-d", "0"], ["-m", "-1"], ["-m", "abc"]]
)
def test_parametros_invalidos(tmp_path, opcoes):
    with pytest.raises(SystemExit) as erro:
        main([str(tmp_path / "audio.wav"), *opcoes])
    assert erro.value.code == 2


def test_arquivo_inexistente(tmp_path, capsys):
    assert main([str(tmp_path / "nao-existe.mp4")]) == 1
    assert "não encontrado" in capsys.readouterr().err
