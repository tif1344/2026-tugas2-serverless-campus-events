#!/usr/bin/env bash
# Zip the Lambda code into build/ce-lambdas.zip. ONE zip serves all five functions;
# each function only differs in its handler setting:
#   ce-<kelompok>-events    lambdas.events.handler
#   ce-<kelompok>-register  lambdas.register.handler
#   ce-<kelompok>-status    lambdas.status.handler
#   ce-<kelompok>-notifier  lambdas.notifier.handler
#   ce-<kelompok>-reminder  lambdas.reminder.handler
# boto3 is already part of the Lambda Python runtime, so nothing else is bundled.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
rm -f build/ce-lambdas.zip
(cd app && zip -rq ../build/ce-lambdas.zip lambdas -x '*__pycache__*' '*.pyc')
echo "Wrote build/ce-lambdas.zip ($(wc -c < build/ce-lambdas.zip | tr -d ' ') bytes)"
echo "Upload it in the Lambda console: Code -> Upload from -> .zip file."
