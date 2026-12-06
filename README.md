# EyeMouse Android — 0.3.0 (protótipo experimental)

Aplicativo nativo Android para estimar o olhar através da câmera frontal, exibir um cursor de acessibilidade sobre outros aplicativos e, opcionalmente, enviar toques ou gestos de rolagem. Não é um mouse HID nem um produto clinicamente validado. Não precisa de root.

## Estado verificável

- Implementados em código: captura CameraX, modelo MediaPipe Face Landmarker, extração binocular de características, calibração por nove alvos e quatro alvos independentes de validação, transformação afim, suavização, cursor sobreposto, clique por fixação opcional, serviço de câmera em primeiro plano e comandos de interrupção.
- Executados: 35 testes JVM sintéticos do motor matemático (`tests/results.txt`).
- Não executados: compilação Gradle/Android, download do modelo, testes instrumentados, instalação, medição de precisão ou teste com câmera real. O ambiente de criação não possui Android SDK/Gradle e não conseguiu resolver o endereço do servidor do modelo. Não há APK neste pacote.
- A integração Android ainda pode exigir correções de compilação ou de compatibilidade com o dispositivo.

## Novidades da versão 0.3.0

- Quatro modos exclusivos: somente cursor (padrão), clique por fixação (1, 1,5 ou 2 s), clique por fechamento bilateral voluntário e rolagem vertical.
- Clique por fechamento: olhar estável por 400 ms, fechamento bilateral de 450–1000 ms, reabertura estável por 180 ms no mesmo alvo; intervalo mínimo de 1500 ms. Não é uma detecção clínica de intenção. Transições ambíguas longas, oclusão ou falta de frames cancelam a ação; piscadas naturais simuladas não disparam cliques.
- Rolagem: olhar na faixa central da borda superior/inferior por 1200 ms; retorno ao centro por 300 ms para rearmar; gesto de arrastar vertical de 420 ms. O gesto ocorre no centro da tela, pode não atingir a área rolável pretendida em telas complexas.
- Rejeição de coordenadas muito fora da tela, de múltiplos rostos detectados, gestos concorrentes e quadros vencidos. A pausa na notificação passa imediatamente para somente cursor; parar encerra a sessão.
- Área segura de testes com nove botões numerados e contador local de toques. Nenhum botão nessa área dispara operações externas. A tela ainda não foi executada em Android real.
- 35 testes sintéticos passaram localmente. Integração CameraX/MediaPipe e AccessibilityService continua sem compilação real.

## Alterações mantidas da versão 0.2.0

- Nove alvos para ajuste afim e quatro alvos exclusivos para verificação. O controle não é ativado se o erro RMS normalizado ultrapassar 0,12 ou o pior erro ultrapassar 0,19. São limiares experimentais em coordenadas normalizadas, não uma garantia de precisão ou de pixels.
- Coleta robusta pela mediana e rejeição de amostras com dispersão acima de 0,025 em unidades de largura ocular.
- Guarda de posição facial baseada em centro, escala, rotação no plano e posição relativa do nariz. A guarda bloqueia cursor/cliques fora da referência; não compensa movimentos 3D da cabeça.
- Descarte de frames de uma sessão anterior durante recalibração, reinicialização de fixação e tratamento de falhas de calibração sem acessar alvos inexistentes.
- Integração da suíte sintética ao teste JVM do Gradle e à compilação automatizada. A execução local independente foi confirmada; a execução via Gradle não.
- Próximo bloqueio: falta SDK, Gradle e resolução DNS no ambiente; não há repositório EyeMouse acessível entre os repositórios consultados. É necessário um repositório autorizado ou uma máquina com SDK para construir o primeiro APK.

## Compilar localmente

1. Extraia o ZIP. Abra a pasta `EyeMouse` no Android Studio com JDK 17, Android SDK 35, ferramentas de build 35.0.0 e Gradle 8.9. O Android Gradle Plugin está fixado em 8.7.3. O projeto não inclui o Gradle Wrapper; use uma instalação Gradle 8.9 ou gere o wrapper com `gradle wrapper --gradle-version 8.9`.
2. Conecte-se à internet para sincronizar dependências. O build baixa o modelo oficial versionado `face_landmarker.task` para `app/src/main/assets/` se ele não existir. A tarefa verifica apenas o tamanho mínimo; não há checksum criptográfico verificado neste protótipo.
3. Execute `gradle :app:assembleDebug` ou selecione a geração de APK de debug no Android Studio.
4. O arquivo esperado é `app/build/outputs/apk/debug/app-debug.apk`. Instale via Android Studio, `adb install -r app/build/outputs/apk/debug/app-debug.apk` ou instale manualmente no telefone após autorizar a origem da instalação. O APK é de debug, para testes, não para publicação.

