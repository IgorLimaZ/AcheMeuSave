# Segurança do Ache meu Save

## Para quem usa

**Por que o Windows avisa "editor desconhecido" (SmartScreen)?**
O programa não tem certificado de assinatura de código (é pago). O aviso diz só que o arquivo ainda não é conhecido pela Microsoft, não que seja perigoso. Ele diminui conforme mais pessoas baixam a mesma versão.

**Como conferir que o download é o original**
1. Baixe só da página de *Releases* deste repositório.
2. Compare o SHA-256: `Get-FileHash .\AcheMeuSave-X.Y.Z.zip -Algorithm SHA256` (PowerShell) ou `certutil -hashfile AcheMeuSave-X.Y.Z.zip SHA256`. O valor tem de ser igual ao de `SHA256SUMS.txt` na release.
3. Origem do build (opcional): `gh attestation verify AcheMeuSave-X.Y.Z.zip --repo DONO/REPOSITORIO` confirma que o zip foi gerado pelo workflow deste repositório.
4. Opcional: envie o zip ao https://www.virustotal.com. Um ou dois "detectores" genéricos em programas feitos com PyInstaller são comuns (falso positivo). Se o seu antivírus bloquear, reporte como falso positivo ao fabricante.
5. O código-fonte completo está no repositório; dá para rodar com Python sem usar o .exe.

**Atualizações dentro do programa** só são instaladas se: vierem de github.com por HTTPS, tiverem tamanho e SHA-256 corretos **e** uma assinatura digital (Ed25519) do autor que confere com a chave pública embutida no programa. Quem invadir a conta do GitHub, mas não tiver a chave privada, não consegue empurrar uma atualização falsa nem reaproveitar uma versão antiga.

## Para o mantenedor (checklist)

- [ ] Conta do GitHub com **2FA/passkey**, e-mail de recuperação seguro.
- [ ] Proteger a branch `main` e as tags `v*` (Settings → Rules → Rulesets); nenhum colaborador desnecessário.
- [ ] Gerar as chaves com o `ferramentas_release.py` (ferramenta **local**, guardada no seu PC junto da chave, fora do repositório): `python ferramentas_release.py gerar-chaves`. Colar a **chave pública** em `CHAVE_PUBLICA_UPDATE` (savefinder.py). **Guardar `chave_privada.key` offline**, com cópia de backup (pendrive/gerenciador de senhas). Nunca no repositório (já está no `.gitignore`).
- [ ] Fixar as *actions* do `release.yml` pelo SHA do commit em vez de `@v4`.
- [ ] Release de cada versão: `git tag vX.Y.Z && git push --tags` → o workflow cria um **rascunho** com o zip do .exe, o zip do fonte (`...-fonte.zip`) e `SHA256SUMS.txt` → baixe os zips, rode `python ferramentas_release.py assinar ARQUIVO.zip` para cada um → envie os `.sig` ao rascunho → só então **publique**.
- [ ] `APP_VERSION` no código deve ser igual à tag.
- [ ] Antes do primeiro lançamento, teste o ciclo completo de atualização com uma release de teste (ex.: v1.0.1).
- [ ] Falso positivo? Envie o arquivo em https://www.microsoft.com/wdsi/filesubmission (Microsoft) e aos fabricantes que detectarem.

**Se perder a chave privada:** não há como assinar novas versões; é preciso gerar outra chave e distribuir um .exe novo manualmente (os usuários baixam do site). **Se ela vazar:** o mesmo, e avise os usuários.

**Limite honesto:** sem certificado pago, o SmartScreen continua avisando no primeiro download. O que se ganha é verificabilidade (hash, assinatura, atestado de origem, código aberto), não o selo da Microsoft.
