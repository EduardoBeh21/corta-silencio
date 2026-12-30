# corta-silencio

Ferramenta de linha de comando que encontra os trechos silenciosos de um vídeo ou áudio e gera um arquivo sem eles. Serve para tirar as pausas de aulas, entrevistas e gravações de tela antes da edição.

Feita em Python só com a biblioteca padrão. O trabalho com mídia é do [ffmpeg](https://ffmpeg.org/).

## Como rodar

Você precisa de Python 3.10 ou mais novo e do `ffmpeg` (com o `ffprobe`) no PATH.

```bash
python -m venv .venv
source .venv/bin/activate      # no Windows: .venv\Scripts\activate
pip install -e ".[dev]"

corta-silencio aula.mp4 --listar   # só mostra o que seria cortado
corta-silencio aula.mp4            # gera aula-cortado.mp4
```

Exemplo de saída:

```
  1  00:00:02.100 -> 00:00:03.900  (1.80 s)
1 corte(s). Duração: 00:00:06.000 -> 00:00:04.200
```

| Opção | Padrão | O que faz |
| --- | --- | --- |
| `-l`, `--limiar` | `-35` | Volume, em dB, abaixo do qual o som conta como silêncio |
| `-d`, `--duracao-minima` | `0.5` | Menor silêncio considerado, em segundos |
| `-m`, `--margem` | `0.1` | Silêncio preservado em cada ponta do corte, em segundos |
| `-o`, `--saida` | `<entrada>-cortado.<ext>` | Arquivo gerado |
| `--listar` | | Mostra os cortes sem gerar arquivo |
| `--sobrescrever` | | Substitui a saída se ela já existir |

Se a gravação tem ruído de fundo e nada é cortado, suba o limiar (por exemplo, `-l -28`). Se a fala está sendo cortada, desça o limiar ou aumente a margem.

## Como funciona

1. O `ffprobe` informa a duração e se há faixa de vídeo e de áudio.
2. O filtro `silencedetect` do ffmpeg escreve o início e o fim de cada silêncio.
3. O programa encolhe cada silêncio pela margem e calcula os trechos que ficam.
4. O ffmpeg recorta esses trechos (`trim` e `atrim`) e junta tudo (`concat`).

## Decisões técnicas

- **Recodificar em vez de copiar.** Copiar o vídeo sem recodificar seria mais rápido, mas só permite cortar em quadros-chave, e o corte sairia fora do lugar.
- **`trim` + `concat`.** Cada pedaço de vídeo anda junto com o seu pedaço de áudio, então pequenas diferenças não se acumulam ao longo do arquivo.
- **Filtro em arquivo temporário.** Com centenas de cortes, o filtro passa do limite de tamanho da linha de comando no Windows.
- **`subprocess` com lista e sem shell.** O nome do arquivo nunca é interpretado como comando.
- **Cálculo separado do ffmpeg.** `trechos.py` só tem funções puras, fáceis de testar.

## Testes

```bash
ruff check .
pytest
```

Os testes de ponta a ponta geram vídeos e áudios curtos com o próprio ffmpeg, cortam e conferem o resultado.

## Limitações

- Usa só a primeira faixa de vídeo e a primeira de áudio. Legendas e outras faixas não vão para a saída.
- O arquivo é recodificado com as opções padrão do ffmpeg para a extensão escolhida.
- Silêncio aqui é volume baixo. A ferramenta não sabe diferenciar fala de ruído.
- Se o ffmpeg falhar no meio do corte, pode sobrar um arquivo de saída incompleto.

## Licença

[MIT](LICENSE)
