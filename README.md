# Druzzo — subir o site na Hostinger (Docker Swarm + Portainer + Traefik)

Site estático do druzzo.com.br, empacotado para subir como stack no Swarm.

## O que tem nesta pasta

- `index.html` — o site completo (arquivo único, versão atual da prévia).
- `Dockerfile` — imagem Nginx servindo o `index.html`.
- `nginx.conf` — configuração do Nginx (gzip, cabeçalhos de segurança, sem cache do HTML).
- `docker-stack.yml` — a stack completa para colar no Portainer.

## Pré-requisitos

- VPS na Hostinger com Docker Swarm ativo e Portainer.
- Traefik já configurado, na rede Docker externa (o padrão aqui é `traefik`) e com um certresolver Let's Encrypt (o padrão aqui é `letsencrypt`). Se os nomes forem outros, ajuste no `docker-stack.yml` (está marcado no topo do arquivo).
- DNS: registros `A` de `druzzo.com.br` e `www.druzzo.com.br` apontando para o IP público do VPS. Sem isso o Let's Encrypt não emite o certificado e o domínio continua com erro de certificado.
- Uma conta no Docker Hub (ou GHCR) para hospedar a imagem, porque o Swarm não faz build: a imagem precisa ser enviada para um registry antes do deploy.

## Passo 1 — build e push da imagem

Na pasta, com o Docker logado (`docker login`):

```bash
docker build -t SEU_USUARIO/druzzo-site:latest .
docker push SEU_USUARIO/druzzo-site:latest
```

Troque `SEU_USUARIO` pelo seu usuário do Docker Hub — e use o mesmo nome no `image:` do `docker-stack.yml`.

## Passo 2 — subir a stack no Portainer

1. No Portainer, vá em **Stacks → Add stack**, nome: `druzzo`.
2. Cole o conteúdo de `docker-stack.yml` (ou selecione "Upload" e envie o arquivo).
3. Clique em **Deploy the stack**.
4. Aguarde o serviço `druzzo_druzzo-site` ficar com 1/1 réplicas. O Traefik emite o certificado automaticamente quando o DNS já estiver apontando.

## Passo 3 — conferir

- Abra `https://druzzo.com.br` e `https://www.druzzo.com.br`.
- Se aparecer erro de certificado, confira o DNS (os dois registros `A`) e o nome do certresolver no Traefik.

## Atualizar o site depois

1. Substitua o `index.html` por uma nova exportação do site.
2. Rebuild com uma nova tag e push:
   ```bash
   docker build -t SEU_USUARIO/druzzo-site:v2 .
   docker push SEU_USUARIO/druzzo-site:v2
   ```
3. No Portainer, edite a stack trocando a tag da imagem e clique em **Update the stack** (ou, via CLI no manager: `docker service update --image SEU_USUARIO/druzzo-site:v2 druzzo_druzzo-site`).

## Solução de problemas

- **Stack sobe mas o site não abre**: veja se o serviço está na mesma rede do Traefik (`docker service ps druzzo_druzzo-site` e os logs do Traefik).
- **404 do Traefik**: geralmente é a regra `Host(...)` ou a rede — confira o domínio e o nome da rede no `docker-stack.yml`.
- **Certificado não emitido**: DNS ainda não propagou ou o certresolver está com outro nome. Confira os logs do Traefik.
