# Retomada — EyeMouse 0.4.0

- v0.3.0 publicada no GitHub, build bem-sucedido no run 47713621366 e instalação confirmada pelo usuário. Usuário relatou cursor impreciso e perda de rastreamento após deslocar a cabeça.
- v0.4.0: implementação de prévia espelhada, marcações de referência, ampliação dos olhos, guia de recuperação com instruções direcionais, ancoragem inicial estável, diagnóstico, modelo não linear opcional, filtro adaptativo e verificação independente ampliada. Código deve passar por CI; nenhuma alegação de resultado físico ainda.
- Próxima etapa: verificar o resultado da nova compilação, corrigir erros comprovados, testar a guia no celular, medir erro e recuperação em deslocamentos pequenos. Compensação 3D e tolerâncias adaptativas ficam para ciclo posterior.
- Não utilizar gestos em operações irreversíveis antes da validação física. Chaves de debug podem mudar entre builds, exigindo reinstalação.
