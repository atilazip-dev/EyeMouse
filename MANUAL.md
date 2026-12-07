# EyeMouse — manual de uso e configuração

**Átila Haber — Desenvolvedor | Versão 0.6.1 Alpha**

Protótipo gratuito Android/Windows. As figuras são esquemas explicativos, não capturas reais. USB e Bluetooth Classic implementados; Wi-Fi ainda não. Não é um dispositivo Tobii nem um produto clinicamente validado.

## 1. Escolha o modo

```mermaid
flowchart TD
 A[Celular e câmera frontal] --> B[Controle Android]
 A --> C[USB ou Bluetooth]
 C --> D[EyeMouse Desktop]
 D --> E[Mouse minimalista]
 E --> F[Aplicativo assistivo externo]
```

- Controle Android: cursor sobre a tela, toque por fixação ou fechamento voluntário, ou rolagem. Modos exclusivos.
- Controle PC: programa receptor Windows; escolha somente ponteiro se outro programa realiza a seleção. Clique esquerdo ou direito por fixação é opcional (um por sessão).

## 2. Instalação
Android 9+ com câmera frontal; Windows 64 bits, monitor principal. Baixe o APK e EXE correspondentes ao mesmo build na página [Actions](https://github.com/atilazip-dev/EyeMouse/actions). Entre no GitHub se necessário, extraia os ZIPs, instale app-debug.apk e abra EyeMouse-Desktop.exe. APK e EXE experimentais, sem assinatura comercial. Não desative proteções globais. Se a origem não for confiável, não instale. Se houver conflito de assinatura de APK, desinstalar apaga dados locais e permissões; só faça após considerar essa perda. 

## 3. Controle Android
Abra EyeMouse > Ativar acessibilidade > Aplicativos/Serviços instalados > EyeMouse > permitir. Se o Android restringir a configuração por instalação externa, consulte as informações do aplicativo; só autorize configurações restritas quando confia no APK. Se o sistema impedir, não contorne políticas do dispositivo.
Selecione Mouse minimalista — somente cursor, mantenha prévia opcional, toque Iniciar/recalibrar e conceda câmera/notificações. Fixe o telefone diante do rosto em boa iluminação. Azul = referência, verde = posição compatível, laranja = ajuste necessário. Olhe para os alvos amarelos, um por vez. São 9 alvos de ajuste + 8 de verificação. Veja o diagnóstico da última calibração. Use primeiro a área segura de testes. A notificação permite desativar gestos ou parar; bloquear a tela encerra a sessão.

## 4. Controle PC por USB
Instale [Platform-Tools oficial](https://developer.android.com/tools/releases/platform-tools) na pasta platform-tools ao lado do EXE ou no PATH. Ative opções de desenvolvedor/depuração USB no telefone apenas em PC confiável. Conecte cabo de dados, autorize a chave, abra o receptor e clique Preparar conexão USB. No Android, Controlar computador (USB / Bluetooth), informe código de oito caracteres e Conectar via USB. Não precisa do serviço de acessibilidade Android. Alternativa: adb devices; adb reverse tcp:8765 tcp:8765. Ao finalizar, adb reverse --remove tcp:8765 e desative depuração se não precisar.

## 5. Controle PC por Bluetooth
Pareie celular e PC nas configurações do sistema. Abra receptor; no celular informe código, Conectar via Bluetooth, permita Dispositivos próximos se solicitado, escolha PC pareado. O telefone anuncia EyeMouse SPP por até 90 segundos. No Windows, Mais configurações Bluetooth > Portas COM > Adicionar > Saída, escolha serviço Serial Port/EyeMouse SPP do celular. No receptor, Atualizar portas COM, escolha a porta de saída correta e Conectar Bluetooth. Se expirar, reinicie sessão no celular. Requer Bluetooth Classic/SPP; não BLE/HID. Não precisa de ADB.

## 6. Calibração no monitor
Fixe celular abaixo do monitor com câmera frontal voltada para o rosto. Não olhe para a tela do telefone durante alvos do PC. Aguarde posição correta; no receptor clique Calibrar no monitor. Olhe os 17 pontos amarelos; não mova a cabeça para seguir o alvo. Se perder referência, retorne à marca azul; se reprovar, reposicione e repita. RMS e pior erro são distâncias normalizadas; não são precisão angular. Cursor pode passar com RMS <= 12% e pior <= 19%; cliques exigem <= 6% e <= 10%.

## 7. Mouse minimalista
Escolha Somente ponteiro para um software externo que já faz seleção, ou Clique esquerdo/direito por fixação quando precisar que EyeMouse clique. Defina 1, 1,5, 2 ou 3 s e Iniciar mouse minimalista. A janela minimiza; nenhum painel sobre terceiros. Botões físicos continuam funcionando. Não combine dois sistemas de fixação. F8 pausa globalmente, restaura janela; para trocar modo, pause primeiro. Após desconectar, recalibre. Cliques não devem ser usados em operações irreversíveis antes de validação. Eventos podem ser bloqueados por processos elevados do Windows.

## 8. Solução de problemas
- APK bloqueado: confirme origem, consulte permissão para instalar dessa fonte; não desative Play Protect globalmente.
- Acessibilidade ausente: ative serviço EyeMouse nas configurações; para PC não é necessário.
- Sem imagem: pare outros apps de câmera, conceda permissão, teste build atual.
- Cabeça fora da referência: siga guia visual; não tente adivinhar posição. Recalibre se mudou o suporte.
- Calibração reprovada: melhore iluminação, distância e estabilidade; use somente ponteiro.
- USB: cabo de dados, ADB oficial, autorização e um único dispositivo USB.
- Bluetooth: pareamento, porta COM de saída, serviço SPP ativo, código e prazo de 90 s.
- Windows sem clique: verifique modo e diagnóstico, não eleve o programa para contornar proteção.
- Interrupção: F8 no PC; Parar no telefone. Não dependa exclusivamente do rastreamento ocular.

## 9. Validação e privacidade
Teste em área segura, primeiro cursor, depois cliques. Registre modelo do aparelho, Android/Windows, conexão, iluminação, erro RMS, pior erro, perdas de rastreamento e toques indevidos. Teste desconexão e parada. Não grave rostos sem consentimento. O aplicativo transmite coordenadas e validade, não fotos. Não há garantia de equivalência ao Tobii ou compatibilidade com SDK proprietário. Use com acompanhamento e meio independente de comunicação para ELA.

Créditos de terceiros: Android/AndroidX/CameraX, MediaPipe, Python, Tkinter/Tcl/Tk, pyserial e PyInstaller conservam suas licenças. Roteiro de desenvolvimento: ROADMAP.md.
