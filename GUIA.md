<a id="sumario"></a>

# Ache meu Save: Guia / Guide / Guía

Escolha o idioma / Choose your language / Elige el idioma:
**[Português (Brasil)](#pt)** · **[English](#en)** · **[Español](#es)**

## Sumário / Index / Índice

### [Português (Brasil)](#pt)

1. [O que é](#pt-1)
2. [Instalação](#pt-2)
3. [Primeiro uso em 5 passos](#pt-3)
4. [Aba "Modo de backup"](#pt-4)
5. [Aba "Modo de restauração"](#pt-5)
6. [Aba "Jogos personalizados"](#pt-6)
7. [Aba "Configurações"](#pt-7)
8. [Barra superior e barra de status](#pt-8)
9. [O que o programa pode e não pode fazer](#pt-9)
10. [Onde ficam os arquivos](#pt-10)
11. [Segurança e privacidade](#pt-11)
12. [Problemas comuns](#pt-12)
13. [Desinstalar](#pt-13)

### [English](#en)

1. [What it is](#en-1)
2. [Installation](#en-2)
3. [First use in 5 steps](#en-3)
4. ["Backup mode" tab](#en-4)
5. ["Restore mode" tab](#en-5)
6. ["Custom games" tab](#en-6)
7. ["Settings" tab](#en-7)
8. [Top bar and status bar](#en-8)
9. [What the program can and cannot do](#en-9)
10. [Where the files are](#en-10)
11. [Security and privacy](#en-11)
12. [Common problems](#en-12)
13. [Uninstalling](#en-13)

### [Español](#es)

1. [Qué es](#es-1)
2. [Instalación](#es-2)
3. [Primer uso en 5 pasos](#es-3)
4. [Pestaña "Modo de backup"](#es-4)
5. [Pestaña "Modo de restauración"](#es-5)
6. [Pestaña "Juegos personalizados"](#es-6)
7. [Pestaña "Configuración"](#es-7)
8. [Barra superior y barra de estado](#es-8)
9. [Qué puede y qué no puede hacer el programa](#es-9)
10. [Dónde están los archivos](#es-10)
11. [Seguridad y privacidad](#es-11)
12. [Problemas comunes](#es-12)
13. [Desinstalar](#es-13)

---

<a id="pt"></a>

# Português (Brasil)

Este guia explica como instalar o programa, o que cada aba, botão e opção faz, e o que ele pode e não pode fazer.

<a id="pt-1"></a>

## 1. O que é

O **Ache meu Save** encontra a pasta de saves dos seus jogos no Windows, copia esses saves para uma pasta de backups e permite restaurá-los depois (no mesmo PC, em outro disco, ou depois de reinstalar o jogo).

Ele **não precisa de instalador**: é um programa portátil, que roda de dentro da própria pasta.


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-2"></a>

## 2. Instalação

### Opção A: instalador, a mais simples
1. Abra a página de [Releases](../../releases) deste projeto e baixe o **`AcheMeuSave-Setup-X.Y.Z.exe`** (a versão mais recente).
2. Abra o arquivo. Se aparecer "O Windows protegeu o computador", clique em **Mais informações** e depois em **Executar assim mesmo** (veja o item 4 da opção B).
3. **Tela 1:** confira a pasta do programa (o padrão é `%LOCALAPPDATA%\Programs\AcheMeuSave`, só para o seu usuário, sem pedir administrador) e se quer o atalho na Área de Trabalho. O idioma do instalador pode ser trocado no canto de cima.
4. **Tela 2:** escolha onde guardar os backups. O padrão é `Área de Trabalho\Meus Saves`; se você escolher outra pasta, o programa cria `Meus Saves` dentro dela. Se a pasta ficar no OneDrive, o instalador avisa (os backups também iriam para a nuvem). Dá para mudar depois em **Configurações**.
5. Clique em **Instalar**. No fim, deixe marcado **Iniciar o Ache meu Save** e clique em **Concluir**.

O instalador confere a assinatura digital do programa antes de instalar. Ele cria o atalho no Menu Iniciar e registra o programa em **Configurações do Windows > Aplicativos instalados**. Instalar de novo por cima (ou uma versão mais nova) troca só os arquivos do programa: suas configurações e backups ficam.

### Opção B: versão portátil (.zip), sem instalar
1. Na página de [Releases](../../releases), baixe o arquivo **`AcheMeuSave-X.Y.Z.zip`**.
2. Extraia o zip em uma pasta onde você tem permissão de escrita, por exemplo `C:\Programas\AcheMeuSave` ou `Documentos`. **Evite `C:\Program Files`**: o programa grava configurações e backups ao lado dele.
3. Abra o **`AcheMeuSave.exe`** dentro da pasta extraída.
4. **Aviso do Windows na primeira vez:** pode aparecer "O Windows protegeu o computador". Isso ocorre porque o programa não tem certificado de assinatura de código (é pago). Clique em **Mais informações** e depois em **Executar assim mesmo**. Antes, se quiser, confira que o download é o original (veja [SEGURANCA.md](SEGURANCA.md)).

> Mantenha **todos os arquivos da pasta juntos**. Não mova só o `.exe` para outro lugar.

### Opção C: rodar pelo código-fonte (Python)
1. Instale o Python 3.10 ou mais novo (marque **Add Python to PATH** no instalador).
2. Baixe o código-fonte (botão **Code**, depois **Download ZIP**) e extraia.
3. No Prompt de Comando, dentro da pasta: `pip install -r requirements.txt`
4. Abra com: `python savefinder_gui.pyw`

### Opção D: gerar o seu próprio .exe
Dê duplo clique no `build.bat` (precisa de Python e internet). O resultado fica em `dist\AcheMeuSave\`.

### Atualizando
Em **Configurações**, o botão **Novas versões** procura uma versão nova, baixa e pergunta se você quer instalar. Veja [a seção 7](#pt-7).

Ao abrir, o programa também confere sozinho se há uma versão nova. Se houver, aparece um aviso com **Atualizar agora** e **Manter versão atual**. Marcando **Não avisar de novo sobre a versão X** e clicando em **Manter versão atual**, o aviso só volta quando sair uma versão ainda mais nova. O botão **Novas versões** continua funcionando a qualquer momento.

O programa abre uma vez só: se ele já estiver aberto (inclusive escondido na bandeja), abrir de novo só traz a janela para a frente.


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-3"></a>

## 3. Primeiro uso em 5 passos

1. Abra o programa. Ele mostra no rodapé quantos jogos conhece ("Base carregada: N jogos conhecidos").
2. Na aba **Modo de backup**, comece a digitar o nome do jogo e escolha uma das sugestões (o AppID é preenchido sozinho).
3. Clique em **Procurar este jogo**. Os resultados aparecem na tabela.
4. Selecione a linha do save e clique em **Fazer backup**.
5. Para voltar o save depois, abra a aba **Modo de restauração**, escolha o backup e clique em **Restaurar**.


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-4"></a>

## 4. Aba "Modo de backup"

Serve para **encontrar** saves e **copiá-los**.

![Aba Modo de backup](docs/img/guia-1-backup.png)
*Aba "Modo de backup"*

### Campos
| Campo | O que faz |
|---|---|
| **Nome do jogo** | Digite o nome. Aparecem sugestões da lista de jogos conhecidos e dos seus jogos personalizados. |
| **AppID** | Número do jogo na Steam. Preenchido sozinho ao escolher uma sugestão. Serve também para buscar pelo número. |
| **Pasta do jogo (opcional)** | Pasta onde o jogo está instalado. Ajuda a achar saves que ficam dentro da pasta do jogo e é necessária para o botão **Vigiar jogo**. |
| **Procurar...** | Abre o seletor de pastas para escolher a pasta do jogo. |
| **Método** | Como o programa procura (veja abaixo). |

### Método
- **Automático (recomendado):** usa o manifesto; se não achar, faz a varredura; se ainda assim não achar e houver AppID, tenta o PowerShell.
- **Só manifesto do Ludusavi:** usa apenas a lista conhecida de caminhos. É o mais confiável e o mais rápido.
- **Só varredura por AppID/nome:** procura nas pastas comuns de saves (Documentos, AppData, etc.) por pastas parecidas com o jogo. Gera "palpites".
- **Só PowerShell (precisa do AppID):** busca com o PowerShell. Mais lento.

### Opções
- **Busca profunda (PowerShell em todos os discos):** varre todos os discos do PC. Demora bastante; use só quando nada foi achado.
- **Ocultar resultados improváveis (inclui pastas vazias):** esconde atalhos, logs, caches e pastas vazias. Desmarque para ver tudo.
- **Atualizar manifesto:** baixa a lista de jogos mais recente do Ludusavi. Se não houver internet, o programa continua usando a última lista (ou a embutida).

### Botões de busca
- **Procurar este jogo:** procura o jogo digitado.
- **Verificar todos os jogos do PC:** confere todos os jogos conhecidos e mostra os que têm save neste PC. Pode demorar.
- **Cancelar:** interrompe a busca em andamento. A barra verde mostra o progresso.

### Tabela de resultados
Colunas: **Jogo**, **AppID**, **Loja**, **Origem** (de onde veio o resultado), **Modificado**, **Último backup**, **Tamanho** e **Caminho**.

**Loja** mostra a loja ou o launcher a que o save pertence (Steam, Epic Games, GOG, Xbox / Microsoft Store, Ubisoft Connect, EA, Battle.net, Amazon Games, itch.io ou Heroic). O programa só afirma a loja quando há **prova**: o caminho mostra a loja, a pasta do save contém o ID de uma conta Steam deste PC ou o arquivo `steam_autocloud.vdf`, ou a própria Steam registrou o jogo neste PC (instalação, pasta `userdata` ou "última vez jogado"). Se não houver prova da Steam, aparece **Emulador**: save em pastas típicas de emuladores (GSE Saves, Goldberg, CODEX, OnlineFix etc.), ID Steam que não é de nenhuma conta deste PC, ou jogo com AppID da Steam que a Steam daqui nunca registrou. **—** significa que não há prova de nenhuma loja; o programa prefere não chutar.

**Último backup** mostra a data do backup mais recente daquele caminho, ou **Nunca**. Com **⚠** na frente, o save foi modificado depois desse backup: vale fazer um novo. A barra de status também diz quantos estão assim.

**Jogos com vários caminhos** aparecem agrupados numa linha só, com o total de caminhos, o tamanho somado e a data mais recente. Clique na setinha à esquerda (ou dê dois cliques na linha) para ver cada caminho: eles aparecem logo abaixo, com o nome do jogo um pouco mais para a direita.

**Ao abrir o programa**, a tabela já mostra os jogos que você tem com **backup salvo** e os **vigiados** (origem "Backup salvo" ou "Vigiado"), sem precisar verificar o PC. Só aparecem caminhos que ainda existem neste PC. Para procurar outros jogos, use **Verificar todos os jogos do PC** ou a busca por nome.

**Caixinhas de marcar:** cada linha tem uma caixinha à esquerda do nome. O que estiver marcado é exatamente o que vai no backup. Marcar a caixinha do jogo marca os caminhos confirmados dele (os palpites da varredura você marca um a um); se a caixinha do jogo aparecer com um traço, só parte dos caminhos está marcada. Sem nada marcado, **Fazer backup** usa a linha selecionada, como antes: todos os caminhos confirmados do jogo. **Copiar caminho** na linha do jogo copia todos os caminhos.

Legenda de cores: **● Confirmado (manifesto/personalizado)** vem da lista conhecida ou do que você cadastrou. **● Palpite (varredura)** é uma suposição do programa; confira antes de confiar.

### Botões de ação (embaixo da tabela)
- **Abrir pasta:** abre a pasta do resultado selecionado no Explorador.
- **Copiar caminho:** copia o caminho para a área de transferência.
- **Fazer backup:** copia o que está selecionado para a pasta de backups. Antes de copiar, o programa avisa se o save parece igual ao último backup ou se o tamanho passa do limite definido em Configurações. Cada backup é guardado com data e hora e **nunca sobrescreve** os anteriores. O programa confere a cópia (opção em Configurações) e grava um "selo de integridade".
- **Vigiar jogo:** marca o jogo selecionado para backup automático quando ele fechar (e/ou periódico). Exige a pasta do jogo preenchida. Veja a seção 7.


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-5"></a>

## 5. Aba "Modo de restauração"

Serve para **devolver** um save de um backup.

![Aba Modo de restauração](docs/img/guia-2-restauracao.png)
*Aba "Modo de restauração"*

### Barra superior
- **Atualizar lista:** relê a pasta de backups.
- **Abrir pasta de backups:** abre a pasta no Explorador.
- **Verificar todos os backups:** confere a integridade de todos, para saber se algum arquivo foi alterado ou corrompido.
- **Limite do jogo...:** escolhe quantos backups automáticos manter do jogo selecionado na lista: **Seguir as Configurações**, **Manter todos** ou **Manter só os últimos** (você escolhe o número). A escolha do jogo vale mais que a das Configurações. Backups manuais nunca são apagados.

![Janela Limite do jogo](docs/img/guia-6-limite-do-jogo.png)

### Lista de backups
Colunas: **Jogo**, **Loja**, **Data do backup**, **Itens** e **Tipo**. Selecione um backup para ver o plano de restauração na tabela de baixo. A **Loja** é gravada junto com o backup; nos backups feitos antes da versão 1.0.5 ela é calculada pelo caminho de origem.

### Plano de restauração
Colunas: **Item do backup**, **Situação** e **Será restaurado em**.
- **Nova pasta do jogo (opcional) + Aplicar:** use se o jogo foi reinstalado em outra pasta ou disco e o programa não o achou sozinho. Escolha a nova pasta com **Procurar...** e clique em **Aplicar**.
- **Conta de destino (Steam/Ubisoft):** para jogos cujo save fica numa pasta com o número da sua conta. "Automática" escolhe a conta encontrada neste PC; se houver mais de uma, você escolhe.
- **Fazer cópia de segurança do que for substituído:** marcada por padrão (recomendado). Antes de restaurar, guarda o que já existe num backup "antes de restaurar". Se essa cópia falhar, a restauração é cancelada.

### Botões
- **Alterar destino...:** muda manualmente onde um item será restaurado.
- **Ver arquivos:** lista os arquivos do backup.
- **Verificar integridade:** confere se os arquivos do backup selecionado não foram alterados.
- **Excluir backup:** apaga o backup selecionado do disco (pede confirmação).
- **Uma coisa de cada vez:** backup, restauração, exclusão e limpeza do limite não acontecem ao mesmo tempo. Se uma delas estiver em andamento, o programa pede para esperar, e os backups automáticos esperam na fila. Se o backup escolhido já tiver sido apagado (pelo limite ou pela substituição do periódico), a restauração é cancelada antes de mexer no save.
- **Restaurar:** devolve os arquivos aos destinos mostrados. **Feche o jogo antes:** o programa avisa se o jogo ou o launcher estiver aberto, porque ele poderia sobrescrever o save restaurado. Também pede confirmação e avisa se houver itens ignorados ou arquivos executáveis no backup.


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-6"></a>

## 6. Aba "Jogos personalizados"

Para jogos que **não estão na lista conhecida**, ou cujo save fica em lugar incomum. O jogo cadastrado passa a aparecer nas sugestões, na verificação, no backup e na restauração.

![Aba Jogos personalizados](docs/img/guia-3-personalizados.png)
*Aba "Jogos personalizados"*

| Campo / botão | O que faz |
|---|---|
| **Nome do jogo** | Nome que você quer usar. |
| **AppID Steam (opcional)** | Se o jogo for da Steam. |
| **Caminho do save** | Uma pasta, um arquivo (aceita `*` e `?`, ex.: `C:\Jogo\Saves\*.sav`) ou uma chave do registro (`HKEY_CURRENT_USER\Software\...`). |
| **Pasta... / Arquivo...** | Escolhe pela janela de seleção. |
| **Adicionar** | Coloca o caminho na lista do jogo. |
| **Remover caminho** | Tira o caminho selecionado da lista. |
| **Novo jogo** | Limpa os campos para cadastrar outro. |
| **Salvar jogo** | Grava o jogo (precisa de nome e pelo menos um caminho). |
| **Excluir jogo** | Remove o cadastro. **Os backups já feitos não são apagados.** |
| **Exportar jogos...** | Grava todos os jogos personalizados num arquivo `.json` que funciona em outro PC: as pastas do usuário viram marcadores (ex.: `<winAppData>`), e o seu nome de usuário do Windows e os IDs de conta Steam não vão no arquivo. Caminhos fora da pasta do usuário (ex.: `D:\Jogos`) continuam fixos e só funcionam se o outro PC tiver a mesma pasta. |
| **Importar jogos...** | Lê um arquivo exportado e adiciona os jogos, com os caminhos convertidos para este PC. Se um jogo já existe aqui com outros caminhos, o programa pergunta se substitui ou mantém o seu. |


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-7"></a>

## 7. Aba "Configurações"

Lembre de clicar em **Salvar configurações** depois de mudar algo.

![Aba Configurações, parte 1](docs/img/guia-4-config-parte1.png)
*Aba "Configurações", parte 1 (de cima)*

![Aba Configurações, parte 2](docs/img/guia-5-config-parte2.png)
*Aba "Configurações", parte 2 (role a tela para baixo)*

### Backups
- **Pasta dos backups / Procurar... / Abrir:** onde os backups ficam. Vazio = pasta `Meus Saves` ao lado do programa. Pode ser outro disco ou uma pasta do OneDrive.
- **Avisar acima de (MB):** o programa avisa antes de copiar algo maior que esse tamanho (padrão 500 MB).
- **Conferir a cópia depois de copiar:** relê o que foi copiado para garantir que ficou idêntico.
- **Conferir a integridade do backup antes de restaurar:** impede restaurar arquivos alterados ou corrompidos.
- **Suporte a caminhos longos, acima de 260 caracteres:** necessário para alguns jogos com pastas muito profundas.

### Bandeja e inicialização
- **Continuar rodando na bandeja do Windows ao fechar a janela:** o programa vai para a bandeja (perto do relógio) em vez de encerrar. Necessário para o backup automático continuar funcionando com a janela fechada. Se você fechar o programa (ou ele for se atualizar) durante um backup, uma restauração ou a limpeza do limite, ele pergunta e fecha sozinho assim que o trabalho terminar, para não deixar nenhuma cópia pela metade.
- **Iniciar com o Windows:** abre o programa ao ligar o PC (escondido na bandeja, se a opção anterior estiver ligada).

### Backups automáticos
- **Backup automático quando um jogo vigiado fechar:** o programa percebe o jogo fechar e faz o backup.
- **Backup periódico enquanto o jogo está aberto:** faz backups em intervalos enquanto você joga. Defina **Repetir a cada (minutos)** (padrão 15).
- **Limitar os backups automáticos de cada jogo:** desligado por padrão (o programa guarda todos). Ligado, depois de cada backup automático ("ao fechar" ou periódico) os automáticos mais antigos daquele jogo são apagados até sobrar o número de **Manter os últimos (por jogo)**. Backups manuais nunca são apagados. Ao salvar, se algum jogo já passar do limite, o programa pergunta se apaga agora ou só no próximo backup automático. Para um número diferente em um jogo, use **Limite do jogo...** no Modo de restauração.
- **Jogos vigiados:** lista dos jogos marcados em **Vigiar jogo**. **Remover vigiado** tira o jogo da lista. **Ligar/desligar periódico no jogo** controla o periódico por jogo. **Periódico: nova versão / substituir** escolhe, jogo a jogo, o que o backup periódico faz: **Nova versão** cria um backup novo a cada intervalo; **Substitui** guarda só o último backup periódico de cada vez que você joga (cada novo troca o anterior da mesma sessão). Backups manuais e "ao fechar" nunca são substituídos, e o anterior só é apagado depois que o novo deu certo.

### Ferramentas
- **Salvar configurações:** grava tudo o que foi alterado.
- **Diagnóstico:** relatório com a versão, as fontes do manifesto, pastas usadas e estado geral. Tem uma opção para **ocultar dados pessoais** antes de copiar.
- **Autoteste:** roda uma bateria de testes (backup, restauração, integridade) numa pasta temporária, sem tocar nos seus saves. Serve para ver se o programa funciona bem neste PC.
- **Abrir log / Abrir pasta do programa:** abrem o arquivo de log e a pasta do programa.
- **Copiar log (sem dados pessoais):** copia o log com seu nome de usuário e caminhos pessoais ocultados, para enviar em pedidos de ajuda.

### Atualização do programa
- **Novas versões:** consulta as releases do projeto no GitHub. Se houver versão nova, mostra as novidades, baixa, **confere o tamanho, o hash e a assinatura digital do autor** e pergunta se quer instalar. Para instalar, o programa fecha, troca os arquivos e abre de novo. Seus backups, configurações e jogos personalizados são preservados.
  - Com o **.exe**, atualiza a pasta inteira. Com o **código Python**, substitui os arquivos do programa.
  - Se algo falhar na troca, o programa volta para a versão anterior.
  - Não funciona se o programa estiver em pasta sem permissão de escrita (ex.: `Program Files`) nem em cópia de desenvolvimento com Git.

### Idioma
- **Idioma da interface:** Português (Brasil, padrão), English ou Español. A mudança vale ao reiniciar o programa. O nome do programa e a palavra "backup" não são traduzidos.


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-8"></a>

## 8. Barra superior e barra de status

- **Abas** no topo: Modo de backup, Modo de restauração, Jogos personalizados e Configurações.
- **Ver no Git** (canto superior direito): abre a página do projeto no GitHub.
- **Barra de status** (embaixo): à esquerda, o que o programa está fazendo; à direita, **Versão** e **Feito por**.


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-9"></a>

## 9. O que o programa pode e não pode fazer

### Pode
- Localizar saves de milhares de jogos conhecidos (lista do Ludusavi/PCGamingWiki, de várias lojas e plataformas) e procurar saves de jogos fora da lista.
- Fazer backups com data e hora, sem sobrescrever os antigos, com conferência da cópia e selo de integridade.
- Restaurar no local original ou em outro lugar (jogo reinstalado em outra pasta/disco, outra conta Steam/Ubisoft).
- Fazer backup automático quando o jogo fecha ou de tempos em tempos enquanto você joga.
- Guardar backups em outro disco ou numa pasta sincronizada (como o OneDrive).
- Funcionar **sem internet** (a lista de jogos vem embutida; baixar uma lista mais nova é opcional).
- Cadastrar jogos, pastas, arquivos e chaves do registro que você mesmo indicar.
- Se atualizar sozinho (com sua confirmação), com verificação de assinatura.

### Não pode
- **Garantir que todo jogo seja encontrado.** Se o jogo não estiver na lista e a varredura não achar, cadastre-o em **Jogos personalizados**.
- **Sincronizar saves na nuvem** ou entre computadores. O programa copia para uma pasta; se essa pasta for sincronizada por outro serviço (OneDrive, por exemplo), é esse serviço que sincroniza.
- **Fazer backup do jogo em si** (instalação, mods grandes, capturas). Só dos saves e dos arquivos que você indicar.
- **Editar, converter ou consertar saves.** Ele só copia e restaura.
- **Restaurar saves de uma versão do jogo incompatível.** Se o jogo mudou o formato do save, a restauração pode não funcionar.
- **Salvar por você enquanto o jogo está aberto sem configuração.** O backup automático só funciona para jogos marcados em **Vigiar jogo**.
- **Rodar em Linux ou macOS.** É um programa para Windows.
- **Substituir um backup completo do PC.** Ele protege os saves, e não o resto do sistema.
- **Restaurar para pastas de sistema ou lugares protegidos.** Por segurança, alguns destinos são bloqueados.


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-10"></a>

## 10. Onde ficam os arquivos

Tudo fica **ao lado do programa**, exceto o cache do manifesto:

| Arquivo / pasta | O que é |
|---|---|
| `Meus Saves\` | Seus backups (se você não escolheu outra pasta). |
| `configuracoes.json` | Suas configurações. |
| `jogos_personalizados.json` | Seus jogos personalizados. |
| `savefinder.log` | Registro de eventos e erros. |
| `%LOCALAPPDATA%\savefinder\` | Cache da lista de jogos baixada e arquivos temporários de atualização. |

Na versão instalada, a pasta do programa é `%LOCALAPPDATA%\Programs\AcheMeuSave` (ou a que você escolheu) e os backups ficam na pasta escolhida no instalador (padrão: `Área de Trabalho\Meus Saves`). O arquivo `instalacao.json`, criado pelo instalador, guarda o que foi instalado, para a desinstalação.

Para **levar tudo para outro PC**, copie a pasta do programa (com `configuracoes.json` e `jogos_personalizados.json`) e a sua pasta de backups. Para levar só os jogos personalizados, use **Exportar jogos...**.


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-11"></a>

## 11. Segurança e privacidade

- O programa roda **localmente** e não envia seus dados. Só acessa a internet para baixar a lista de jogos e verificar atualizações.
- Atualizações só são instaladas se vierem do GitHub deste projeto por HTTPS, com tamanho e hash corretos e **assinatura digital do autor**.
- A restauração valida os caminhos, bloqueia destinos perigosos e avisa quando um backup contém executáveis.
- Relatórios e logs têm opção de **ocultar dados pessoais** antes de copiar.
- Mais detalhes em [SEGURANCA.md](SEGURANCA.md).


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-12"></a>

## 12. Problemas comuns

| Problema | O que fazer |
|---|---|
| O Windows bloqueia o programa | Veja a seção 2. Clique em **Mais informações** e **Executar assim mesmo**. |
| Não achou o save do jogo | Preencha **Pasta do jogo**, tente os outros **Métodos**, use **Busca profunda** ou cadastre em **Jogos personalizados**. |
| Aparece só "Palpite" | O programa não tem certeza. Abra a pasta, confira o conteúdo e só então faça backup. |
| "Vigiar jogo" pede a pasta | Preencha **Pasta do jogo** com a pasta de instalação e tente de novo. |
| Backup automático não roda | Ligue **Backup automático...** em Configurações, marque o jogo em **Vigiar jogo** e, se quiser que funcione com a janela fechada, ligue **Continuar rodando na bandeja**. |
| Restauração recusada | Veja a mensagem. Pode ser integridade (arquivo alterado), destino bloqueado ou o jogo ainda aberto. |
| "Novas versões" não atualiza | Verifique a internet, a permissão de escrita da pasta e se a release do GitHub tem o pacote e a assinatura. |
| Erro desconhecido | **Diagnóstico** e **Copiar log (sem dados pessoais)** e abra uma *issue* na página do projeto. |


[⬆ Voltar ao sumário](#sumario)

---

<a id="pt-13"></a>

## 13. Desinstalar

### Se você usou o instalador
1. Abra **Configurações do Windows > Aplicativos > Aplicativos instalados**, procure **Ache meu Save** e clique em **Desinstalar**.
2. Se o programa estiver aberto, ele pede para você fechá-lo (inclusive na bandeja, perto do relógio).
3. Ele pergunta se você quer **manter os backups e as configurações**. A resposta recomendada é **Sim**: eles ficam guardados e voltam a ser usados se você instalar de novo. Se responder **Não**, ele pede uma confirmação e só então apaga, e apenas as pastas de backup que o próprio programa criou.

A desinstalação remove os arquivos do programa, os atalhos, a entrada em Aplicativos instalados e a inicialização com o Windows.

### Se você usa a versão portátil (.zip)
1. Em **Configurações**, desmarque **Iniciar com o Windows** e clique em **Salvar configurações** (isso remove a entrada de inicialização).
2. Feche o programa (inclusive pela bandeja).
3. Apague a pasta do programa. **Copie antes a pasta `Meus Saves`** se quiser manter seus backups.
4. Opcional: apague `%LOCALAPPDATA%\savefinder`.

[⬆ Voltar ao sumário](#sumario)


---

<a id="en"></a>

# English

This guide explains how to install the program, what each tab, button and option does, and what the program can and cannot do.

<a id="en-1"></a>

## 1. What it is

**Ache meu Save** finds the save folders of your games on Windows, copies those saves into a backups folder, and lets you restore them later (on the same PC, on another drive, or after reinstalling the game).

It **needs no installer**: it is a portable program that runs from its own folder.


[⬆ Back to the index](#sumario)

---

<a id="en-2"></a>

## 2. Installation

### Option A: installer, the simplest
1. Open this project's [Releases](../../releases) page and download **`AcheMeuSave-Setup-X.Y.Z.exe`** (the latest version).
2. Open the file. If "Windows protected your PC" appears, click **More info** and then **Run anyway** (see item 4 of option B).
3. **Screen 1:** check the program folder (the default is `%LOCALAPPDATA%\Programs\AcheMeuSave`, for your user only, with no administrator prompt) and whether you want a desktop shortcut. The installer language can be changed in the top corner.
4. **Screen 2:** choose where to keep the backups. The default is `Desktop\Meus Saves`; if you pick another folder, the program creates `Meus Saves` inside it. If the folder is in OneDrive, the installer warns you (the backups would also go to the cloud). You can change it later in **Settings**.
5. Click **Install**. At the end, leave **Start Ache meu Save** ticked and click **Finish**.

The installer checks the program's digital signature before installing. It creates the Start menu shortcut and registers the program in **Windows Settings > Installed apps**. Installing again on top (or a newer version) only replaces the program files: your settings and backups stay.

### Option B: portable version (.zip), no installation
1. On the [Releases](../../releases) page, download **`AcheMeuSave-X.Y.Z.zip`**.
2. Extract the zip into a folder where you have write permission, for example `C:\Programs\AcheMeuSave` or `Documents`. **Avoid `C:\Program Files`**: the program writes settings and backups next to itself.
3. Open **`AcheMeuSave.exe`** inside the extracted folder.
4. **Windows warning on first run:** "Windows protected your PC" may appear. This happens because the program has no code-signing certificate (they are paid). Click **More info** and then **Run anyway**. If you want, first check that the download is the original one (see [SEGURANCA.md](SEGURANCA.md), in Portuguese).

> Keep **all the files in the folder together**. Do not move only the `.exe` somewhere else.

### Option C: run from source code (Python)
1. Install Python 3.10 or newer (tick **Add Python to PATH** in the installer).
2. Download the source code (**Code** button, then **Download ZIP**) and extract it.
3. In Command Prompt, inside the folder: `pip install -r requirements.txt`
4. Start it with: `python savefinder_gui.pyw`

### Option D: build your own .exe
Double-click `build.bat` (needs Python and internet). The result is in `dist\AcheMeuSave\`.

### Updating
In **Settings**, the **New versions** button looks for a new version, downloads it and asks whether you want to install it. See [section 7](#en-7).

When it opens, the program also checks for a new version by itself. If there is one, a notice appears with **Update now** and **Keep current version**. If you tick **Do not remind me about version X** and click **Keep current version**, the notice only comes back when an even newer version is released. The **New versions** button keeps working at any time.

The program opens only once: if it is already open (even hidden in the tray), opening it again just brings the window to the front.


[⬆ Back to the index](#sumario)

---

<a id="en-3"></a>

## 3. First use in 5 steps

1. Open the program. The footer shows how many games it knows ("Loaded database: N known games").
2. On the **Backup mode** tab, start typing the game name and pick one of the suggestions (the AppID fills in by itself).
3. Click **Search this game**. The results appear in the table.
4. Select the save row and click **Make backup**.
5. To get the save back later, open the **Restore mode** tab, pick the backup and click **Restore**.


[⬆ Back to the index](#sumario)

---

<a id="en-4"></a>

## 4. "Backup mode" tab

Used to **find** saves and **copy** them.

![Backup mode tab](docs/img/guia-1-backup.png)
*"Backup mode" tab (screenshot with the interface in Portuguese)*

### Fields
| Field | What it does |
|---|---|
| **Game name:** | Type the name. Suggestions appear from the list of known games and from your custom games. |
| **AppID** | The game's Steam number. It fills in by itself when you pick a suggestion. It also lets you search by number. |
| **Game folder (optional):** | The folder where the game is installed. It helps find saves stored inside the game folder and is required for the **Watch game** button. |
| **Browse...** | Opens the folder picker to choose the game folder. |
| **Method:** | How the program searches (see below). |

### Method
- **Automatic (recommended):** uses the manifest; if it finds nothing, it scans; if it still finds nothing and there is an AppID, it tries PowerShell.
- **Ludusavi manifest only:** uses only the known list of paths. The most reliable and the fastest.
- **Scan by AppID/name only:** looks in the usual save locations (Documents, AppData, etc.) for folders that look like the game. It produces "guesses".
- **PowerShell only (needs the AppID):** searches with PowerShell. Slower.

### Options
- **Deep search (PowerShell on all drives):** scans every drive on the PC. It takes a long time; use it only when nothing was found.
- **Hide unlikely results (includes empty folders):** hides shortcuts, logs, caches and empty folders. Untick it to see everything.
- **Update manifest:** downloads the latest Ludusavi game list. Without internet, the program keeps using the last list (or the embedded one).

### Search buttons
- **Search this game:** searches for the game you typed.
- **Scan all games on this PC:** checks every known game and shows those that have a save on this PC. It may take a while.
- **Cancel:** stops the search in progress. The green bar shows the progress.

### Results table
Columns: **Game**, **AppID**, **Store**, **Source** (where the result came from), **Modified**, **Last backup**, **Size** and **Path**.

**Store** shows the store or launcher the save belongs to (Steam, Epic Games, GOG, Xbox / Microsoft Store, Ubisoft Connect, EA, Battle.net, Amazon Games, itch.io or Heroic). The program only states the store when there is **proof**: the path shows the store, the save folder contains the ID of a Steam account on this PC or a `steam_autocloud.vdf` file, or Steam itself registered the game on this PC (install, `userdata` folder or "last played"). Without proof from Steam, **Emulator** appears: save in typical emulator folders (GSE Saves, Goldberg, CODEX, OnlineFix, etc.), a Steam ID that belongs to no account on this PC, or a game with a Steam AppID that this PC's Steam never registered. **—** means there is no proof of any store; the program prefers not to guess.

**Last backup** shows the date of the most recent backup of that path, or **Never**. With **⚠** in front, the save was modified after that backup: it is worth making a new one. The status bar also says how many are like that.

**Games with several paths** are grouped into a single row, with the number of paths, the total size and the most recent date. Click the small arrow on the left (or double-click the row) to see each path: they appear right below, with the game name slightly indented.

**When the program opens**, the table already shows the games you have with a **saved backup** and the **watched** ones (source "Saved backup" or "Watched"), without scanning the PC. Only paths that still exist on this PC are shown. To look for other games, use **Scan all games on this PC** or the search by name.

**Checkboxes:** each row has a checkbox to the left of the name. Whatever is checked is exactly what goes into the backup. Checking the game box checks its confirmed paths (you check scan guesses one by one); if the game box shows a dash, only some paths are checked. With nothing checked, **Make backup** uses the selected row, as before: all the confirmed paths of the game. **Copy path** on the game row copies all the paths.

Colour legend: **● Confirmed (manifest/custom)** comes from the known list or from what you registered. **● Guess (scan)** is a guess made by the program; check it before trusting it.

### Action buttons (under the table)
- **Open folder:** opens the selected result's folder in Explorer.
- **Copy path:** copies the path to the clipboard.
- **Make backup:** copies the selection to the backups folder. Before copying, the program warns you if the save looks identical to the last backup or if the size is above the limit set in Settings. Each backup is stored with date and time and **never overwrites** earlier ones. The program verifies the copy (option in Settings) and records an "integrity seal".
- **Watch game:** marks the selected game for automatic backup when it closes (and/or periodic backup). It requires the game folder to be filled in. See section 7.


[⬆ Back to the index](#sumario)

---

<a id="en-5"></a>

## 5. "Restore mode" tab

Used to **put back** a save from a backup.

![Restore mode tab](docs/img/guia-2-restauracao.png)
*"Restore mode" tab (screenshot with the interface in Portuguese)*

### Top bar
- **Refresh list:** rereads the backups folder.
- **Open backups folder:** opens the folder in Explorer.
- **Verify all backups:** checks the integrity of all of them, to find out whether any file was changed or corrupted.
- **Game limit...:** chooses how many automatic backups to keep for the game selected in the list: **Follow Settings**, **Keep all** or **Keep only the latest** (you choose the number). The game's choice takes priority over the one in Settings. Manual backups are never deleted.

![Game limit window](docs/img/guia-6-limite-do-jogo.png)

### Backup list
Columns: **Game**, **Store**, **Backup date**, **Items** and **Type**. Select a backup to see the restore plan in the table below. The **Store** is saved with the backup; for backups made before version 1.0.5 it is worked out from the source path.

### Restore plan
Columns: **Backup item**, **Status** and **Will be restored to**.
- **New game folder (optional): + Apply:** use it if the game was reinstalled in another folder or drive and the program did not find it by itself. Choose the new folder with **Browse...** and click **Apply**.
- **Destination account (Steam/Ubisoft):** for games whose save sits in a folder named after your account number. "Automatic" picks the account found on this PC; if there is more than one, you choose.
- **Make a safety copy of what gets replaced:** ticked by default (recommended). Before restoring, it stores what already exists in a "before restoring" backup. If that copy fails, the restore is cancelled.

### Buttons
- **Change destination...:** manually changes where an item will be restored.
- **View files:** lists the files in the backup.
- **Verify integrity:** checks that the selected backup's files were not altered.
- **Delete backup:** deletes the selected backup from disk (asks for confirmation).
- **One thing at a time:** backup, restore, deletion and the limit cleanup never run at the same time. If one of them is in progress, the program asks you to wait, and automatic backups wait in line. If the chosen backup has already been deleted (by the limit or by the periodic replacement), the restore is canceled before touching the save.
- **Restore:** puts the files back in the destinations shown. **Close the game first:** the program warns you if the game or its launcher is open, because it could overwrite the restored save. It also asks for confirmation and warns if there are ignored items or executable files in the backup.


[⬆ Back to the index](#sumario)

---

<a id="en-6"></a>

## 6. "Custom games" tab

For games that are **not in the known list**, or whose save is in an unusual place. A registered game then appears in suggestions, in the scan, in backup and in restore.

![Custom games tab](docs/img/guia-3-personalizados.png)
*"Custom games" tab (screenshot with the interface in Portuguese)*

| Field / button | What it does |
|---|---|
| **Game name:** | The name you want to use. |
| **Steam AppID (optional):** | If the game is from Steam. |
| **Save path:** | A folder, a file (accepts `*` and `?`, e.g. `C:\Game\Saves\*.sav`) or a registry key (`HKEY_CURRENT_USER\Software\...`). |
| **Folder... / File...** | Choose through the selection window. |
| **Add** | Puts the path in the game's list. |
| **Remove path** | Takes the selected path off the list. |
| **New game** | Clears the fields so you can register another one. |
| **Save game** | Saves the game (needs a name and at least one path). |
| **Delete game** | Removes the registration. **Backups already made are not deleted.** |
| **Export games...** | Saves all custom games to a `.json` file that works on another PC: user folders become placeholders (e.g. `<winAppData>`), and your Windows user name and Steam account IDs are not included. Paths outside the user folder (e.g. `D:\Games`) stay fixed and only work if the other PC has the same folder. |
| **Import games...** | Reads an exported file and adds the games, with the paths converted for this PC. If a game already exists here with other paths, the program asks whether to replace it or keep yours. |


[⬆ Back to the index](#sumario)

---

<a id="en-7"></a>

## 7. "Settings" tab

Remember to click **Save settings** after changing something.

![Settings tab, part 1](docs/img/guia-4-config-parte1.png)
*"Settings" tab, part 1 (top), screenshot with the interface in Portuguese*

![Settings tab, part 2](docs/img/guia-5-config-parte2.png)
*"Settings" tab, part 2 (scroll down), screenshot with the interface in Portuguese*

### Backups
- **Backups folder: / Browse... / Open:** where backups are kept. Empty = the `Meus Saves` folder next to the program. It can be another drive or a OneDrive folder.
- **Warn above (MB):** the program warns before copying something larger than this size (default 500 MB).
- **Verify the copy after copying:** rereads what was copied to make sure it is identical.
- **Check backup integrity before restoring:** prevents restoring altered or corrupted files.
- **Long path support, above 260 characters:** needed for some games with very deep folders.

### Tray and startup
- **Keep running in the Windows tray when the window is closed:** the program goes to the tray (near the clock) instead of quitting. Needed for automatic backup to keep working with the window closed. If you close the program (or it is about to update) during a backup, a restore or the limit cleanup, it asks and closes by itself as soon as the work is done, so no copy is left half done.
- **Start with Windows:** opens the program when the PC starts (hidden in the tray if the previous option is on).

### Automatic backups
- **Automatic backup when a watched game closes:** the program notices the game closing and makes the backup.
- **Periodic backup while the game is open:** makes backups at intervals while you play. Set **Repeat every (minutes):** (default 15).
- **Limit the automatic backups of each game:** off by default (the program keeps all of them). When on, after each automatic backup ("on close" or periodic) the oldest automatic backups of that game are deleted until only the number in **Keep the latest (per game)** is left. Manual backups are never deleted. When you save, if a game is already over the limit, the program asks whether to delete them now or only at the next automatic backup. For a different number in one game, use **Game limit...** in Restore mode.
- **Watched games:** the list of games marked with **Watch game**. **Stop watching** removes the game from the list. **Turn periodic on/off for the game** controls periodic backup per game. **Periodic: new version / replace** chooses, game by game, what the periodic backup does: **New version** creates a new backup at each interval; **Replaces** keeps only the latest periodic backup of each play session (each new one replaces the previous one from the same session). Manual and "on close" backups are never replaced, and the previous one is only deleted after the new one succeeds.

### Tools
- **Save settings:** saves everything you changed.
- **Diagnostics:** report with the version, the manifest sources, folders in use and general state. It has an option to **hide personal data** before copying.
- **Self-test:** runs a set of tests (backup, restore, integrity) in a temporary folder, without touching your saves. It shows whether the program works well on this PC.
- **Open log / Open program folder:** open the log file and the program folder.
- **Copy log (no personal data):** copies the log with your user name and personal paths hidden, to send when asking for help.

### Program update
- **New versions:** checks the project's releases on GitHub. If there is a new version, it shows what is new, downloads it, **verifies the size, the hash and the author's digital signature**, and asks whether you want to install it. To install, the program closes, swaps the files and opens again. Your backups, settings and custom games are preserved.
  - With the **.exe**, it updates the whole folder. With the **Python code**, it replaces the program files.
  - If something fails during the swap, the program goes back to the previous version.
  - It does not work if the program is in a folder without write permission (e.g. `Program Files`), nor in a development copy under Git.

### Language
- **Interface language:** Português (Brasil, default), English or Español. The change applies when you restart the program. The program name and the word "backup" are not translated.


[⬆ Back to the index](#sumario)

---

<a id="en-8"></a>

## 8. Top bar and status bar

- **Tabs** at the top: Backup mode, Restore mode, Custom games and Settings.
- **View on Git** (top right corner): opens the project page on GitHub.
- **Status bar** (bottom): on the left, what the program is doing; on the right, **Version** and **Made by**.


[⬆ Back to the index](#sumario)

---

<a id="en-9"></a>

## 9. What the program can and cannot do

### It can
- Locate saves for thousands of known games (the Ludusavi/PCGamingWiki list, covering many stores and platforms) and look for saves of games outside the list.
- Make backups with date and time, without overwriting old ones, with copy verification and an integrity seal.
- Restore to the original location or elsewhere (game reinstalled in another folder/drive, another Steam/Ubisoft account).
- Make an automatic backup when the game closes, or from time to time while you play.
- Keep backups on another drive or in a synced folder (such as OneDrive).
- Work **without internet** (the game list is embedded; downloading a newer list is optional).
- Register games, folders, files and registry keys that you point out yourself.
- Update itself (with your confirmation), with signature verification.

### It cannot
- **Guarantee that every game is found.** If the game is not in the list and the scan finds nothing, register it in **Custom games**.
- **Sync saves to the cloud** or between computers. The program copies into a folder; if that folder is synced by another service (OneDrive, for example), that service does the syncing.
- **Back up the game itself** (installation, large mods, screenshots). Only the saves and the files you point to.
- **Edit, convert or repair saves.** It only copies and restores.
- **Restore saves from an incompatible game version.** If the game changed its save format, restoring may not work.
- **Back up for you while the game is open with no setup.** Automatic backup only works for games marked with **Watch game**.
- **Run on Linux or macOS.** It is a Windows program.
- **Replace a full PC backup.** It protects saves, not the rest of the system.
- **Restore into system folders or protected places.** For safety, some destinations are blocked.


[⬆ Back to the index](#sumario)

---

<a id="en-10"></a>

## 10. Where the files are

Everything lives **next to the program**, except the manifest cache:

| File / folder | What it is |
|---|---|
| `Meus Saves\` | Your backups (if you did not choose another folder). |
| `configuracoes.json` | Your settings. |
| `jogos_personalizados.json` | Your custom games. |
| `savefinder.log` | Log of events and errors. |
| `%LOCALAPPDATA%\savefinder\` | Cache of the downloaded game list and temporary update files. |

In the installed version, the program folder is `%LOCALAPPDATA%\Programs\AcheMeuSave` (or the one you chose) and the backups are in the folder chosen in the installer (default: `Desktop\Meus Saves`). The `instalacao.json` file, created by the installer, records what was installed, for uninstalling.

To **move everything to another PC**, copy the program folder (with `configuracoes.json` and `jogos_personalizados.json`) and your backups folder. To move only the custom games, use **Export games...**.


[⬆ Back to the index](#sumario)

---

<a id="en-11"></a>

## 11. Security and privacy

- The program runs **locally** and does not send your data anywhere. It only uses the internet to download the game list and check for updates.
- Updates are installed only if they come from this project's GitHub over HTTPS, with the correct size and hash and the **author's digital signature**.
- Restoring validates paths, blocks dangerous destinations and warns when a backup contains executables.
- Reports and logs have an option to **hide personal data** before copying.
- More details in [SEGURANCA.md](SEGURANCA.md) (in Portuguese).


[⬆ Back to the index](#sumario)

---

<a id="en-12"></a>

## 12. Common problems

| Problem | What to do |
|---|---|
| Windows blocks the program | See section 2. Click **More info** and **Run anyway**. |
| The game's save was not found | Fill in **Game folder:**, try the other **Methods**, use **Deep search** or register it in **Custom games**. |
| Only "Guess" results appear | The program is not sure. Open the folder, check the contents and only then make a backup. |
| "Watch game" asks for the folder | Fill in **Game folder:** with the installation folder and try again. |
| Automatic backup does not run | Turn on **Automatic backup...** in Settings, mark the game with **Watch game** and, if you want it to work with the window closed, turn on **Keep running in the Windows tray**. |
| Restore refused | Read the message. It may be integrity (altered file), a blocked destination or the game still open. |
| "New versions" does not update | Check your internet, the folder's write permission, and whether the GitHub release has the package and the signature. |
| Unknown error | Use **Diagnostics** and **Copy log (no personal data)** and open an *issue* on the project page. |


[⬆ Back to the index](#sumario)

---

<a id="en-13"></a>

## 13. Uninstalling

### If you used the installer
1. Open **Windows Settings > Apps > Installed apps**, find **Ache meu Save** and click **Uninstall**.
2. If the program is open, it asks you to close it (including from the tray, near the clock).
3. It asks whether you want to **keep the backups and settings**. The recommended answer is **Yes**: they stay saved and are used again if you reinstall. If you answer **No**, it asks for confirmation and only then deletes, and only the backup folders the program itself created.

Uninstalling removes the program files, the shortcuts, the Installed apps entry and the start-with-Windows entry.

### If you use the portable version (.zip)
1. In **Settings**, untick **Start with Windows** and click **Save settings** (this removes the startup entry).
2. Close the program (including from the tray).
3. Delete the program folder. **Copy the `Meus Saves` folder first** if you want to keep your backups.
4. Optional: delete `%LOCALAPPDATA%\savefinder`.

[⬆ Back to the index](#sumario)


---

<a id="es"></a>

# Español

Esta guía explica cómo instalar el programa, qué hace cada pestaña, botón y opción, y qué puede y qué no puede hacer.

<a id="es-1"></a>

## 1. Qué es

**Ache meu Save** encuentra las carpetas de partidas guardadas (saves) de tus juegos en Windows, copia esas partidas a una carpeta de backups y permite restaurarlas más tarde (en el mismo PC, en otro disco o después de reinstalar el juego).

**No necesita instalador**: es un programa portátil que funciona desde su propia carpeta.


[⬆ Volver al índice](#sumario)

---

<a id="es-2"></a>

## 2. Instalación

### Opción A: instalador, la más sencilla
1. Abre la página de [Releases](../../releases) de este proyecto y descarga **`AcheMeuSave-Setup-X.Y.Z.exe`** (la versión más reciente).
2. Abre el archivo. Si aparece "Windows protegió su PC", haz clic en **Más información** y luego en **Ejecutar de todas formas** (consulta el punto 4 de la opción B).
3. **Pantalla 1:** revisa la carpeta del programa (por defecto `%LOCALAPPDATA%\Programs\AcheMeuSave`, solo para tu usuario, sin pedir administrador) y si quieres el acceso directo en el Escritorio. El idioma del instalador se puede cambiar en la esquina superior.
4. **Pantalla 2:** elige dónde guardar los backups. Por defecto es `Escritorio\Meus Saves`; si eliges otra carpeta, el programa crea `Meus Saves` dentro de ella. Si la carpeta está en OneDrive, el instalador avisa (los backups también irían a la nube). Puedes cambiarla luego en **Configuración**.
5. Haz clic en **Instalar**. Al final, deja marcado **Iniciar Ache meu Save** y haz clic en **Finalizar**.

El instalador verifica la firma digital del programa antes de instalar. Crea el acceso directo en el menú Inicio y registra el programa en **Configuración de Windows > Aplicaciones instaladas**. Instalar de nuevo encima (o una versión más nueva) solo reemplaza los archivos del programa: tu configuración y tus backups se quedan.

### Opción B: versión portátil (.zip), sin instalar
1. En la página de [Releases](../../releases), descarga **`AcheMeuSave-X.Y.Z.zip`**.
2. Extrae el zip en una carpeta donde tengas permiso de escritura, por ejemplo `C:\Programas\AcheMeuSave` o `Documentos`. **Evita `C:\Program Files`**: el programa guarda ajustes y backups junto a sí mismo.
3. Abre **`AcheMeuSave.exe`** dentro de la carpeta extraída.
4. **Aviso de Windows la primera vez:** puede aparecer "Windows protegió su PC". Ocurre porque el programa no tiene certificado de firma de código (son de pago). Haz clic en **Más información** y luego en **Ejecutar de todas formas**. Si quieres, antes comprueba que la descarga es la original (consulta [SEGURANCA.md](SEGURANCA.md), en portugués).

> Mantén **todos los archivos de la carpeta juntos**. No muevas solo el `.exe` a otro sitio.

### Opción C: ejecutar desde el código fuente (Python)
1. Instala Python 3.10 o más reciente (marca **Add Python to PATH** en el instalador).
2. Descarga el código fuente (botón **Code**, luego **Download ZIP**) y extráelo.
3. En el Símbolo del sistema, dentro de la carpeta: `pip install -r requirements.txt`
4. Ábrelo con: `python savefinder_gui.pyw`

### Opción D: generar tu propio .exe
Haz doble clic en `build.bat` (necesita Python e internet). El resultado queda en `dist\AcheMeuSave\`.

### Actualizar
En **Configuración**, el botón **Nuevas versiones** busca una versión nueva, la descarga y pregunta si quieres instalarla. Consulta la [sección 7](#es-7).

Al abrirse, el programa también comprueba solo si hay una versión nueva. Si la hay, aparece un aviso con **Actualizar ahora** y **Mantener versión actual**. Si marcas **No volver a avisar de la versión X** y haces clic en **Mantener versión actual**, el aviso solo vuelve cuando salga una versión todavía más nueva. El botón **Nuevas versiones** sigue funcionando en cualquier momento.

El programa se abre una sola vez: si ya está abierto (incluso oculto en la bandeja), abrirlo de nuevo solo trae la ventana al frente.


[⬆ Volver al índice](#sumario)

---

<a id="es-3"></a>

## 3. Primer uso en 5 pasos

1. Abre el programa. El pie muestra cuántos juegos conoce ("Base cargada: N juegos conocidos").
2. En la pestaña **Modo de backup**, empieza a escribir el nombre del juego y elige una de las sugerencias (el AppID se rellena solo).
3. Haz clic en **Buscar este juego**. Los resultados aparecen en la tabla.
4. Selecciona la fila de la partida y haz clic en **Hacer backup**.
5. Para recuperar la partida más tarde, abre la pestaña **Modo de restauración**, elige el backup y haz clic en **Restaurar**.


[⬆ Volver al índice](#sumario)

---

<a id="es-4"></a>

## 4. Pestaña "Modo de backup"

Sirve para **encontrar** partidas y **copiarlas**.

![Pestaña Modo de backup](docs/img/guia-1-backup.png)
*Pestaña "Modo de backup" (captura con la interfaz en portugués)*

### Campos
| Campo | Qué hace |
|---|---|
| **Nombre del juego:** | Escribe el nombre. Aparecen sugerencias de la lista de juegos conocidos y de tus juegos personalizados. |
| **AppID** | Número del juego en Steam. Se rellena solo al elegir una sugerencia. También sirve para buscar por número. |
| **Carpeta del juego (opcional):** | Carpeta donde está instalado el juego. Ayuda a encontrar partidas guardadas dentro de la carpeta del juego y es necesaria para el botón **Vigilar juego**. |
| **Examinar...** | Abre el selector de carpetas para elegir la carpeta del juego. |
| **Método:** | Cómo busca el programa (ver abajo). |

### Método
- **Automático (recomendado):** usa el manifiesto; si no encuentra nada, escanea; si aun así no encuentra y hay AppID, prueba con PowerShell.
- **Solo manifiesto de Ludusavi:** usa solo la lista conocida de rutas. Es el más fiable y el más rápido.
- **Solo escaneo por AppID/nombre:** busca en los lugares habituales de partidas (Documentos, AppData, etc.) carpetas parecidas al juego. Genera "suposiciones".
- **Solo PowerShell (necesita el AppID):** busca con PowerShell. Más lento.

### Opciones
- **Búsqueda profunda (PowerShell en todos los discos):** escanea todos los discos del PC. Tarda bastante; úsala solo cuando no se haya encontrado nada.
- **Ocultar resultados improbables (incluye carpetas vacías):** oculta accesos directos, logs, cachés y carpetas vacías. Desmárcala para verlo todo.
- **Actualizar manifiesto:** descarga la lista de juegos más reciente de Ludusavi. Sin internet, el programa sigue usando la última lista (o la incorporada).

### Botones de búsqueda
- **Buscar este juego:** busca el juego escrito.
- **Verificar todos los juegos del PC:** comprueba todos los juegos conocidos y muestra los que tienen partida en este PC. Puede tardar.
- **Cancelar:** interrumpe la búsqueda en curso. La barra verde muestra el progreso.

### Tabla de resultados
Columnas: **Juego**, **AppID**, **Tienda**, **Origen** (de dónde vino el resultado), **Modificado**, **Último backup**, **Tamaño** y **Ruta**.

**Tienda** muestra la tienda o el launcher a la que pertenece la partida (Steam, Epic Games, GOG, Xbox / Microsoft Store, Ubisoft Connect, EA, Battle.net, Amazon Games, itch.io o Heroic). El programa solo afirma la tienda cuando hay **prueba**: la ruta muestra la tienda, la carpeta de la partida contiene el ID de una cuenta de Steam de este PC o el archivo `steam_autocloud.vdf`, o la propia Steam registró el juego en este PC (instalación, carpeta `userdata` o "última vez jugado"). Sin prueba de Steam aparece **Emulador**: partida en carpetas típicas de emuladores (GSE Saves, Goldberg, CODEX, OnlineFix, etc.), un ID de Steam que no es de ninguna cuenta de este PC, o un juego con AppID de Steam que la Steam de aquí nunca registró. **—** significa que no hay prueba de ninguna tienda; el programa prefiere no adivinar.

**Último backup** muestra la fecha del backup más reciente de esa ruta, o **Nunca**. Con **⚠** delante, la partida se modificó después de ese backup: conviene hacer uno nuevo. La barra de estado también dice cuántos están así.

**Los juegos con varias rutas** aparecen agrupados en una sola fila, con el número de rutas, el tamaño total y la fecha más reciente. Haz clic en la flechita de la izquierda (o doble clic en la fila) para ver cada ruta: aparecen justo debajo, con el nombre del juego un poco más a la derecha.

**Al abrir el programa**, la tabla ya muestra los juegos que tienes con **backup guardado** y los **vigilados** (origen "Backup guardado" o "Vigilado"), sin comprobar el PC. Solo aparecen rutas que todavía existen en este PC. Para buscar otros juegos, usa **Verificar todos los juegos del PC** o la búsqueda por nombre.

**Casillas:** cada fila tiene una casilla a la izquierda del nombre. Lo que esté marcado es exactamente lo que entra en el backup. Marcar la casilla del juego marca sus rutas confirmadas (las suposiciones del escaneo las marcas una por una); si la casilla del juego muestra un guion, solo parte de las rutas está marcada. Sin nada marcado, **Hacer backup** usa la fila seleccionada, como antes: todas las rutas confirmadas del juego. **Copiar ruta** en la fila del juego copia todas las rutas.

Leyenda de colores: **● Confirmado (manifiesto/personalizado)** viene de la lista conocida o de lo que registraste. **● Suposición (escaneo)** es una conjetura del programa; compruébala antes de fiarte.

### Botones de acción (debajo de la tabla)
- **Abrir carpeta:** abre la carpeta del resultado seleccionado en el Explorador.
- **Copiar ruta:** copia la ruta al portapapeles.
- **Hacer backup:** copia lo seleccionado a la carpeta de backups. Antes de copiar, el programa avisa si la partida parece igual al último backup o si el tamaño supera el límite definido en Configuración. Cada backup se guarda con fecha y hora y **nunca sobrescribe** los anteriores. El programa comprueba la copia (opción en Configuración) y registra un "sello de integridad".
- **Vigilar juego:** marca el juego seleccionado para backup automático cuando se cierre (y/o periódico). Exige que la carpeta del juego esté rellena. Consulta la sección 7.


[⬆ Volver al índice](#sumario)

---

<a id="es-5"></a>

## 5. Pestaña "Modo de restauración"

Sirve para **devolver** una partida desde un backup.

![Pestaña Modo de restauración](docs/img/guia-2-restauracao.png)
*Pestaña "Modo de restauración" (captura con la interfaz en portugués)*

### Barra superior
- **Actualizar lista:** vuelve a leer la carpeta de backups.
- **Abrir carpeta de backups:** abre la carpeta en el Explorador.
- **Verificar todos los backups:** comprueba la integridad de todos, para saber si algún archivo fue alterado o se corrompió.
- **Límite del juego...:** elige cuántos backups automáticos mantener del juego seleccionado en la lista: **Seguir la Configuración**, **Mantener todos** o **Mantener solo los últimos** (tú eliges el número). La elección del juego tiene prioridad sobre la de la Configuración. Los backups manuales nunca se borran.

![Ventana Límite del juego](docs/img/guia-6-limite-do-jogo.png)

### Lista de backups
Columnas: **Juego**, **Tienda**, **Fecha del backup**, **Elementos** y **Tipo**. Selecciona un backup para ver el plan de restauración en la tabla de abajo. La **Tienda** se guarda junto con el backup; en los backups hechos antes de la versión 1.0.5 se calcula por la ruta de origen.

### Plan de restauración
Columnas: **Elemento del backup**, **Situación** y **Se restaurará en**.
- **Nueva carpeta del juego (opcional): + Aplicar:** úsalo si el juego se reinstaló en otra carpeta o disco y el programa no lo encontró solo. Elige la nueva carpeta con **Examinar...** y haz clic en **Aplicar**.
- **Cuenta de destino (Steam/Ubisoft):** para juegos cuya partida está en una carpeta con el número de tu cuenta. "Automática" elige la cuenta encontrada en este PC; si hay más de una, eliges tú.
- **Hacer copia de seguridad de lo que se reemplace:** marcada por defecto (recomendado). Antes de restaurar, guarda lo que ya existe en un backup "antes de restaurar". Si esa copia falla, la restauración se cancela.

### Botones
- **Cambiar destino...:** cambia manualmente dónde se restaurará un elemento.
- **Ver archivos:** lista los archivos del backup.
- **Verificar integridad:** comprueba que los archivos del backup seleccionado no se hayan alterado.
- **Eliminar backup:** borra del disco el backup seleccionado (pide confirmación).
- **Una cosa a la vez:** backup, restauración, eliminación y limpieza del límite no ocurren al mismo tiempo. Si una de ellas está en curso, el programa pide esperar, y los backups automáticos esperan en la cola. Si el backup elegido ya fue borrado (por el límite o por el reemplazo del periódico), la restauración se cancela antes de tocar la partida.
- **Restaurar:** devuelve los archivos a los destinos mostrados. **Cierra el juego antes:** el programa avisa si el juego o su launcher están abiertos, porque podrían sobrescribir la partida restaurada. También pide confirmación y avisa si hay elementos ignorados o archivos ejecutables en el backup.


[⬆ Volver al índice](#sumario)

---

<a id="es-6"></a>

## 6. Pestaña "Juegos personalizados"

Para juegos que **no están en la lista conocida**, o cuya partida está en un lugar poco común. El juego registrado pasa a aparecer en las sugerencias, en la verificación, en el backup y en la restauración.

![Pestaña Juegos personalizados](docs/img/guia-3-personalizados.png)
*Pestaña "Juegos personalizados" (captura con la interfaz en portugués)*

| Campo / botón | Qué hace |
|---|---|
| **Nombre del juego:** | El nombre que quieres usar. |
| **AppID de Steam (opcional):** | Si el juego es de Steam. |
| **Ruta de la partida:** | Una carpeta, un archivo (acepta `*` y `?`, p. ej. `C:\Juego\Saves\*.sav`) o una clave del registro (`HKEY_CURRENT_USER\Software\...`). |
| **Carpeta... / Archivo...** | Elige con la ventana de selección. |
| **Añadir** | Pone la ruta en la lista del juego. |
| **Quitar ruta** | Quita de la lista la ruta seleccionada. |
| **Nuevo juego** | Limpia los campos para registrar otro. |
| **Guardar juego** | Guarda el juego (necesita nombre y al menos una ruta). |
| **Eliminar juego** | Quita el registro. **Los backups ya hechos no se borran.** |
| **Exportar juegos...** | Guarda todos los juegos personalizados en un archivo `.json` que funciona en otro PC: las carpetas del usuario se convierten en marcadores (p. ej., `<winAppData>`), y tu nombre de usuario de Windows y los ID de cuenta de Steam no se incluyen. Las rutas fuera de la carpeta del usuario (p. ej., `D:\Juegos`) quedan fijas y solo funcionan si el otro PC tiene la misma carpeta. |
| **Importar juegos...** | Lee un archivo exportado y añade los juegos, con las rutas convertidas para este PC. Si un juego ya existe aquí con otras rutas, el programa pregunta si lo reemplaza o mantiene el tuyo. |


[⬆ Volver al índice](#sumario)

---

<a id="es-7"></a>

## 7. Pestaña "Configuración"

Recuerda hacer clic en **Guardar configuración** después de cambiar algo.

![Pestaña Configuración, parte 1](docs/img/guia-4-config-parte1.png)
*Pestaña "Configuración", parte 1 (arriba), captura con la interfaz en portugués*

![Pestaña Configuración, parte 2](docs/img/guia-5-config-parte2.png)
*Pestaña "Configuración", parte 2 (desplázate hacia abajo), captura con la interfaz en portugués*

### Backups
- **Carpeta de backups: / Examinar... / Abrir:** dónde se guardan los backups. Vacío = carpeta `Meus Saves` junto al programa. Puede ser otro disco o una carpeta de OneDrive.
- **Avisar por encima de (MB):** el programa avisa antes de copiar algo mayor que ese tamaño (por defecto 500 MB).
- **Comprobar la copia después de copiar:** vuelve a leer lo copiado para asegurar que quedó idéntico.
- **Comprobar la integridad del backup antes de restaurar:** impide restaurar archivos alterados o corruptos.
- **Compatibilidad con rutas largas, de más de 260 caracteres:** necesario para algunos juegos con carpetas muy profundas.

### Bandeja e inicio
- **Seguir ejecutándose en la bandeja de Windows al cerrar la ventana:** el programa pasa a la bandeja (junto al reloj) en lugar de cerrarse. Necesario para que el backup automático siga funcionando con la ventana cerrada. Si cierras el programa (o va a actualizarse) durante un backup, una restauración o la limpieza del límite, pregunta y se cierra solo en cuanto termina el trabajo, para no dejar ninguna copia a medias.
- **Iniciar con Windows:** abre el programa al encender el PC (oculto en la bandeja, si la opción anterior está activada).

### Backups automáticos
- **Backup automático cuando se cierre un juego vigilado:** el programa nota que el juego se cierra y hace el backup.
- **Backup periódico mientras el juego está abierto:** hace backups a intervalos mientras juegas. Define **Repetir cada (minutos):** (por defecto 15).
- **Limitar los backups automáticos de cada juego:** desactivado por defecto (el programa guarda todos). Activado, después de cada backup automático ("al cerrar" o periódico) los automáticos más antiguos de ese juego se borran hasta que quede el número de **Mantener los últimos (por juego)**. Los backups manuales nunca se borran. Al guardar, si algún juego ya pasa del límite, el programa pregunta si los borra ahora o solo en el próximo backup automático. Para un número distinto en un juego, usa **Límite del juego...** en el Modo de restauración.
- **Juegos vigilados:** lista de los juegos marcados con **Vigilar juego**. **Dejar de vigilar** quita el juego de la lista. **Activar/desactivar periódico en el juego** controla el periódico por juego. **Periódico: nueva versión / reemplazar** elige, juego por juego, qué hace el backup periódico: **Nueva versión** crea un backup nuevo en cada intervalo; **Reemplaza** guarda solo el último backup periódico de cada vez que juegas (cada nuevo sustituye al anterior de la misma sesión). Los backups manuales y "al cerrar" nunca se reemplazan, y el anterior solo se borra después de que el nuevo salió bien.

### Herramientas
- **Guardar configuración:** guarda todo lo que cambiaste.
- **Diagnóstico:** informe con la versión, las fuentes del manifiesto, las carpetas usadas y el estado general. Tiene una opción para **ocultar datos personales** antes de copiar.
- **Autoprueba:** ejecuta una batería de pruebas (backup, restauración, integridad) en una carpeta temporal, sin tocar tus partidas. Sirve para ver si el programa funciona bien en este PC.
- **Abrir log / Abrir carpeta del programa:** abren el archivo de log y la carpeta del programa.
- **Copiar log (sin datos personales):** copia el log con tu nombre de usuario y rutas personales ocultos, para enviarlo al pedir ayuda.

### Actualización del programa
- **Nuevas versiones:** consulta las releases del proyecto en GitHub. Si hay una versión nueva, muestra las novedades, la descarga, **comprueba el tamaño, el hash y la firma digital del autor** y pregunta si quieres instalarla. Para instalar, el programa se cierra, cambia los archivos y se abre de nuevo. Tus backups, ajustes y juegos personalizados se conservan.
  - Con el **.exe**, actualiza la carpeta entera. Con el **código Python**, reemplaza los archivos del programa.
  - Si algo falla en el cambio, el programa vuelve a la versión anterior.
  - No funciona si el programa está en una carpeta sin permiso de escritura (p. ej. `Program Files`) ni en una copia de desarrollo con Git.

### Idioma
- **Idioma de la interfaz:** Português (Brasil, por defecto), English o Español. El cambio se aplica al reiniciar el programa. El nombre del programa y la palabra "backup" no se traducen.


[⬆ Volver al índice](#sumario)

---

<a id="es-8"></a>

## 8. Barra superior y barra de estado

- **Pestañas** arriba: Modo de backup, Modo de restauración, Juegos personalizados y Configuración.
- **Ver en Git** (esquina superior derecha): abre la página del proyecto en GitHub.
- **Barra de estado** (abajo): a la izquierda, lo que está haciendo el programa; a la derecha, **Versión** y **Hecho por**.


[⬆ Volver al índice](#sumario)

---

<a id="es-9"></a>

## 9. Qué puede y qué no puede hacer el programa

### Puede
- Localizar partidas de miles de juegos conocidos (la lista de Ludusavi/PCGamingWiki, que cubre muchas tiendas y plataformas) y buscar partidas de juegos fuera de la lista.
- Hacer backups con fecha y hora, sin sobrescribir los antiguos, con comprobación de la copia y sello de integridad.
- Restaurar en la ubicación original o en otra (juego reinstalado en otra carpeta/disco, otra cuenta de Steam/Ubisoft).
- Hacer backup automático cuando el juego se cierra o cada cierto tiempo mientras juegas.
- Guardar los backups en otro disco o en una carpeta sincronizada (como OneDrive).
- Funcionar **sin internet** (la lista de juegos viene incorporada; descargar una más reciente es opcional).
- Registrar juegos, carpetas, archivos y claves del registro que tú indiques.
- Actualizarse solo (con tu confirmación), con verificación de firma.

### No puede
- **Garantizar que se encuentre todo juego.** Si el juego no está en la lista y el escaneo no lo encuentra, regístralo en **Juegos personalizados**.
- **Sincronizar partidas en la nube** ni entre ordenadores. El programa copia a una carpeta; si esa carpeta la sincroniza otro servicio (OneDrive, por ejemplo), es ese servicio el que sincroniza.
- **Hacer backup del juego en sí** (instalación, mods grandes, capturas). Solo de las partidas y de los archivos que indiques.
- **Editar, convertir o reparar partidas.** Solo copia y restaura.
- **Restaurar partidas de una versión incompatible del juego.** Si el juego cambió el formato de sus partidas, la restauración puede no funcionar.
- **Hacer backup por ti con el juego abierto sin configurar.** El backup automático solo funciona para juegos marcados con **Vigilar juego**.
- **Funcionar en Linux o macOS.** Es un programa para Windows.
- **Sustituir un backup completo del PC.** Protege las partidas, no el resto del sistema.
- **Restaurar en carpetas del sistema o lugares protegidos.** Por seguridad, algunos destinos están bloqueados.


[⬆ Volver al índice](#sumario)

---

<a id="es-10"></a>

## 10. Dónde están los archivos

Todo queda **junto al programa**, salvo la caché del manifiesto:

| Archivo / carpeta | Qué es |
|---|---|
| `Meus Saves\` | Tus backups (si no elegiste otra carpeta). |
| `configuracoes.json` | Tus ajustes. |
| `jogos_personalizados.json` | Tus juegos personalizados. |
| `savefinder.log` | Registro de eventos y errores. |
| `%LOCALAPPDATA%\savefinder\` | Caché de la lista de juegos descargada y archivos temporales de actualización. |

En la versión instalada, la carpeta del programa es `%LOCALAPPDATA%\Programs\AcheMeuSave` (o la que elegiste) y los backups están en la carpeta elegida en el instalador (por defecto: `Escritorio\Meus Saves`). El archivo `instalacao.json`, creado por el instalador, guarda lo que se instaló, para la desinstalación.

Para **llevarlo todo a otro PC**, copia la carpeta del programa (con `configuracoes.json` y `jogos_personalizados.json`) y tu carpeta de backups. Para llevar solo los juegos personalizados, usa **Exportar juegos...**.


[⬆ Volver al índice](#sumario)

---

<a id="es-11"></a>

## 11. Seguridad y privacidad

- El programa funciona **en local** y no envía tus datos a ninguna parte. Solo usa internet para descargar la lista de juegos y comprobar actualizaciones.
- Las actualizaciones solo se instalan si vienen del GitHub de este proyecto por HTTPS, con el tamaño y el hash correctos y la **firma digital del autor**.
- La restauración valida las rutas, bloquea destinos peligrosos y avisa cuando un backup contiene ejecutables.
- Los informes y logs tienen una opción para **ocultar datos personales** antes de copiar.
- Más detalles en [SEGURANCA.md](SEGURANCA.md) (en portugués).


[⬆ Volver al índice](#sumario)

---

<a id="es-12"></a>

## 12. Problemas comunes

| Problema | Qué hacer |
|---|---|
| Windows bloquea el programa | Consulta la sección 2. Haz clic en **Más información** y **Ejecutar de todas formas**. |
| No se encontró la partida del juego | Rellena **Carpeta del juego:**, prueba los otros **Métodos**, usa **Búsqueda profunda** o regístralo en **Juegos personalizados**. |
| Solo aparecen "Suposición" | El programa no está seguro. Abre la carpeta, revisa el contenido y solo entonces haz el backup. |
| "Vigilar juego" pide la carpeta | Rellena **Carpeta del juego:** con la carpeta de instalación e inténtalo de nuevo. |
| El backup automático no se ejecuta | Activa **Backup automático...** en Configuración, marca el juego con **Vigilar juego** y, si quieres que funcione con la ventana cerrada, activa **Seguir ejecutándose en la bandeja de Windows**. |
| Restauración rechazada | Lee el mensaje. Puede ser integridad (archivo alterado), un destino bloqueado o el juego aún abierto. |
| "Nuevas versiones" no actualiza | Comprueba la conexión, el permiso de escritura de la carpeta y si la release de GitHub tiene el paquete y la firma. |
| Error desconocido | Usa **Diagnóstico** y **Copiar log (sin datos personales)** y abre un *issue* en la página del proyecto. |


[⬆ Volver al índice](#sumario)

---

<a id="es-13"></a>

## 13. Desinstalar

### Si usaste el instalador
1. Abre **Configuración de Windows > Aplicaciones > Aplicaciones instaladas**, busca **Ache meu Save** y haz clic en **Desinstalar**.
2. Si el programa está abierto, pide que lo cierres (también desde la bandeja, junto al reloj).
3. Pregunta si quieres **conservar los backups y la configuración**. La respuesta recomendada es **Sí**: se quedan guardados y se vuelven a usar si lo instalas de nuevo. Si respondes **No**, pide una confirmación y solo entonces borra, y únicamente las carpetas de backup que creó el propio programa.

La desinstalación quita los archivos del programa, los accesos directos, la entrada en Aplicaciones instaladas y el inicio con Windows.

### Si usas la versión portátil (.zip)
1. En **Configuración**, desmarca **Iniciar con Windows** y haz clic en **Guardar configuración** (así se quita la entrada de inicio).
2. Cierra el programa (también desde la bandeja).
3. Borra la carpeta del programa. **Copia antes la carpeta `Meus Saves`** si quieres conservar tus backups.
4. Opcional: borra `%LOCALAPPDATA%\savefinder`.

[⬆ Volver al índice](#sumario)
