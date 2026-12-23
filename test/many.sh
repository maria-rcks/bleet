#!/bin/bash
# usage: test/many.sh "machine machine"   from a machine of the fleet, with room on those named
# many quick jobs on the same machine and on a near one: every line of every one has to arrive
cd "$(mktemp -d)"; echo x > f
one() { local o; o=$(bleet run --quiet --cores 1 --memory 512m --on $2 -- "seq 1 $3; exit 6" 2>./err-$1-$2); local rc=$?; [ $rc = 6 ] && [ "$(echo "$o" | wc -l)" = $3 ] && echo ok || echo "BAD rc $rc lines $(echo "$o" | wc -l) $(head -c 200 ./err-$1-$2)"; }
s=$(date +%s%N); for r in $(seq 1 12); do for t in $1; do for n in 1 5 3000; do one $r-$n $t $n & done; done; wait; done | sort | uniq -c; echo "$(( ($(date +%s%N)-s)/1000000 )) ms"