Se o download automático falhar, baixe o modelo oficial e coloque-o manualmente em `app/src/main/assets/face_landmarker.task`:
https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task

## Compilar pelo GitHub Actions (alternativa sem Android Studio)

Crie um repositório próprio, copie todos os arquivos da pasta EyeMouse (inclusive `.github/workflows/android.yml`) e envie para a branch `main`. Abra Actions → Build Android debug APK → Run workflow. Após uma execução bem-sucedida, baixe o artefato EyeMouse-debug. A configuração executa a suíte de testes sintéticos antes de publicar o APK; ainda não foi executada em um repositório real. Não compartilhe credenciais ou imagens pessoais no repositório.

## Primeiro teste no celular

- Android 9 (API 28) ou superior, câmera frontal e, preferencialmente, dispositivo ARM64. A compatibilidade real não foi testada. Testar primeiro na orientação vertical.
- Posicione o telefone firmemente, em ambiente iluminado, com o rosto de frente à câmera. Use uma distância confortável (aproximadamente 30–50 cm como ponto de partida).
- Abra EyeMouse e ative seu serviço nas configurações de acessibilidade. Se o sistema restringir a ativação em uma instalação externa, siga apenas as instruções oficiais de segurança e confirme que confia na origem.
- Selecione Somente cursor. Toque em Iniciar / recalibrar e autorize câmera e, no Android 13+, notificações. O início acontece com a atividade visível.
- Fixe o olhar nos 13 pontos exibidos, um de cada vez, sem mover a cabeça. Os primeiros nove ajustam o modelo e os quatro últimos verificam sua precisão em pontos não usados no ajuste. A sessão só libera o cursor e os cliques após a aprovação. Se falhar, reinicie em melhores condições.
- Observe se o cursor acompanha a região pretendida. Teste centro e cantos. Se não estiver preciso, recalibre. Não habilite cliques até que o cursor esteja confiável.
- Volte ao aplicativo, selecione o modo Clique por fixação e toque em Iniciar / recalibrar. Fixar o olhar por aproximadamente um segundo gera um toque; para repetir, mova o cursor para fora da região anterior. O anel indica o progresso da fixação.
- Comece na área segura de testes do EyeMouse, nunca em apps bancários, pagamentos ou ações irreversíveis. Não utilize como único meio de controle do telefone nesta versão.
- Na notificação EyeMouse ativo, use Desativar gestos ou Parar. Bloquear a tela também encerra a sessão. A atividade possui botão de parada. O serviço não reinicia automaticamente.

## Limitações e próximos passos

A estimativa geométrica de posição da íris não é medição direta do ponto de olhar. Mudanças na posição da cabeça, reflexos dos óculos, iluminação, distância e resolução da câmera podem causar erros. O algoritmo não compensa completamente a pose da cabeça, implementa validação independente de calibração, mas os limiares ainda não foram validados com pessoas e pode necessitar de nova calibração após movimento do aparelho. A calibração só vale durante a sessão. Alguns aparelhos ou aplicativos podem restringir câmera, sobreposição ou gestos. O cursor é visual e os cliques são toques via AccessibilityService, não eventos de mouse físico.

Próxima etapa: compilar e instalar, medir erro em alvos não usados na calibração, taxa de cliques involuntários, latência, desempenho térmico e consumo de bateria. Depois: ajustar parâmetros com medições reais, implementar compensação efetiva de pose e validar os gestos experimentais. Não há resultados de desempenho real ainda.

## Privacidade e segurança

Não há permissão INTERNET declarada pelo código do aplicativo, persistência de frames, gravação de vídeo, leitura da hierarquia de janelas ou envio intencional de imagens. O modelo é baixado durante o build, e o processamento é local. Dependências de terceiros e manifesto mesclado deverão ser auditados após compilação antes de afirmar ausência de qualquer telemetria. O serviço usa autorização de acessibilidade explícita, câmera em primeiro plano e uma notificação visível com comando de parada. A versão desabilita todos os gestos por padrão. O controle é suspenso quando a geometria facial diverge da referência calibrada, mas essa proteção heurística não substitui uma medição de pose 3D.

## Testes locais independentes do Android

Com JDK e `kotlinc` instalados, execute `./tests/run.sh`. Testes sintéticos não demonstram precisão de rastreamento real.

## Referências

- https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/android
- https://developer.android.com/reference/android/accessibilityservice/AccessibilityService
- https://developer.android.com/about/versions/14/changes/fgs-types-required
- https://developer.android.com/media/camera/camerax/analyze
