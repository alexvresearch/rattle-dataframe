#!/bin/sh
set -eu
cd "$(dirname "$0")/../examples"
mkdir -p ../.work
data=$(mktemp -d ../.work/fieldwork-test.XXXXXX)
trap 'rm -f "$data/penguins.csv" "$data/taxi_zone_lookup.csv" "$data/errors"; rmdir "$data"' EXIT

cat > "$data/penguins.csv" <<'CSV'
body_mass_g,island,species
NA,"North, East",A
0,West,B
100,West,B
,West,B
CSV
out=$(../run --data "$data" fieldwork/penguins.rt)
test "$out" = '{"species":"A","island":"North, East","birds":1,"weighed":0,"min_g":null,"mean_g":null,"max_g":null}
{"species":"B","island":"West","birds":3,"weighed":2,"min_g":0,"mean_g":50.0,"max_g":100}'
echo "ok grouped weights preserve zero, null and quoted names"

reject() {
    status=0
    output=$(../run --data "$data" "fieldwork/$1.rt" 2>"$data/errors") || status=$?
    test "$status" -eq 1
    test -z "$output"
    grep -F "$2" "$data/errors"
}
printf 'oops,West,B\n' >> "$data/penguins.csv"
reject penguins 'invalid body_mass_g at record 6'
printf 'LocationID,Borough\n3,South\n3,South\n' > "$data/taxi_zone_lookup.csv"
reject trips 'duplicate LocationID: 3'
