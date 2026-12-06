# Avisos e créditos de terceiros

O **Ache meu Save** só existe graças ao trabalho de outras pessoas e projetos. Obrigado a todos.
O código do Ache meu Save é licenciado sob a **MIT** (arquivo `LICENSE`). Os componentes abaixo
continuam com as licenças e os direitos de seus autores.

## Dados dos jogos

### Ludusavi Manifest — Matthew T. Kennerly (mtkennerly)
- Lista de jogos e caminhos de saves usada pelo programa (baixada e também embutida como `manifesto_embutido.json`).
- Projeto: https://github.com/mtkennerly/ludusavi-manifest — licença **MIT**.
- Ideia e formato inspirados no **Ludusavi** (https://github.com/mtkennerly/ludusavi, licença MIT).

### PCGamingWiki e colaboradores
- O manifesto do Ludusavi é compilado a partir dos dados da **PCGamingWiki** (https://www.pcgamingwiki.com), mantidos por sua comunidade de editores.
- Os termos de uso do conteúdo da PCGamingWiki estão em https://www.pcgamingwiki.com/wiki/PCGamingWiki:Copyrights e valem para esses dados.
  Se algum dia o Ache meu Save for distribuído de forma comercial, confira esses termos antes.
- Faltou um jogo ou um caminho está errado? Corrija na PCGamingWiki: https://www.pcgamingwiki.com — a correção chega a todos os programas que usam o manifesto.

### Steam
- A busca por nome usa informações públicas do catálogo da Steam. Steam é marca da Valve Corporation. Este projeto não é afiliado à Valve.

## Bibliotecas usadas pelo programa

| Componente | Autor / projeto | Licença |
|---|---|---|
| CustomTkinter | Tom Schimansky | MIT |
| PyYAML | Kirill Simonov e colaboradores | MIT |
| pystray | Moses Palmér | LGPL-3.0 |
| Pillow | Jeffrey A. Clark (Alex) e colaboradores (fork do PIL, de Fredrik Lundh) | MIT-CMU (HPND) |
| psutil | Giampaolo Rodola' e colaboradores | BSD-3-Clause |
| Python, tkinter e Tcl/Tk | Python Software Foundation; Tcl Core Team | PSF; licença estilo BSD |

### Ferramenta de empacotamento
- **PyInstaller** (https://pyinstaller.org) gera o `.exe`. Licença GPL-2.0 com exceção para o programa empacotado (o código do Ache meu Save não é afetado).

### Observação sobre a pystray (LGPL-3.0)
A pystray é uma biblioteca livre sob a LGPL-3.0 e vem dentro do pacote do programa. Você pode obtê-la e substituí-la:
o código-fonte está em https://github.com/moses-palmer/pystray, e o código-fonte do Ache meu Save, que permite rodar com outra versão dela, está neste repositório.

## Marcas
Windows e OneDrive são marcas da Microsoft; Steam é marca da Valve; GitHub é marca da GitHub, Inc. Os nomes de jogos e lojas citados
pertencem a seus respectivos donos. Este projeto é independente e não tem vínculo com nenhum deles.

## Reportar erro nos créditos
Esqueci alguém ou algo está incorreto? Abra uma *issue* neste repositório e eu corrijo.
