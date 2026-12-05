#!/bin/bash
doas docker compose --profile tunnel up -d --build
doas docker compose logs tunnel | grep trycloudflare.com