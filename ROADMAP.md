# EyeMouse — roteiro de desenvolvimento

**Átila Haber — Desenvolvedor**

## Requisitos permanentes
- Gratuito, processamento local e privacidade.
- Mouse minimalista independente dos módulos de comunicação. Outros aplicativos podem assumir seleção, teclado e voz. Nunca habilitar dois sistemas de fixação simultaneamente.
- USB e Bluetooth obrigatórios; Wi-Fi complementar.
- Bloquear comandos durante perda de rastreamento, dados inválidos e falhas de conexão. Preservar meio alternativo de comunicação para pessoas com ELA.
- Não alegar equivalência ao Tobii, compatibilidade com SDK proprietário ou precisão clínica sem validação.

## Ordem de execução
1. 0.6.x: mouse minimalista, botões padrão, validação física USB/Bluetooth, diagnóstico e recuperação segura.
2. 0.7.x: compensação de cabeça, rastreamento individual de olhos, guia visual e sonoro, medidas de estabilidade.
3. 0.8.x: calibração personalizada e perfis locais, filtros configuráveis, validação independente e correção de desvios confirmada.
4. 0.9.x: investigar USB sem ADB, Bluetooth sem COM manual e Wi-Fi local autenticado e criptografado.
5. 1.0: controle completo do mouse, duplo clique, rolagem, arrastar/soltar, menu opcional e lupa.
6. 1.1–1.4: teclado ocular, CAA, voz offline, SDK de coordenadas/qualidade, diagnóstico e adaptação individual reversível.
7. 2.0: plataforma assistiva integrada; modo minimalista permanece independente.

Versões futuras são propostas, não recursos entregues. A prioridade é medir precisão, latência, disponibilidade e cliques involuntários em hardware real, com validação individual antes de uso cotidiano.
