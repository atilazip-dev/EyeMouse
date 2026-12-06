# Registro de retomada — EyeMouse 0.3.0

## Entregue neste ciclo
- Base 0.2.0 preservada, motor de gestos com quatro modos exclusivos e ajustes de duração.
- Fechamento bilateral voluntário com verificação de estabilidade antes e depois, cancelamento por perda de dados e intervalo de segurança.
- Rolagem por fixação nas bordas e rearme sustentado no centro.
- Guarda contra extrapolação, múltiplos rostos detectados e sobreposição de gestos; pausa e parada reforçadas.
- Interface de seleção de modo e área de testes inofensiva; código Android não compilado.
- 35/35 testes sintéticos JVM executados pelo script tests/run.sh. Log em tests/results.txt.

## Bloqueio comprovado
Gradle, adb, sdkmanager e android.jar não foram encontrados nos caminhos consultados. Tentativas HTTP aos servidores services.gradle.org e storage.googleapis.com falharam na resolução DNS. O ZIP não contém APK, Gradle Wrapper ou modelo neural. Sem compilação não se garante a compatibilidade das APIs utilizadas. Não houve teste com câmera física ou instalação. A consulta anterior de repositórios acessíveis não encontrou EyeMouse; não há ferramenta de criação de repositório disponível no conector GitHub consultado.

## Retomada prioritária
1. Disponibilizar um repositório GitHub privado EyeMouse autorizado ou uma máquina com Android SDK e Gradle.
2. Executar o workflow de build, corrigir erros reais até passar testes Gradle e assembleDebug, obter artefato APK.
3. Realizar o roteiro VALIDACAO.md em aparelho físico; ajustar limites e otimizar desempenho a partir de medidas reais.
4. Só depois adicionar clique duplo, clique prolongado, teclado ocular e compensação de cabeça. Não confundir novos testes sintéticos com validação de acessibilidade real.

Decisões: modos exclusivos por segurança; limiares de piscada/rolagem experimentais; não publicar código em repositório alheio sem autorização; não usar gestos em operações irreversíveis antes de validação.
