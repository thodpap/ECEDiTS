#!/bin/bash
if [ "$1" == "up" ]; then
  docker compose up -d --build
elif [ "$1" == "down" ]; then
  docker compose down
else
  echo "Usage: $0 up|down"
  exit 1
fi
