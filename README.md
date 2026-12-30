# Click Guide

Aplicativo desktop para montar e tocar guias musicais em apresentações ao vivo. O player não renderiza a música inteira: um produtor mistura blocos curtos, um buffer circular de tamanho fixo segura esses blocos e o callback do áudio só copia o que já está pronto.

Python e um sistema operacional comum não garantem áudio em tempo real estrito. O desenho reduz atraso e evita crescimento de memória, mas não promete ausência absoluta de falhas. Se o computador apresentar underruns repetidos, o caminho seguinte é uma camada nativa (JACK ou um callback em C) no lugar do produtor em Python. O callback atual já está isolado para essa troca.

## O que o programa faz

- Editor de músicas em 3/4, 4/4 e 6/8, com BPM, duração em minutos e click por posição do compasso.
- Contagem inicial opcional e Intro opcional, usando áudios compartilhados.
- Configuração do dispositivo de saída, do buffer e dos arquivos de áudio.
- Player com playlist, volume e comandos de play, stop, anterior e próxima.
- MIDI Learn para o controlador, com soft takeover no fader de volume.
- Músicas e playlists em JSON. Não é preciso exportar WAV ou MP3 para tocar.
- Funciona offline depois de instalado.

## Requisitos

- Python 3.10 ou superior (testado em 3.12)
- Tkinter
- PortAudio (via `sounddevice`)
- FFmpeg, apenas para MP3 e para formatos que o SoundFile não abre
- Opcional: controlador MIDI e `python-rtmidi`

A mesma base de código roda em **Linux**, **macOS** e **Windows**. Os caminhos usam `pathlib` e as pastas de dados ficam ao lado do projeto (ou do executável).

### Debian / Ubuntu

```bash
sudo apt update
sudo apt install python3 python3-venv python3-tk ffmpeg libportaudio2
```

### Fedora

```bash
sudo dnf install python3 python3-tkinter ffmpeg portaudio
```

### macOS

```bash
brew install python-tk portaudio ffmpeg
```

