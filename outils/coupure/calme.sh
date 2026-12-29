#!/bin/bash
# calme.sh <charge max> <Mo libres min> <commande…> : attend que la machine soit assez libre, puis lance la commande
m=$1 r=$2; shift 2
until awk -v m=$m '{exit !($1<m)}' /proc/loadavg && [ $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) -gt $r ]; do sleep 5; done
echo "départ $(date +%T) charge $(cut -d' ' -f1 /proc/loadavg)"; exec "$@"
