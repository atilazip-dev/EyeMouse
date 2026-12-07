# EyeMouse Linux 0.7.3 — Átila Haber, desenvolvedor

Protótipo x86-64 para Ubuntu 22.04/24.04 ou distribuições compatíveis, Python 3.10–3.12, sessão Xorg, monitor único. Não é uma versão Windows executada pelo WSL. Wayland: laboratório visual disponível, sem injeção de ponteiro global. A calibração e o cursor de teste funcionam dentro da janela; Esc/F8 locais interrompem. O controle global continua exclusivo de Xorg. O modo Linux controla somente ponteiro; cliques físicos e seleção por software assistivo externo permanecem disponíveis. Sem ADB, servidor de rede ou celular nesta modalidade.

## Preparar e identificar as câmeras

```bash
sudo apt update
sudo apt install git python3-venv python3-tk curl v4l-utils x11-xserver-utils libgl1
lsusb
v4l2-ctl --list-devices
ls -l /dev/v4l/by-id/
echo "$XDG_SESSION_TYPE"
```

Se a sessão for Wayland, mantenha-a: a aplicação inicia automaticamente em modo laboratório visual. Para controle global Xorg, selecione Ubuntu on Xorg somente se disponível. Não execute o EyeMouse como root. Se houver erro de permissão na câmera, verifique permissões/ACL do dispositivo; não aplique chmod 777.

A Orbbec Astra Pro original oferece RGB por UVC/V4L2 e profundidade por OpenNI2. RGB é suficiente para este protótipo. A Anker 2K usa a interface de vídeo padrão se identificada pelo V4L2. O modelo exato ainda não foi confirmado. Não instale firmware nem driver proprietário de profundidade apenas para testar RGB.

```bash
v4l2-ctl -d /dev/video0 --list-formats-ext
v4l2-ctl -d /dev/video1 --list-formats-ext
```

Use os nós corretos listados para cada câmera; dispositivos podem expor mais de um nó. Não presuma que /dev/video0 é a Orbbec. 

## Python 3.14 (Ubuntu 26.04)

O runtime fixado necessita Python 3.10–3.12. Não altere o Python do sistema. Instale o uv pelo site oficial https://docs.astral.sh/uv/getting-started/installation/ e execute:

```bash
uv python install 3.12
PYTHON="$(uv python find --managed-python 3.12)" bash install-linux.sh
```

## Instalar o aplicativo

```bash
git clone --branch linux-webcam --single-branch https://github.com/atilazip-dev/EyeMouse.git EyeMouse-Linux
cd EyeMouse-Linux/desktop
bash install-linux.sh
bash run-linux.sh
```

A instalação baixa dependências fixadas em ambiente virtual local e o modelo oficial Face Landmarker. O download usa HTTPS e verificação de tamanho, ainda sem hash fixado. A execução de teste carrega o modelo com um quadro sintético. Não grava imagens. Para atualizar, revise as alterações e use git pull na branch linux-webcam. Para remover, exclua apenas a pasta clonada quando não precisar mais.

## Teste de ambas as câmeras

Escolha o dispositivo no seletor, V4L2 e inicialmente 1280 × 720 para a Astra Pro; para a Anker compare 1280 × 720 e 2560 × 1440 se suportado. Inicie a prévia. O contorno azul inicial é um molde aproximado, com posição mais baixa opcional. Enquadre-se confortavelmente e clique em Gravar / regravar posição confortável. Após 700 ms de estabilidade, o contorno azul passa a representar a geometria facial capturada, sem armazenar fotos. O verde indica alinhamento válido e o laranja pede ajuste. Regravar invalida a calibração anterior. O guia flutuante fica visível durante os alvos e o teste visual, salvo se desmarcado. Olhe para o alvo amarelo, não para a prévia, durante a coleta; use o guia quando precisar recuperar a posição. A referência é 2D e não compensa movimentos tridimensionais. Em seguida, registre a resolução efetiva e a largura mínima dos olhos em pixels, amostras processadas/s, tempo de análise e erros RMS/pior erro da calibração. Mantenha iluminação e distância comparáveis. Use somente ponteiro e perfil Estável. Calibre no monitor com 17 alvos. No Wayland, use Testar ponteiro visual; o ponto amarelo é desenhado somente dentro da janela de teste. Esc/F8 com foco nessa janela interrompem. No Xorg, F8 global interrompe o controle e restaura a janela. Desligar webcam encerra a captura. A prévia é desativada durante o controle. Perda de rastreamento interrompe movimentos. Não é validação clínica.

## Próxima etapa de pesquisa: profundidade

O SDK oficial OpenNI2 para Astra está em https://www.orbbec.com/developers/openni-sdk/ e https://github.com/orbbec/OpenNI_SDK. Instalação varia com a versão: leia o README da distribuição x64 e suas regras udev. O OpenCV pré-compilado por pip não deve ser presumido compatível com OpenNI2. Antes de integrar profundidade, valide separadamente o sensor e a sincronização RGB-D; isso exige a câmera física. A geometria atual do rosto é 2D. Nenhuma promessa de ganho de precisão ou rastreamento infravermelho das pupilas.