Use o Python do Homebrew ou o instalador de [python.org](https://www.python.org/downloads/) (com Tcl/Tk).

### Windows

1. Instale [Python 3.10+](https://www.python.org/downloads/) marcando **tcl/tk and IDLE** e **Add python.exe to PATH**.
2. Para exportar MP3, instale o [FFmpeg](https://ffmpeg.org/download.html) e deixe-o no `PATH`.
3. O PortAudio vem com o pacote `sounddevice` no pip; em geral não é preciso instalar nada aparte.

## Instalação rápida

### Linux / macOS

```bash
./scripts/setup.sh
./scripts/run.sh
```

### Windows

```bat
scripts\setup.bat
scripts\run.bat
```

### Manual (qualquer SO)

Na pasta do projeto:

```bash
python3 -m venv .venv
```

Linux/macOS: `source .venv/bin/activate`  
Windows: `.venv\Scripts\activate`

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

Também funciona `python -m click_guide`.

## Executar

```bash
./scripts/run.sh          # Linux / macOS
scripts\run.bat           # Windows
python app.py             # com o venv ativo
```

Checagem sem abrir a janela:

```bash
python app.py --check
```

Validação completa (dependências + `--check` + testes):

```bash
./scripts/validate.sh     # Linux / macOS
scripts\validate.bat      # Windows
```
## Arquivos de áudio

Os samples são de todas as músicas, não de uma música só. Eles ficam em Configurações e são carregados uma vez, já na taxa e no número de canais da saída.

| Identificador | Uso |
|---|---|
| Click 1 | Click principal |
| Click 2 | Click secundário |
| Intro | Chamada antes da contagem |
| 1 a 4 | Contagem numérica |
| 5 e 6 | Opcionais |

O projeto já aponta para os WAV da pasta `audios/`. Prefira WAV na apresentação. Cada arquivo pode ser ouvido pelo botão Testar.

Os clicks que acompanham o protótipo duram cerca de um segundo. Em andamentos rápidos eles se sobrepõem. Há um limite de 32 vozes simultâneas e uma saturação leve para a soma não estourar o sinal. Clicks curtos soam mais limpos.

## Dispositivo e buffer

Em Configurações, escolha a saída, a taxa (44100, 48000 ou 96000), o bloco e o buffer em milissegundos. Aplicar áudio reabre o stream e prepara as amostras de novo. Se o dispositivo salvo não existir na próxima abertura, o programa avisa e oferece a saída padrão.

O valor inicial do buffer é **150 ms**, com bloco de 512 amostras. Nesta máquina, 80 ms chegou a gerar um alerta do PortAudio; 120 ms e 150 ms não geraram underrun numa passagem curta. O detalhe está em [Resultados dos testes](#resultados-dos-testes). Se o diagnóstico mostrar underruns, aumente o buffer antes de diminuir o bloco.

## Como o tempo é calculado

O relógio é a sequência de amostras entregue ao dispositivo, não `time.sleep()`. Cada evento usa a posição absoluta `round(índice * duração * taxa)`. O erro de cada click fica em no máximo meia amostra e não se acumula de compasso em compasso.

- Em 3/4, 4/4 e 6/8, o BPM é o número de semínimas por minuto. Cada posição do compasso é uma semínima.
- O 6/8 segue o mesmo andamento do 4/4, só que com seis clicks por compasso.

A duração em minutos é só o trecho musical. A contagem acontece antes e não entra nessa conta. Um click entra se o início dele é anterior ao fim da duração. Se o tempo acaba exatamente em cima de uma posição, essa posição não toca. Se acaba no meio do compasso, o compasso não é completado.

### Contagem

- 3/4: Intro opcional e depois 1, 2, 3.
- 4/4: Intro opcional e depois 1, 2, 3, 4.
- 6/8: Intro opcional (um tempo) e depois seis clicks de contagem.

O padrão do 6/8 é `1, 2, 3, 4, 2, 3`: as quatro primeiras posições usam os arquivos 1 a 4, e as duas últimas reutilizam 2 e 3. Não é obrigatório ter arquivos 5 e 6. O mapa pode ser trocado em Configurações; se apontar para 5 ou 6, esses arquivos passam a ser exigidos.

A Intro não leva click. Cada número da contagem toca junto com o click daquela posição. A música recomeça no próximo primeiro tempo.

## MIDI

O programa não assume os códigos do M-VAVE SMC-Mixer. Em Configurações:

1. Escolha a porta do aparelho. Ele conecta na hora e o mapeamento salvo para ele é restaurado.
2. Escolha a função: volume, play, play sem intro, stop, anterior ou próxima.
3. Clique em Aprender MIDI e mova o controle. O comando aprendido é salvo para esse aparelho.

Cada aparelho tem o próprio mapeamento, identificado pelo nome sem o número da porta, que o sistema pode mudar. Ao abrir, o programa reconecta o último aparelho usado; se ele não estiver presente, usa outro que já tenha mapeamento.

Os botões podem estar em canais diferentes. São aceitos tanto os que enviam 127 ao apertar e 0 ao soltar quanto os que enviam apenas 0 a cada toque, como os de transporte do SMC-Mixer via Bluetooth.

O fader de volume usa soft takeover: se a posição física não coincidir com o volume do programa, o valor é ignorado até o fader cruzar o volume atual. Isso evita um salto quando o controlador é conectado no meio da música.

O MIDI não altera os widgets diretamente e não é necessário para o áudio. Se a porta cair, a reprodução continua. Play, stop, anterior e próxima também funcionam pelo teclado quando o foco não está num campo de texto: Espaço, seta esquerda e seta direita.

## Playlist

Adicionar uma música não altera o JSON dela. A playlist guarda apenas os caminhos. Eles ficam relativos à pasta do projeto quando o arquivo está dentro dela, para a pasta poder ser copiada para outro computador.

Selecionar uma música, ir para a próxima ou voltar não inicia a reprodução. Play começa da contagem. Stop interrompe na hora e descarta o áudio que já estava no buffer. No fim da música o player para e não avança sozinho.

## Modo Palco

O botão Modo Palco (ou F11) troca a janela por uma barra compacta na parte de baixo da tela, sempre visível, com anterior, play, play sem intro, stop e próxima, além da música atual, da seguinte e do tempo. MIDI e atalhos de teclado continuam valendo, e a reprodução não é interrompida ao entrar ou sair. Arraste pelo nome da música para mudar a barra de lugar. Para voltar, use Sair, Esc ou F11.

## Exportação

WAV e MP3 continuam disponíveis no editor, em segundo plano, pelo mesmo cálculo de eventos do player. A exportação não é necessária para tocar. Pare a reprodução antes de exportar, para não disputar o processador com o áudio ao vivo.

## Diagnóstico e logs

O log fica em `logs/click_guide.log`. Ele registra abertura, stream, play, stop, troca de música, falha de arquivo, MIDI e underruns. O callback de áudio não escreve no disco: só incrementa contadores, e a interface registra o ocorrido depois.

A tela de configurações mostra dispositivo, taxa, buffer, underruns, alertas do PortAudio, estado do MIDI, memória e uma estimativa de CPU. No Linux usa `/proc`; no macOS e no Windows usa APIs nativas. Se algum número não estiver disponível, o restante do diagnóstico continua.

## Testes

```bash
source .venv/bin/activate
python -m unittest discover -s tests -v
```

Uma passagem longa do mixer, sem esperar o relógio de parede, usa a variável `CLICK_GUIDE_STRESS_SECONDS` com a duração musical em segundos. O padrão da suíte é 120. Duas horas musicais correspondem a `7200`.

## Empacotamento

Gere o pacote **no mesmo sistema operacional** em que ele será executado. O PyInstaller **não faz cross-compile**: um `.exe` do Windows só sai de um PC Windows; o binário Linux/macOS só sai do respectivo sistema. Não dá para gerar o executável do Windows a partir do Linux (nem o contrário).

**Linux / macOS** (no próprio sistema):

```bash
./scripts/setup.sh   # se ainda não tiver o ambiente
./scripts/build.sh   # → dist/ClickGuide/ClickGuide
```

**Windows** (obrigatoriamente em uma máquina, VM ou CI Windows):

```bat
scripts\setup.bat
scripts\build.bat
```

O resultado no Windows fica em `dist\ClickGuide\ClickGuide.exe`.

**Instalador do Windows** (precisa do [Inno Setup](https://jrsoftware.org/isinfo.php): `winget install --id JRSoftware.InnoSetup --scope user`):

```bat
scripts\installer.bat
```

Ele gera o pacote e cria `dist\ClickGuide-Setup-VERSAO.exe`, o único arquivo a distribuir. A versão vem de `click_guide/__init__.py`. A instalação é por usuário, em `%LOCALAPPDATA%\Programs\Click Guide`, sem pedir administrador, porque o programa grava ao lado do executável. Atualizar ou desinstalar preserva músicas, playlists, áudios e configurações. O conteúdo atual dessas pastas no projeto vai junto como dados iniciais.

Os scripts instalam o PyInstaller, rodam `click_guide.spec` e copiam `audios/`, `configuracoes/`, `musicas/` e `playlists/` para ao lado do executável. Distribua a **pasta inteira** `dist/ClickGuide/` (ou `dist\ClickGuide\`), não só o binário. A pasta precisa permitir gravação (logs e configs). No macOS, se o Gatekeeper bloquear, use Abrir pelo menu de contexto.

## Solução de problemas

- **Não há som.** Confira o dispositivo em Configurações e use Reconectar. O usuário do Linux precisa acessar o áudio (PipeWire, PulseAudio ou o grupo `audio`).
- **O click falha ou atrasa.** Aumente o buffer. Feche programas que carreguem o processador. Prefira WAV na taxa da interface para evitar conversão.
- **O dispositivo sumiu.** O programa mantém a janela aberta, registra o erro e espera um novo dispositivo. A reprodução não continua sozinha por uma saída que não existe mais.
- **MIDI não aparece.** Instale `python-rtmidi` e confira o cabo. A ausência de MIDI não impede o áudio.
- **Música antiga não abre os mesmos arquivos.** O formato anterior guardava um caminho de áudio dentro de cada música. Ao carregar, o programa converte a duração e o compasso. Os caminhos antigos só preenchem as configurações gerais se elas ainda estiverem vazias.
- **Exportar MP3 falha.** Instale o FFmpeg. WAV não depende dele.

## Resultados dos testes

Ambiente: Linux, Python 3.12.3, PortAudio sobre PipeWire, dispositivo padrão `default`, 44100 Hz, estéreo, bloco de 512 amostras. Não havia controlador M-VAVE SMC-Mixer conectado.

Suíte automatizada, incluindo a construção das três telas:

- Tempo e compassos 3/4, 4/4 e 6/8, inclusive duração parcial e contagem fora da duração.
- Migração do `audios/musica.json` antigo e gravação do formato novo sem caminhos de áudio.
- Playlist: incluir, reordenar, remover, arquivo ausente e carga de volta, sem alterar a música.
- Play, stop, próxima e anterior sem disparar a reprodução, e fim de música sem avançar a lista.
- Stop descarta o buffer já preparado. A troca de música não deixa o sample anterior tocar.
- Volume muda durante a reprodução sem reabrir o stream.
- Doze ciclos de play/stop não aumentam a quantidade de threads.
- Cinco segundos de consumo em tempo real do anel, com 150 ms de buffer: 0 underruns.
- Duas horas de posições de click conferidas contra o tempo ideal, com erro de no máximo meia amostra.
- Cento e vinte segundos musicais pelo mixer de streaming, mais rápido que o tempo real e sem pico relevante de memória.

Medição no dispositivo real, com os WAV do projeto, volume baixo, cerca de 9 segundos de música, mudança de volume e 8 ciclos de play/stop em cada buffer:

| Buffer | Underruns do anel | Alertas do PortAudio | Maior bloco misturado |
|---|---|---|---|
| 80 ms | 0 | 1 | 18,4 ms |
| 120 ms | 0 | 0 | 2,5 ms |
| 150 ms | 0 | 0 | 2,2 ms |

O bloco de 512 amostras dura 11,6 ms nessa taxa. O padrão ficou em 150 ms porque 80 ms já encostou num alerta do dispositivo.

Duas horas de música em 6/8 foram geradas pelo caminho de streaming em 58,6 segundos de relógio (cerca de 123 vezes o tempo real). O pico de memória atribuído pelo tracemalloc durante essa geração foi de 6,5 KB, porque os blocos são reutilizados.

### O que ainda não foi validado em hardware

- Duas horas contínuas saindo pelo alto-falante ou pela interface de áudio. A geração dessas duas horas foi real; a escuta contínua, não.
- Desconectar e reconectar o cabo ou o dispositivo no meio da música.
- O M-VAVE SMC-Mixer físico: a leitura de porta, o MIDI Learn e o soft takeover têm teste automático, mas nenhum controle real foi movido.
- Empacotamento e execução contínua em macOS e Windows. A estrutura e os scripts já cobrem os três SO; o hardware validado nesta passagem foi Linux.

Não trate essa passagem curta como aprovação de um evento inteiro. Faça um ensaio com a saída, o buffer e o controlador que serão usados no dia.
