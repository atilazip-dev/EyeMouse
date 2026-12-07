# EyeMouse 0.7.0 — captura direta pelo PC (alpha experimental)

Átila Haber — Desenvolvedor

Este modo experimental usa a webcam do Windows em vez do celular. O modo USB/Bluetooth existente é preservado. Não precisa de ADB, pareamento ou conexão externa quando a fonte é a webcam. O receptor de celular ainda abre sua porta local 127.0.0.1:8765 ao iniciar; ela deve estar livre. Não há gravação de imagens. O modelo MediaPipe é incluído no pacote portátil.

## Como testar
1. Baixe e extraia integralmente o artefato EyeMouse-Webcam-Windows. Não mova apenas o EXE: mantenha a pasta _internal ao lado. Abra EyeMouse-Webcam.exe.
2. No Windows, permita acesso à câmera por aplicativos de área de trabalho. Feche programas que ocupem a webcam.
3. Em Fonte de rastreamento, escolha índice 0, resolução 1280 × 720 e DirectShow. Clique Iniciar / trocar webcam. A imagem espelhada identifica a câmera real. Tente índice 1 para a segunda câmera; se falhar, experimente Media Foundation. Os índices podem variar com o backend. A resolução é solicitada, não garantida: o diagnóstico informa a resolução efetivamente entregue.
4. Centralize o rosto, mantenha a cabeça estável; a linha azul indica a referência registrada. Pontos verdes indicam amostra aceita, laranja indica ajuste. A prévia é mostrada na janela de configuração; durante calibração ou controle, a janela de vídeo não é renderizada para reduzir carga. F8 pausa o ponteiro e restaura a janela. O botão Desligar webcam / usar celular encerra a captura.
5. Escolha Somente ponteiro e Estável. Calibre no monitor principal com 17 alvos; clique Iniciar mouse minimalista. F8 para interromper. Não habilite cliques antes da validação.
6. Repita com a segunda câmera, sob a mesma iluminação, distância e posição. Compare resolução real, amostras/s, tempo de análise, menor largura ocular em pixels, RMS e pior erro de calibração. Observe tremor durante cinco segundos em um ponto fixo e transições entre alvos.

A indicação de tempo é a análise local após a leitura da imagem, não latência câmera-cursor. A taxa mostrada é de amostras processadas, não FPS nominal. A geometria facial é um controle de referência 2D, não compensação 3D. Uma câmera por vez; fusão multicâmera, GPU dedicada e precisão clínica não implementadas. Nenhum teste físico da Ompec Pro ou de outro modelo específico foi realizado. O modo usa OpenCV e MediaPipe Face Landmarker com 478 marcos; não é emulação Tobii.
