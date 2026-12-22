# Roadmap

A ordem segue a especificação. O estado de cada item está na [matriz de funcionalidades](feature-matrix.md).

| Fase            | Estado em 0.0.18                                                                                           |
| --------------- | ---------------------------------------------------------------------------------------------------------- |
| 0 Discovery     | Feita                                                                                                      |
| 1 Fundação      | Feita                                                                                                      |
| 2 Telefonia     | Feita; áudio real e registro num servidor real sem conferência                                             |
| 3 Produtividade | Feita                                                                                                      |
| 4 Engenharia    | Feita, menos PCAP                                                                                          |
| 5 Automação     | Motor, editor de fluxo em cartões, modelos, gatilhos e resumo; sem arrastar no fluxo                       |
| 6 IA opcional   | Não começada                                                                                               |
| 7 Distribuição  | Wheel, sdist, `.msi`, `.zip` de Windows e AppImage no workflow `publish` (AppImage e `.zip` nunca rodaram) |

## Próximos

1. Testar com um PBX de verdade e com áudio real, em Linux, Windows e macOS.
2. Testar TLS com SRTP numa ligação completa contra um PBX.
3. Rodar o workflow `publish`; instalar o `.msi` e rodar o `.zip` num Windows; rodar o AppImage em outra máquina; depois AUR.
4. IA opcional, sempre local ou com consentimento explícito.
