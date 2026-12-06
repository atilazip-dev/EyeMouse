# Protocolo inicial de validação em dispositivo (não executado)

Registre modelo do aparelho, versão do Android, condição de iluminação, presença de óculos e distância aproximada. Não registre fotos ou vídeos do usuário sem consentimento.

1. Compile e instale o APK de debug. Verifique que permissões e notificação são explícitas e que o aplicativo não solicita acesso à hierarquia de outras janelas.
2. Selecione somente cursor. Calibre os 13 pontos; anote aprovação/rejeição e repita em três sessões. Confira as regiões centrais e periféricas. Não prossiga se o cursor não for confiável.
3. Abra a área segura de testes. No modo fixação, tente tocar cada um dos nove alvos três vezes; registre acertos, erros e toques involuntários. Teste os três tempos de fixação.
4. No modo fechamento voluntário, faça 20 piscadas naturais e 20 fechamentos voluntários, registrando cliques corretos e indevidos. Inclua mudanças de alvo e perda do rosto. Não use como único meio de controle do aparelho.
5. No modo rolagem, use uma página sem dados sensíveis. Verifique ambas as direções, rearme e ausência de toques. Teste perda de rosto, pessoa adicional e movimento da cabeça.
6. Verifique pausa pela notificação, parada, bloqueio da tela, revogação da câmera, rotação e concorrência com outro aplicativo de câmera. Nenhuma nova ação deve ser enviada após a parada; gesto já despachado pode terminar.
7. Registre latência percebida e, se houver ferramentas de medição, latência entre captura e ação, FPS, uso de CPU, temperatura e consumo de bateria por 15 min. Não extrapole resultados sem medição.

Critério inicial de segurança: qualquer toque involuntário em teste de interrupção deve bloquear liberação para uso real. Os demais limiares de aceitação dependem dos resultados e das necessidades do usuário; não há aprovação de uso clínico.
