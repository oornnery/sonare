# Especificação

O que o Sonare é, para quem, e o que ele não é. O estado de cada item está na
[matriz de funcionalidades](feature-matrix.md).

## Produto

Um softphone SIP de desktop, de código aberto, para dois públicos na mesma janela:

- **Quem só quer telefonar**: contas, telefone, histórico, contatos, mensagens.
- **Quem opera telefonia** (suporte, desenvolvimento, testes): sinalização, mídia, logs, ferramentas e
  scripts de teste.

As telas são as mesmas para os dois: a sinalização de uma chamada está no próprio Histórico.

## Restrições

- Python 3.14+, uv, Ruff, ty, pytest, SQLite, asyncio.
- Interface no Ardor. Engine SIP no simple-phone, só pela API pública.
- Sem servidor HTTP, sem serviço externo obrigatório, sem telemetria.
- Um processo só (monólito modular), com a interface separada do SIP.

## Requisitos de comportamento

- Nenhuma chamada SIP acontece durante a renderização.
- Eventos de chamada e de registro nunca são descartados; estatísticas de alta frequência podem
  ser agrupadas.
- Valor não medido aparece como "—", nunca como zero.
- O que a engine ou a plataforma não faz fica fora da tela, e a matriz diz por quê.
- Ação destrutiva pede confirmação.
- Arquivo importado é validado antes de entrar.

## Fora do escopo desta versão

- Vídeo.
- TLS e SRTP sobre TLS (os wheels publicados do simple-phone não trazem TLS).
- Captura PCAP: a sinalização vem dos eventos da engine, não da rede.
- Bandeja e notificação do sistema: o Ardor ainda não tem.
- Recursos de IA (transcrição, síntese, assistente).
