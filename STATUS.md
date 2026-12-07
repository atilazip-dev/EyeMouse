# Retomada — EyeMouse 0.4.0

- v0.3.0 publicada no GitHub, build bem-sucedido no run 47713621366 e instalação confirmada pelo usuário. Usuário relatou cursor impreciso e perda de rastreamento após deslocar a cabeça.
- v0.4.0: implementação de prévia espelhada, marcações de referência, ampliação dos olhos, guia de recuperação com instruções direcionais, ancoragem inicial estável, diagnóstico, modelo não linear opcional, filtro adaptativo e verificação independente ampliada. Código deve passar por CI; nenhuma alegação de resultado físico ainda.
- Próxima etapa: verificar o resultado da nova compilação, corrigir erros comprovados, testar a guia no celular, medir erro e recuperação em deslocamentos pequenos. Compensação 3D e tolerâncias adaptativas ficam para ciclo posterior.
- Não utilizar gestos em operações irreversíveis antes da validação física. Chaves de debug podem mudar entre builds, exigindo reinstalação.

## Ciclo 0.5.2 Desktop

- Mantida a branch main na versão 0.4.1, com build confirmado. A correção de vida útil das imagens está nas duas branches; novo teste físico permanece necessário.
- Corrigida assinatura da função de permissões na ComponentActivity. Adicionado botão de preparação USB, validação de amostras recentes e mensagens de pausa. Pipeline Windows para executável portátil e testes. Não foram validados o executável nem a integração física neste momento.
- Próxima etapa: consultar CI e validar APK e executável em hardware real; preservar modo cursor sem cliques. O modo desktop exige ADB oficial e autorização USB; não substitui SDK Tobii.

## 0.6.0 — requisitos de transporte
USB e Bluetooth Classic são obrigatórios; Wi-Fi é opcional. Transporte Bluetooth SPP seguro no Android e ponte serial COM no Windows, protocolo comum e código de sessão, com testes de ponte simulada. USB ADB preservado. Compatibilidade física, latência e descoberta SPP pendentes; Wi-Fi não implementado. A branch main continua preservada.

## 0.6.1 — modo mouse minimalista
Desenvolvedor identificado: Átila Haber. Requisito: ponteiro sem sobreposição no Windows, cliques esquerdo/direito opcionais por fixação; padrão sem cliques para evitar conflito com softwares assistivos. USB e Bluetooth preservados. CI e validação física pendentes neste registro. Roteiro em ROADMAP.md.

## 0.6.2 — estabilização do ponteiro
Átila Haber — desenvolvedor. Relato físico: baixa precisão e tremor intenso. Novo filtro de mediana de três amostras, histerese e suavização temporal; três perfis de estabilidade. Android: somente cursor; Windows: ponteiro em todos os modos, com validação de clique ainda independente da suavização. Não altera calibração nem corrige pose 3D. Testes sintéticos de ruído, pico isolado, deslocamento sustentado e reinício. CI e medição física pendentes. Próximo: medir fixação e erro por alvo no dispositivo.

## 0.7.3 — Linux, guia facial visual
Átila Haber — desenvolvedor. Referência facial explícita com contorno inicial e opção mais baixa; registro da posição confortável após estabilidade contínua; contorno de referência congelado, olhos e boca, marcações atuais verde/laranja. Guia flutuante na calibração e no teste visual Wayland. Regravar invalida a calibração. A geometria é 2D; não há melhoria de precisão comprovada. Teste de hardware pendente.

## 0.7.4 — enquadramento automático
Átila Haber — desenvolvedor. Eliminado molde genérico e registro manual obrigatório. Prévia de rosto real com transformação de similaridade (translação, zoom e rotação apenas na exibição); contornos atuais e qualidade em pixels do sensor. Referência automática após estabilidade, tolerância limitada à geometria 2D, retomada após três amostras válidas. Não é compensação 3D nem medida de distância física. Aguardando validação física e CI.

## 0.7.6 — controle independente da imagem
Átila Haber — desenvolvedor. Prévia sem estabilização e sem referência por padrão; opção de zoom/alinhamento, espelhamento, marcações dos olhos ou contorno facial em qualquer combinação. Tons IR lineares, contraste automático e gamma exclusivos da exibição; dados de inferência preservados. Comparação física com NiViewer pendente.

## 0.7.7 — centro observado e calibração relativa
Átila Haber — desenvolvedor. Referência da webcam reiniciada no início da calibração; alvo central com contagem regressiva de três segundos após detecção válida. Ajuste afim ancorado à mediana do olhar central, aprendendo deslocamento e acoplamento de eixos. Mantidos nove alvos de treino e oito de verificação; amostras inválidas reiniciam a contagem/coleta. Testes sintéticos de deslocamento e inclinação no plano, perda de rastreamento e centro exato. Não equivale a compensação 3D; validação física pendente.
