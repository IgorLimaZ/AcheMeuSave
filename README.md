<p align="center"><img src="docs/img/icone.png" width="96" alt=""></p>

# Ache meu Save

Encontra, faz backup e restaura os **saves dos seus jogos** no Windows.

> Nome provisório. Programa gratuito e de código aberto (licença MIT).

## O que faz

- **Localiza os saves** de milhares de jogos usando o manifesto do [Ludusavi](https://github.com/mtkennerly/ludusavi-manifest), com varredura do PC como alternativa para jogos que não estão na lista.
- **Faz backup** com conferência da cópia e selo de integridade, e **restaura** (no local original ou em outra pasta, se o jogo foi reinstalado em outro lugar).
- **Vigia jogos**: faz o backup automático quando o jogo fecha, ou periodicamente enquanto ele está aberto.
- **Jogos personalizados**: cadastre pastas, arquivos ou chaves do registro que não estejam na lista, e exporte ou importe esse cadastro para usar em outro PC.
- **Mostra a loja** de cada save (Steam, Epic, GOG, Xbox...) e avisa quando o save mudou depois do último backup.
- **Agrupa os jogos com vários caminhos** numa linha só, com caixinhas para escolher exatamente o que vai no backup.
- Pode ficar na **bandeja do Windows** e iniciar junto com o Windows.
- **Idiomas:** português (Brasil), English e Español.
- **Funciona sem internet:** o programa traz uma cópia do manifesto embutida.

## Como usar

1. Baixe o **`AcheMeuSave-Setup-X.Y.Z.exe`** na página de [Releases](../../releases) e instale (não pede administrador). Se preferir a versão portátil, baixe o `AcheMeuSave-X.Y.Z.zip`, extraia e abra o `AcheMeuSave.exe`.
2. Abra o **Ache meu Save** pelo Menu Iniciar.
3. Em **Modo de backup**, digite o nome do jogo (ou o AppID da Steam) e clique em **Procurar este jogo**, ou em **Verificar todos os jogos do PC**.
4. Selecione o resultado e clique em **Fazer backup**. Para voltar o save, use o **Modo de restauração**.

Os backups ficam na pasta `Meus Saves`, ao lado do programa (pode ser trocada em Configurações).

### Rodar pelo código-fonte

Precisa do Python 3.10+:

```
pip install -r requirements.txt
python savefinder_gui.pyw
```

## Guia completo

Instalação, explicação de cada botão e opção, e o que o programa pode e não pode fazer: veja o [GUIA.md](GUIA.md) (Português, English e Español).

## Novidades

O que mudou em cada versão: veja o [CHANGELOG.md](CHANGELOG.md).

## O aviso do Windows

Como o programa não tem certificado de assinatura de código (é pago), o Windows SmartScreen pode avisar "editor desconhecido" no primeiro uso. Veja em [SEGURANCA.md](SEGURANCA.md) como conferir que o download é o original e por que isso acontece.

## Atualizações

O botão **Novas versões** (em Configurações) verifica as releases deste repositório. A atualização só é instalada se a assinatura digital do autor conferir. Detalhes em [SEGURANCA.md](SEGURANCA.md).

## Privacidade

O programa roda localmente e não envia seus dados para lugar nenhum. Só acessa a internet para baixar o manifesto de jogos e verificar atualizações. Os relatórios e o log têm uma opção para ocultar dados pessoais antes de copiar.

## Créditos e licença

Código sob licença [MIT](LICENSE). Veja os agradecimentos e licenças de terceiros em [AVISOS.md](AVISOS.md), em especial o **Ludusavi** e a **PCGamingWiki**, de onde vêm os dados dos jogos.

Feito por [IgorLimaZ](https://github.com/IgorLimaZ).
