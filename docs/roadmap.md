# Roadmap

A ordem segue a especificação. O estado de cada item está na
[matriz de funcionalidades](feature-matrix.md).

| Fase            | Estado em 0.0.12                                                                     |
| --------------- | ------------------------------------------------------------------------------------ |
| 0 Discovery     | Feita                                                                                |
| 1 Fundação      | Feita                                                                                |
| 2 Telefonia     | Feita; áudio real e registro num servidor real sem conferência                       |
| 3 Produtividade | Feita                                                                                |
| 4 Engenharia    | Feita, menos PCAP                                                                    |
| 5 Automação     | Motor, editor de fluxo em cartões, modelos, gatilhos e resumo; sem arrastar no fluxo |
| 6 IA opcional   | Não começada                                                                         |
| 7 Distribuição  | Wheel, sdist e workflow do instalador de Windows (ainda sem rodar)                   |

## Próximos

1. Testar com um PBX de verdade e com áudio real, em Linux, Windows e macOS.
2. Testar TLS com SRTP numa ligação completa contra um PBX.
3. Rodar o workflow `publish` e instalar o `.msi` num Windows; depois AppImage e AUR.
4. IA opcional, sempre local ou com consentimento explícito.
