# Novidades

Todas as mudanças de cada versão do Ache meu Save. A versão mais nova fica no topo.
Os arquivos de cada versão ficam na página de [Releases](../../releases).

## 1.0.10

- **Limite de backups automáticos por jogo**, opcional: em Configurações > Backups automáticos, **Limitar os backups automáticos de cada jogo** mantém só os últimos N backups "ao fechar" e periódicos de cada jogo (você escolhe o número). O padrão continua sendo guardar todos.
- **Limite jogo a jogo:** no Modo de restauração, **Limite do jogo...** escolhe um número diferente para o jogo selecionado (ou manter todos), e essa escolha vale mais que a das Configurações. Funciona com qualquer jogo que tenha backup, vigiado ou não.
- **Backups manuais nunca são apagados** pelo limite. Os antigos só saem depois que o novo backup automático deu certo; ao mudar o limite, o programa pergunta se apaga os que já passaram agora ou no próximo backup.
- **Fechar no meio de um backup não corta mais a cópia:** se um backup, uma restauração ou a limpeza do limite estiver em andamento ao sair, atualizar ou trocar o idioma, o programa avisa e fecha sozinho assim que o trabalho terminar.
- **Uma coisa de cada vez:** backup, restauração, exclusão e limpeza do limite não rodam mais ao mesmo tempo; os backups automáticos esperam na fila. Restaurar um backup que já foi apagado é cancelado antes de mexer no save.
- **O histórico dos backups não se perde mais:** se a lista de backups de um jogo estiver em uso por outro programa, ela não é regravada por cima; uma lista danificada ganha uma cópia de segurança, e a lista salva pelo Bloco de Notas agora é lida normalmente.
- **Mais resistente a erros:** um erro inesperado não faz mais o programa parar de tratar as tarefas em segundo plano (inclusive os backups automáticos); ele fica anotado no savefinder.log.
- Os botões "Procurar..." do Modo de backup e do Modo de restauração agora aparecem traduzidos em inglês e espanhol.

## 1.0.9

- **Seus jogos ao abrir:** a tabela do Modo de backup já mostra os jogos com backup salvo e os vigiados, sem precisar verificar o PC. O botão "Verificar todos os jogos do PC" continua para procurar outros.
- **Backup periódico: nova versão ou substituir**, escolhido jogo a jogo. Em "Substitui", fica só o último backup periódico de cada vez que você joga; backups manuais e "ao fechar" nunca são substituídos, e o anterior só sai depois que o novo deu certo.

## 1.0.8

- **Aviso de versão nova ao abrir**, com "Atualizar agora" e "Manter versão atual". A caixa "Não avisar de novo sobre a versão X" faz o aviso voltar só quando sair uma versão ainda mais nova.
- **Backups automáticos não se perdem mais:** se um jogo vigiado fechar enquanto outro backup está em andamento (por exemplo, dois jogos fechando juntos), o backup entra numa fila em vez de ser descartado.
- **O programa abre uma vez só:** abrir de novo com ele já aberto (inclusive na bandeja) só traz a janela para a frente. Antes, ficavam duas cópias, com backups automáticos em dobro.
- **Configurações e jogos personalizados protegidos:** se o arquivo estiver bloqueado (antivírus, OneDrive) ou danificado ao abrir, o programa avisa e nunca grava uma versão vazia por cima. Um arquivo danificado ganha uma cópia de segurança antes.
- **Backup periódico mais seguro:** espera o jogo terminar de gravar antes de copiar o save; se ele continuar gravando, o backup é adiado para o próximo intervalo.
- **Bandeja:** a opção "Continuar rodando na bandeja" passa a valer assim que a caixinha é marcada, sem precisar clicar em "Salvar configurações". Antes, marcar e fechar a janela sem salvar encerrava o programa.

## 1.0.7

- **Instalador** (`AcheMeuSave-Setup-X.Y.Z.exe`), feito com as mesmas ferramentas do programa: instala só para o seu usuário (sem pedir administrador), deixa escolher a pasta do programa e **onde guardar os backups** (padrão: Área de Trabalho\Meus Saves), cria atalhos e registra o programa em Aplicativos instalados. Confere a assinatura digital antes de instalar.
- **Desinstalação** pelo Windows: remove o programa, os atalhos e a entrada em Aplicativos instalados, e pergunta se você quer manter os backups e as configurações (Sim mantém; para apagar é preciso confirmar).
- A versão portátil (.zip) continua disponível, e o botão de atualizar funciona nas duas.
- **Ícone novo**: um videogame portátil em forma de disquete, com uma lupa e um coração na tela. Aparece no programa, na bandeja, no instalador e nos atalhos.

## 1.0.6

- **Jogos com vários caminhos agrupados** no Modo de backup: o jogo aparece numa linha só (com o total de caminhos, o tamanho somado e a data mais recente). Clicando na setinha, os caminhos aparecem logo abaixo, com o nome do jogo recuado.
- **Caixinhas de marcar** em cada linha: o que estiver marcado é exatamente o que vai no backup. A caixinha do jogo marca os caminhos confirmados; os palpites (varredura) são marcados um a um. Sem nada marcado, o backup usa a linha selecionada, como antes.
- "Copiar caminho" na linha do jogo copia todos os caminhos.

## 1.0.5

- **Exportar e importar jogos personalizados** (aba Jogos personalizados): um arquivo `.json` que funciona em outro PC. As pastas do usuário viram marcadores (ex.: `<winAppData>`), e o nome de usuário do Windows e os IDs de conta Steam não vão no arquivo. Na importação, se um jogo já existe com outros caminhos, o programa pergunta se substitui ou mantém o seu.
- **Coluna "Último backup"** no Modo de backup: data do backup mais recente de cada caminho, ou "Nunca". Um **⚠** indica que o save mudou depois desse backup.
- **Coluna "Loja" no Modo de restauração.** A loja passa a ser gravada junto com cada backup; nos backups antigos ela é calculada pelo caminho de origem.

## 1.0.4

- **Coluna "Loja"** no Modo de backup: Steam, Epic Games, GOG, Xbox / Microsoft Store, Ubisoft Connect, EA, Battle.net, Amazon Games, itch.io ou Heroic.
- A loja só é afirmada com prova (caminho do save, conta Steam deste PC, `steam_autocloud.vdf` ou registro da própria Steam). Saves de emuladores ou sem registro na Steam deste PC aparecem como **Emulador**; sem prova nenhuma, "—".

## 1.0.3

- Versão de teste do ciclo de atualização pelo botão do programa. Sem mudanças para quem usa.

## 1.0.2

- **Atualizador corrigido:** a instalação da atualização não trava mais numa janela preta.
- Guia completo (GUIA.md) em português, inglês e espanhol, com imagens.

## 1.0.1

- Versão de teste do ciclo de atualização. Sem mudanças para quem usa.

## 1.0.0

- Primeira versão publicada: localiza saves pelo manifesto do Ludusavi (com varredura do PC como alternativa), faz backup com conferência da cópia e selo de integridade, restaura, vigia jogos, cadastra jogos personalizados, roda na bandeja e em português, inglês e espanhol.
- Atualizações pelo próprio programa, com assinatura digital (Ed25519).
