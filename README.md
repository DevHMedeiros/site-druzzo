# Druzzo — subir o site na Hostinger (Docker Swarm + Portainer + Traefik)

Site estático do druzzo.com.br, empacotado para subir como stack no Swarm.

## O que tem nesta pasta

- `index.html` — o site completo (arquivo único, versão atual da prévia).
- `Dockerfile` — imagem Nginx servindo o `index.html`.
- `nginx.conf` — configuração do Nginx (gzip, cabeçalhos de segurança, sem cache do HTML).
- `docker-stack.yml` — a stack completa (v1, sem redirect HTTP → HTTPS).
- `docker-stack-v2.yml` — a stack a usar: igual à v1, com redirect HTTP → HTTPS. Versão final, verificada em 2026-12-11 contra o Traefik em execução (rede `network_public`, certresolver `letsencryptresolver`, TLS explícito).
- `.github/workflows/docker-publish.yml` — build e push automáticos da imagem para o GHCR a cada push na `main`.

## Pré-requisitos

- VPS na Hostinger com Docker Swarm ativo e Portainer.
- Traefik já configurado, na rede Docker externa `network_public`, e com um certresolver Let's Encrypt (o nome é `letsencryptresolver`). Se os nomes forem outros, ajuste no `docker-stack-v2.yml` (está marcado no topo do arquivo).
- DNS: registros `A` de `druzzo.com.br` e `www.druzzo.com.br` apontando para o IP público do VPS. Sem isso o Let's Encrypt não emite o certificado e o domínio continua com erro de certificado.
- A imagem `ghcr.io/devhmedeiros/site-druzzo:latest` já está publicada no GHCR. O build automático pelo GitHub Actions a cada push na `main` passa a funcionar após subir o workflow pela web (ver Passo 1). O Swarm não faz build: a imagem precisa existir no registry antes do deploy.

## Passo 1 — build e push da imagem (automático)

Depois de subir o workflow pela web (nota abaixo), a cada push na branch `main` o GitHub Actions builda a imagem e publica em `ghcr.io/devhmedeiros/site-druzzo:latest` (acompanhe na aba **Actions** do repositório). Não precisa buildar na mão.

> O arquivo do workflow (`.github/workflows/docker-publish.yml`) precisa ser subido pela interface web do GitHub (Add file → Upload files), porque a integração do GitHub não tem permissão para criar arquivos de workflow pela API. Depois disso, o build automático passa a funcionar.

Alternativa manual, se preferir (com o Docker logado no GHCR — `echo $TOKEN | docker login ghcr.io -u DevHMedeiros --password-stdin`):

```bash
docker build -t ghcr.io/devhmedeiros/site-druzzo:latest .
docker push ghcr.io/devhmedeiros/site-druzzo:latest
```

Como o repositório é privado, a imagem no GHCR também é privada: no Portainer, cadastre o registry `ghcr.io` em **Registries** (usuário `DevHMedeiros` + um token com permissão `read:packages`), ou deixe o pacote público nas configurações dele no GitHub.

## Passo 2 — subir a stack no Portainer

1. No Portainer, vá em **Stacks → Add stack**, nome: `druzzo`.
2. Cole o conteúdo de `docker-stack-v2.yml` (ou selecione "Upload" e envie o arquivo).
3. Clique em **Deploy the stack**.
4. Aguarde o serviço `druzzo_druzzo-site` ficar com 1/1 réplicas. O Traefik emite o certificado automaticamente quando o DNS já estiver apontando.

## Passo 3 — conferir

- Abra `https://druzzo.com.br` e `https://www.druzzo.com.br`.
- Se aparecer erro de certificado, confira o DNS (os dois registros `A`) e o nome do certresolver no Traefik.

## Atualizar o site depois

1. Substitua o `index.html` por uma nova exportação do site e suba para o GitHub (`git add -A && git commit -m "..." && git push`).
2. No manager1: `git pull`, `docker build -t ghcr.io/devhmedeiros/site-druzzo:latest .` e `docker push ghcr.io/devhmedeiros/site-druzzo:latest` (build manual; o Actions não está ativo).
3. No Portainer, em **Stacks → druzzo → Update the stack** (ou, via CLI no manager: `docker service update --image ghcr.io/devhmedeiros/site-druzzo:latest druzzo_druzzo-site`), para os nós baixarem a imagem nova. Se o serviço estiver com a tag `latest`, pode forçar a atualização com `docker service update --force druzzo_druzzo-site`.

## Solução de problemas

- **Stack sobe mas o site não abre**: veja se o serviço está na mesma rede do Traefik (`docker service ps druzzo_druzzo-site` e os logs do Traefik).
- **404 do Traefik**: geralmente é a regra `Host(...)` ou a rede — confira o domínio e o nome da rede no `docker-stack-v2.yml`.
- **Certificado não emitido**: DNS ainda não propagou ou o certresolver está com outro nome. Confira os logs do Traefik.
- **Imagem não encontrada / acesso negado ao baixar**: confira se o run do Actions terminou e se o Portainer tem o registry `ghcr.io` cadastrado (a imagem é privada enquanto o repositório for privado).

## Formulário de demonstração (backend de e-mail)

O formulário do site envia os pedidos para `POST /api/contato`, atendido pelo
serviço `druzzo-form` (pasta `form-backend/`), que manda o e-mail pelo
Poste.io (`mail.druzzo.com.br`) para a caixa `atendimento@druzzo.com.br`,
com Reply-To para o e-mail do cliente.

Para subir (uma vez):

1. Crie a caixa `atendimento@druzzo.com.br` no painel do Poste.io.
2. No manager1, build e push da imagem:
   `docker build -t ghcr.io/devhmedeiros/druzzo-form:latest ./form-backend`
   `docker push ghcr.io/devhmedeiros/druzzo-form:latest`
3. No Portainer, crie a stack `druzzo-form` colando o `docker-stack-form.yml`
   e troque `TROQUE_PELA_SENHA_DA_CAIXA` pela senha real da caixa.
4. Confira: `curl https://druzzo.com.br/api/contato` deve responder JSON
   (404/405 é esperado em GET; o formulário usa POST).

Se o serviço não conseguir falar com o Poste.io pelo nome interno
`mailserver`, troque a variável `SMTP_HOST` para `mail.druzzo.com.br`
na stack e atualize — não precisa rebuildar a imagem.

Ordem importa: suba o `druzzo-form` antes de publicar a versão do site
com o formulário novo, senão o formulário mostra erro até o backend subir.
