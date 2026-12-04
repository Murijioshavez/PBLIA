# syntax=docker/dockerfile:1
FROM composer:2 AS composer-runtime
FROM node:22-bookworm-slim AS node-runtime

FROM php:8.5-apache AS php-runtime
WORKDIR /var/www/html

COPY --from=composer-runtime /usr/bin/composer /usr/local/bin/composer
RUN a2enmod rewrite \
    && sed -i 's@DocumentRoot /var/www/html@DocumentRoot /var/www/html/public@' /etc/apache2/sites-available/000-default.conf \
    && printf '<Directory /var/www/html/public>\n    AllowOverride All\n</Directory>\n' > /etc/apache2/conf-available/laravel.conf \
    && a2enconf laravel \
    && printf 'upload_max_filesize=15M\npost_max_size=20M\n' > /usr/local/etc/php/conf.d/laravel-uploads.ini

FROM php-runtime AS build
ENV COMPOSER_ALLOW_SUPERUSER=1
COPY --from=node-runtime /usr/local/bin/node /usr/local/bin/node
COPY --from=node-runtime /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && apt-get update \
    && apt-get install -y --no-install-recommends unzip \
    && rm -rf /var/lib/apt/lists/*

COPY composer.json composer.lock package.json package-lock.json .npmrc ./
RUN composer install --no-dev --no-scripts --no-autoloader --prefer-dist --no-interaction --no-progress \
    && npm ci --include=dev --no-audit --no-fund

COPY . .
RUN mkdir -p bootstrap/cache storage/framework/views \
    && composer dump-autoload --no-dev --optimize --no-interaction \
    && composer check-platform-reqs --no-dev \
    && npm run build

FROM php-runtime AS app
COPY --from=build /var/www/html/vendor ./vendor
COPY --from=build /var/www/html/public/build ./public/build
COPY app ./app
COPY bootstrap ./bootstrap
COPY config ./config
COPY database ./database
COPY public ./public
COPY resources/views ./resources/views
COPY routes ./routes
COPY artisan composer.json composer.lock ./
COPY --chmod=755 docker-entrypoint.sh /usr/local/bin/laravel-entrypoint
RUN mkdir -p bootstrap/cache storage/app/private storage/app/public storage/logs \
       storage/framework/cache/data storage/framework/sessions storage/framework/views \
    && chown -R www-data:www-data bootstrap/cache storage \
    && ln -s storage/app/.env .env

ENTRYPOINT ["laravel-entrypoint"]
CMD ["apache2-foreground"]
