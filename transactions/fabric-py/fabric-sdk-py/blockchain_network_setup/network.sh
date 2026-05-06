#!/bin/bash

export HLF_VERSION=1.4.6
COMPOSE_FILE="../test/fixtures/docker-compose-2orgs-4peers-tls-cli.yaml"
FIXTURES_PATH="../test/fixtures"

function networkUp() {
  pushd "$FIXTURES_PATH" > /dev/null
  docker compose -f docker-compose-2orgs-4peers-tls-cli.yaml up -d
  popd > /dev/null
}

function networkDown() {
  pushd "$FIXTURES_PATH" > /dev/null
  docker compose -f docker-compose-2orgs-4peers-tls-cli.yaml down --volumes --remove-orphans
  popd > /dev/null
}

if [ "$1" == "up" ]; then
  networkUp
elif [ "$1" == "down" ]; then
  networkDown
else
  echo "Usage: ./network.sh up|down"
  exit 1
fi
