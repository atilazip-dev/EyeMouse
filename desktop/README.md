# EyeMouse Desktop (0.5.0-desktop-alpha)

Protótipo experimental gratuito de rastreamento ocular pelo celular para o computador. O Android estima a posição das íris com a câmera frontal e envia somente duas coordenadas normalizadas e um sinal de validade. O computador calibra essas coordenadas para o monitor. Não é uma emulação do SDK ou dispositivo Tobii; aplicações que aceitam o mouse do sistema podem ser testadas, mas aplicações que exigem o SDK Tobii precisarão de uma integração própria.

## Requisitos iniciais

- Android 9 ou posterior, câmera frontal, cabo USB de dados e o APK desta branch.
- Windows com Python 3.10+ e Tkinter (incluído na instalação padrão do Python para Windows).
- Android SDK Platform-Tools (adb), disponível em https://developer.android.com/tools/releases/platform-tools.
- Monitor principal, inicialmente apenas um monitor. Não requer root, servidor na internet, conta ou mensalidade.

## Conexão

1. No Windows, extraia o pacote EyeMouse-Desktop-source. Execute `python eyemouse_desktop.py` (ou `py eyemouse_desktop.py`) na pasta que contém esse arquivo.
2. Ative as opções do desenvolvedor e a depuração USB no Android somente para um computador de confiança. Conecte o cabo e autorize a chave desse computador. Execute `adb devices` para verificar a conexão, depois `adb reverse tcp:8765 tcp:8765`.
3. Abra o EyeMouse no celular, toque em **Controlar computador (USB • experimental)**, informe os oito caracteres exibidos no Windows e toque em **Conectar via USB**. O modo computador não requer ativar o serviço de acessibilidade do Android.
4. Fixe o celular abaixo do monitor, câmera frontal voltada para o rosto. Ajuste o enquadramento até aparecer a mensagem de posição correta. A marca azul indica a pose inicial; verde indica posição aceitável; laranja indica que é necessário reposicionar.
5. No Windows, clique em **Calibrar no monitor**, olhe para cada alvo amarelo sem mover a cabeça. São nove pontos de ajuste e oito de verificação. Se for reprovado, reposicione o telefone e tente novamente.
6. Após aprovação, clique em **Iniciar cursor**. Teste movimentos em uma área inofensiva. O protótipo não executa cliques.
7. Pressione F8 no teclado do Windows para interromper (mesmo fora da janela), ou use o botão Parar. Desconectar o celular, sair da tela Android ou perder rastreamento impede novos movimentos; após desconectar/reconectar, recalibre.
8. Ao terminar, feche o programa, execute `adb reverse --remove tcp:8765` e desative a depuração USB se não precisar dela.

## Segurança e limitações

O receptor escuta exclusivamente 127.0.0.1, com um código aleatório por execução, sem conexão pela internet. O Android declara permissão INTERNET para abrir o socket local usado no túnel adb. Não há envio de imagens ou gravação de quadros; o preview fica em memória. O canal não é criptografado pelo aplicativo e pressupõe computador e cabo confiáveis. Não exponha a porta para a rede. O APK de debug é experimental.

A detecção usa luz visível e referências faciais; não há garantia de precisão clínica, equivalência com rastreadores infravermelhos ou adequação para ELA. Teste com um acompanhante, preserve um meio independente de comunicação e controle, e não use como único meio de acesso até validação individual. Esta versão não contém instalador Windows, controle por fixação, cliques, SDK Tobii ou conexão Wi-Fi.

## Testes

`python -m unittest discover -s desktop -v` a partir da raiz do repositório. Os testes sintéticos verificam mapeamento, filtragem, validação de mensagens e autenticação/desconexão TCP; não comprovam funcionamento em hardware real. O teste físico Android/Windows permanece pendente.
