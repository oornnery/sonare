# Problemas comuns

| Sintoma                                  | Causa provável e o que fazer                                                                                    |
| ---------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| "A engine SIP não iniciou"               | Porta ou dispositivo de áudio indisponível. O motivo aparece no alerta e em Logs                                |
| Conta em "Falhou" com 401 ou 403         | Usuário, ID de autenticação ou senha. Edite a conta e digite a senha de novo                                    |
| Conta em "Falhou" com 408 ou sem código  | O servidor não respondeu. Use Testar na conta e Ferramentas → DNS                                               |
| OPTIONS responde 401, conta não registra | O servidor está vivo e pede autenticação: o problema é a credencial                                             |
| "Conta indisponível" ao ligar            | A conta ainda está abrindo, ou está desligada                                                                   |
| "o destino precisa de host"              | Sem conta escolhida, digite `usuario@host`                                                                      |
| Chamada completa, sem áudio              | NAT. Tente STUN em Ajustes › Rede e NAT; veja no Relatório RTP                                                  |
| Áudio só num sentido                     | Endereço privado no SDP. Ferramentas → SDP aponta; configure o endereço público                                 |
| Senha some ao reabrir                    | Não há cofre do sistema: a senha ficou só em memória                                                            |
| TLS não aparece nos transportes          | O build do simple-phone não tem TLS: veja Ferramentas › Engine                                                  |
| Conta em TLS falha com 503               | Veja Logs: "certificate verification error" quer dizer que o certificado do servidor não é confiável no sistema |
| Trocou de rede e as contas caíram        | Ajustes › Rede e NAT → "A rede mudou"                                                                           |
| O Windows diz que o app não é seguro     | O instalador não é assinado. Escolha "Mais informações" e depois "Executar assim mesmo"                         |
| Segunda janela não abre                  | É de propósito: uma só por usuário. Apague o arquivo `instance` na pasta de dados se sobrou de um travamento    |

Para relatar um defeito: reproduza e anexe os logs copiados e o relatório da chamada (Histórico → "…"). Os dois saem sem credenciais, mas com números e endereços.
