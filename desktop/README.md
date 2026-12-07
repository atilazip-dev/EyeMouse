# EyeMouse Desktop (0.6.2-desktop-alpha)

**Átila Haber — Desenvolvedor**

Protótipo experimental gratuito de rastreamento ocular pelo celular para o computador. O Android estima a posição das íris com a câmera frontal e envia somente duas coordenadas normalizadas e um sinal de validade. O computador calibra essas coordenadas para o monitor. Não é uma emulação do SDK ou dispositivo Tobii; aplicações que aceitam o mouse do sistema podem ser testadas, mas aplicações que exigem o SDK Tobii precisarão de uma integração própria.

## Requisitos iniciais

- Android 9 ou posterior, câmera frontal, cabo USB de dados e o APK desta branch.
- Windows de 64 bits. A distribuição portátil produzida pelo CI inclui o Python; para rodar pelo código-fonte, use Python 3.10+ e Tkinter.
- Android SDK Platform-Tools (adb), disponível em https://developer.android.com/tools/releases/platform-tools.
- Monitor principal, inicialmente apenas um monitor. Não requer root, servidor na internet, conta ou mensalidade.

## Conexão USB

1. No Windows, extraia o pacote EyeMouse-Desktop-Windows e abra EyeMouse-Desktop.exe. Alternativamente, use o pacote EyeMouse-Desktop-source e execute `python eyemouse_desktop.py`. O executável experimental ainda não possui assinatura comercial.
2. Ative as opções do desenvolvedor e a depuração USB no Android somente para um computador de confiança. Conecte o cabo e autorize a chave desse computador. No receptor, clique em **Preparar conexão USB**. O programa procura ADB no PATH ou na pasta platform-tools ao lado do executável. Se preferir, execute `adb devices` e `adb reverse tcp:8765 tcp:8765` manualmente. O botão recusa múltiplos aparelhos e não substitui encaminhamentos existentes para outros destinos.
3. Abra o EyeMouse no celular, toque em **Controlar computador (USB / Bluetooth)**, informe os oito caracteres exibidos no Windows e toque em **Conectar via USB**. O modo computador não requer ativar o serviço de acessibilidade do Android.
4. Fixe o celular abaixo do monitor, câmera frontal voltada para o rosto. Ajuste o enquadramento até aparecer a mensagem de posição correta. A marca azul indica a pose inicial; verde indica posição aceitável; laranja indica que é necessário reposicionar.
5. No Windows, clique em **Calibrar no monitor**, olhe para cada alvo amarelo sem mover a cabeça. São nove pontos de ajuste e oito de verificação. Se for reprovado, reposicione o telefone e tente novamente.
6. Após aprovação, clique em **Iniciar mouse minimalista**. Teste movimentos em uma área inofensiva. O modo padrão é somente ponteiro; cliques oculares são opcionais.
7. Pressione F8 no teclado do Windows para interromper (mesmo fora da janela), ou use o botão Parar. Desconectar o celular, sair da tela Android ou perder rastreamento impede novos movimentos; após desconectar/reconectar, recalibre.
8. Ao terminar, feche o programa, execute `adb reverse --remove tcp:8765` e desative a depuração USB se não precisar dela.

## Conexão Bluetooth Classic (sem ADB)

1. Ative Bluetooth no Windows e no Android e pareie os dois dispositivos nas configurações do sistema.
2. Abra o receptor EyeMouse Desktop, copie o código mostrado e abra o modo computador no telefone. Toque em Conectar via Bluetooth, permita Dispositivos próximos no Android 12+ e escolha o computador pareado. O telefone anuncia o serviço EyeMouse SPP durante até 90 segundos.
3. No Windows, abra Configurações > Bluetooth e dispositivos > Dispositivos > Mais configurações de Bluetooth > Portas COM. Adicione uma porta de **saída** para o telefone (serviço EyeMouse SPP/Serial Port), se ainda não existir. Se a porta não aparecer, confirme que o telefone está anunciando o serviço e que o adaptador suporta Bluetooth Classic/SPP. Recomece no celular caso o tempo expire.
4. No receptor, clique Atualizar portas COM, selecione a porta de saída correspondente ao telefone e clique Conectar Bluetooth. Não selecione uma porta de outro equipamento. Se o pareamento falhar, verifique a porta e o código antes de repetir.
5. Alinhe a cabeça e realize a calibração no monitor como no USB. Não é necessário ativar depuração USB para Bluetooth. Só um transporte de cada vez; para trocar, pare a sessão e recalibre.

O Bluetooth utiliza RFCOMM autenticado do Android, verifica o endereço do PC escolhido e valida o código da sessão no receptor. O PC precisa suportar portas COM virtuais SPP. Não é Bluetooth LE nem perfil HID; requer o receptor EyeMouse. Compatibilidade com adaptadores e latência ainda não foram verificadas em aparelhos físicos.

Para executar a partir do código-fonte, instale `python -m pip install pyserial==3.5`. O pacote Windows portátil inclui a dependência.

## Estabilização do ponteiro

Escolha Estável (padrão), Equilibrado ou Responsivo antes de iniciar. A mediana de três amostras rejeita picos isolados, e a histerese mantém o cursor imóvel diante de pequenas oscilações. Estável pode dificultar movimentos curtos; Responsivo reduz essa zona. O filtro não corrige erros sistemáticos de calibração. Compare perfis em área segura, somente ponteiro. No Android a mudança se aplica somente ao modo cursor.

## Mouse minimalista e integração

Escolha **Somente ponteiro** para usar um programa assistivo externo que já faz seleção por fixação. O EyeMouse movimenta o ponteiro do Windows, minimiza sua janela e não cria painel sobre o outro programa. Os botões físicos continuam disponíveis. F8 para interromper.

Se o software externo não gera cliques, escolha **Clique esquerdo por fixação** ou **Clique direito por fixação** (um tipo por sessão), com tempo de 1, 1,5, 2 ou 3 segundos. Os cliques padrão do Windows via SendInput exigem validação independente com RMS <= 6% e pior erro <= 10%. São bloqueados em perda de rastreamento, movimento instável, botão físico pressionado ou amostra vencida. Não repetem no mesmo alvo até afastar o olhar. Os limites são experimentais. Não use dois sistemas de fixação simultaneamente.

O receptor não emula Tobii ou HID físico. O Windows pode restringir eventos para processos elevados. A integração com terceiros e os cliques reais ainda exigem teste físico.

## Segurança e limitações

O receptor escuta exclusivamente 127.0.0.1, com um código aleatório por execução, sem conexão pela internet. O Android declara permissão INTERNET para abrir o socket local usado no túnel adb. Não há envio de imagens ou gravação de quadros; o preview fica em memória. USB usa o túnel local ADB sem criptografia adicional; Bluetooth usa o socket RFCOMM seguro do Android. Ambos pressupõem dispositivos confiáveis. Não exponha a porta para a rede. O APK de debug é experimental.

A detecção usa luz visível e referências faciais; não há garantia de precisão clínica, equivalência com rastreadores infravermelhos ou adequação para ELA. Teste com um acompanhante, preserve um meio independente de comunicação e controle, e não use como único meio de acesso até validação individual. O pacote portátil não é um instalador. Esta versão não contém SDK Tobii ou conexão Wi-Fi (planejada com autenticação e criptografia).

## Testes

`python -m unittest discover -s desktop -v` a partir da raiz do repositório. Os testes sintéticos verificam mapeamento, filtragem, validação de mensagens e autenticação/desconexão TCP; não comprovam funcionamento em hardware real. O teste físico Android/Windows permanece pendente.
