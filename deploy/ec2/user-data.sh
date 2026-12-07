#!/bin/bash
# EC2 "user data" for the CampusEvent web servers (Ubuntu 24.04 LTS). Level 4.
#
# Runs ONCE, as root, at the first boot of an instance. Edit the four values below, then paste
# the whole file into  Launch instance -> Advanced details -> User data  for BOTH web servers,
# so that web-1 and web-2 are identical. (User data is not re-run when you edit it later:
# change it and you must launch a new instance.)
#
# No SSH key and no open port 22 are needed. Use SSM Session Manager to log in.
# Boot log for debugging: /var/log/cloud-init-output.log

GROUP_NAME="kelompok-x"                                  # e.g. kelompok-a
API_BASE="https://api.contoh.my.id"                      # your https://api.<domain>  (no trailing slash)
COGNITO_CLIENT_ID=""                                     # app client ID from Level 2
REPO_URL="https://github.com/tif1344/2026-tugas2-serverless-campus-events.git"  # or your own public fork

set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive

apt-get update -y
apt-get install -y nginx git

git clone --depth 1 "$REPO_URL" /opt/ce-src
mkdir -p /var/www/ce
cp -r /opt/ce-src/app/frontend/. /var/www/ce/

# Fill in this group's public settings (nothing here is secret).
sed -i \
  -e "s|GROUP_NAME: \".*\"|GROUP_NAME: \"${GROUP_NAME}\"|" \
  -e "s|API_BASE: \".*\"|API_BASE: \"${API_BASE}\"|" \
  -e "s|COGNITO_CLIENT_ID: \".*\"|COGNITO_CLIENT_ID: \"${COGNITO_CLIENT_ID}\"|" \
  /var/www/ce/config.js

cp /opt/ce-src/deploy/nginx/ce.conf /etc/nginx/sites-available/ce
ln -sf /etc/nginx/sites-available/ce /etc/nginx/sites-enabled/ce
rm -f /etc/nginx/sites-enabled/default

nginx -t
systemctl enable --now nginx
systemctl reload nginx
