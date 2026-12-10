# Druzzo — imagem do site estático (druzzo.com.br)
# Build: docker build -t SEU_USUARIO/druzzo-site:latest .
# O index.html é a exportação atual do site (arquivo único, autocontido).
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html /usr/share/nginx/html/index.html

EXPOSE 80
