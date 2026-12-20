#!/usr/bin/env bash
set -euo pipefail
docker network create bridge-test
docker pull frappe/erpnext:v15 & pull=$!
docker run -d --name db --network bridge-test -e MARIADB_ROOT_PASSWORD=disposable -e MARIADB_DATABASE=wordpress mariadb:10.6
docker run -d --name cache --network bridge-test redis:7-alpine
docker run -d --name shop --network bridge-test -e WORDPRESS_DB_HOST=db -e WORDPRESS_DB_USER=root -e WORDPRESS_DB_PASSWORD=disposable -e WORDPRESS_DB_NAME=wordpress wordpress:php8.3-apache
for i in {1..40}; do docker exec db healthcheck.sh --connect --innodb_initialized && docker exec shop test -s wp-config.php && break; sleep 2; done
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=shop' -addext 'subjectAltName=DNS:shop' -keyout shop.key -out shop.crt 2>/dev/null
docker cp shop.key shop:/etc/ssl/private/ssl-cert-snakeoil.key
docker cp shop.crt shop:/etc/ssl/certs/ssl-cert-snakeoil.pem
docker exec shop bash -ec 'echo memory_limit=512M > /usr/local/etc/php/conf.d/sandbox.ini; a2enmod ssl rewrite; a2ensite default-ssl; apachectl -k graceful'
curl -fsSL https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar -o wp.phar
docker cp wp.phar shop:/tmp/wp
wp() { docker exec -u www-data -e HOME=/tmp shop php /tmp/wp "$@"; }
wp core install --url=https://shop --title=Sample --admin_user=demo --admin_email=demo@example.com --admin_password="$(openssl rand -hex 20)" --skip-email
wp rewrite structure '/%postname%/' --hard
wp plugin install woocommerce --activate
wp plugin get woocommerce --field=version
docker cp tests/sandbox/seed.php shop:/tmp/seed.php
wp eval-file /tmp/seed.php
wait "$pull"
docker run -d --name erp --network bridge-test -p 127.0.0.1:8000:8000 frappe/erpnext:v15 sleep infinity
docker exec erp test -s sites/assets/assets.json
git archive HEAD | docker exec -i -u root erp sh -c 'mkdir -p apps/commerce_bridge && tar -xf - -C apps/commerce_bridge'
docker cp shop.crt erp:/tmp/shop.crt
docker cp shop:/tmp/demo.json demo.json
docker cp demo.json erp:/tmp/demo.json
docker exec -u root erp bash -ec 'chown -R frappe apps/commerce_bridge sites logs /tmp/demo.json; chmod 600 /tmp/demo.json'
docker exec -e SSL_CERT_FILE=/tmp/shop.crt erp bash apps/commerce_bridge/tests/sandbox/bench.sh
docker cp erp:/tmp/report.json report.json
docker exec -d erp bench --site test.localhost serve --port 8000 --noreload
curl --retry 15 --retry-delay 2 --retry-connrefused --retry-all-errors -fsS http://test.localhost:8000/api/method/ping
