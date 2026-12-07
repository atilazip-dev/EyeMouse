# EyeMouse 0.7.5 — Orbbec Astra Pro IR experimental

Átila Haber — desenvolvedor.

Este modo lê a interface de infravermelho nativo 2bc5:0403 usando o SDK OpenNI2 da Orbbec. Não é um filtro RGB. O bridge seleciona um modo GRAY16/GRAY8 suportado próximo da resolução solicitada. Não modifica firmware, potência do emissor, exposição nem ganho. O sensor de profundidade não é aberto simultaneamente. Nenhuma imagem é gravada.

## Preparar no Ubuntu

O SDK OpenNI2 para a Astra Pro original está em https://www.orbbec.com/developers/openni-sdk/ e https://github.com/orbbec/OpenNI_SDK/releases . Use a versão Linux x64. Extraia o pacote e identifique a pasta que contém Include/OpenNI.h e Redist/libOpenNI2.so (e Redist/OpenNI2/Drivers). Se já tem um visualizador que lê o sensor IR, procure a instalação existente antes de baixar novamente.

```bash
find "$HOME" /opt /usr/local -name libOpenNI2.so -print 2>/dev/null
sudo apt install g++
cd ~/avatar-ela/EyeMouse-Linux/desktop
git pull --ff-only
bash build-ir.sh "/caminho/real/da/pasta/OpenNI-Linux-x64"
bash run-linux.sh
```

O caminho acima é um exemplo: substitua pelo diretório real do SDK. A versão genérica do Ubuntu pode não incluir o driver específico da Orbbec. O script compila um pequeno programa local vinculado ao SDK existente; não altera drivers do sistema. Se o sensor não for enumerado, siga as instruções oficiais de permissões udev da versão instalada; não execute o EyeMouse como root nem dê permissões amplas aos dispositivos. Feche o visualizador do sensor antes de abrir o EyeMouse.

## Teste

1. Selecione Orbbec IR (OpenNI2). O índice /dev/video não é usado nessa modalidade.
2. Solicite 640 × 480. A resolução efetiva e a profundidade de bits aparecem no diagnóstico.
3. Inicie a webcam. O preview deve ser monocromático, com enquadramento adaptativo. O algoritmo usa o MediaPipe para delimitar os olhos e procura candidatos escuros no IR bruto dentro dos contornos palpebrais, considerando contraste e forma. Círculos sobre as pupilas somente quando ambos os candidatos forem aceitos. Não há fallback silencioso para RGB.
4. Aguarde a referência automática ficar verde. Calibre os 17 alvos e teste o ponteiro visual. Não olhe para a prévia enquanto coleta alvos.
5. Compare RMS, pior erro, disponibilidade das amostras e tremor com a captura RGB. Se os candidatos não forem encontrados, envie uma captura da interface e os diagnósticos.

A normalização de intensidade é digital, não controla a exposição física nem recupera detalhes saturados. A região escura pode corresponder à íris em vez da pupila, dependendo do contraste, reflexos, resolução e iluminação. O modelo facial treinado em imagens convencionais pode falhar no IR. Os limites são experimentais, não validação clínica. Em Wayland ainda é um laboratório visual, sem mouse global. O SDK e o hardware específico precisam de validação física. Não acrescente iluminação IR externa ou altere a potência do emissor para este teste.
