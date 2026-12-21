#!/bin/sh
set -eu
cd "$(dirname "$0")/../examples"

status=0
../run example prove >/dev/null 2>&1 || status=$?
test "$status" -eq 2

delays=$(../run delays.rt < arrivals.jsonl)
test "$delays" = '{"route":"A","direction":"east","delay_s":60,"source":"actual","previous_s":null,"mean_s":60.0}
{"route":"B","direction":"west","delay_s":25,"source":"actual","previous_s":null,"mean_s":25.0}
{"route":"A","direction":"east","delay_s":180,"source":"estimate","previous_s":60,"mean_s":120.0}
{"route":"A","direction":"west","delay_s":0,"source":"actual","previous_s":null,"mean_s":0.0}
{"route":"B","direction":"west","delay_s":55,"source":"estimate","previous_s":25,"mean_s":40.0}
{"route":"A","direction":"east","delay_s":120,"source":"actual","previous_s":180,"mean_s":120.0}'
echo "ok grouped arrival delays across three JSON Lines batches"

stations=$(../run stations.rt)
test "$stations" = '{"id":1,"temp":14,"mean_5m":14.0,"city":"Lima"}
{"id":2,"temp":8,"mean_5m":8.0,"city":"Oslo"}
{"id":1,"temp":18,"mean_5m":16.0,"city":"Lima"}
{"id":2,"temp":10,"mean_5m":10.0,"city":"Oslo"}'
echo "ok five-minute windows and named station joins across CSV and JSON Lines"

summary=$(../run)
printf '%s\n' "$summary"
test "$summary" = "$(printf 'city  min  max  mean\nBern   14   16    15\nLima   19   22  20.5\nOslo    8   12    10')"

csv=$(../run summarize.rt < data.csv)
printf '%s\n' "$csv"
test "$csv" = "$(printf 'group,count,sum,mean\n"a,b",2,12,6\nc,2,5,2.5')"

balances=$(../run balances.rt)
printf '%s\n' "$balances"
test "$balances" = "$(printf 'Ada owes 750 cents\nBen owes 100 cents')"

sales=$(../run sales.rt)
printf '%s\n' "$sales"
test "$sales" = "$(printf 'Unmatched: 5\nRegion Unknown: 11\nRegion West: 30')"

report=$(../run reconcile.rt < invoices.txt)
printf '%s\n' "$report"
test "$report" = "$(printf 'open 7 1500\npaid 42 2200\norphan 99')"

# Two February readings land in different blocks, one after offset normalization.
monthly=$(awk 'BEGIN {
    print "time,litres,hours"
    print "2024-03-01T00:58:00+01:00,25,2"
    for (i=0; i<1023; i++) print "2024-03-01T00:03:00Z,9,1"
    print "2024-02-29T23:59:00Z,10,1"
    print "2024-03-01T00:03:00Z,60,3"
    print "2024-01-01T00:00:00Z,9999999999999999,1000000000000000"
}' | ../run monthly.rt)
test "$monthly" = "$(printf 'month,litres\n2024-02,35\n2024-03,60')"
echo 'ok monthly UTC report across CSV blocks'

errors=$(mktemp)
trap 'rm -f "$errors"' EXIT
check_failure() {
    status=0
    output=$(printf '%b' "$1" | ../run "$3" 2>"$errors") || status=$?
    test "$status" -eq 1
    test -z "$output"
    grep -F "$2" "$errors"
}
check_failure 'invoice 3 8\r\n\npaid 3 extra\n' 'line 3: expected invoice ID CENTS or paid ID' reconcile.rt
check_failure 'invoice 1 5\ninvoice 2 9223372036854775807\ninvoice 2 1' 'invoice 2: total outside i64 range' reconcile.rt
check_failure 'group,value\na,4\nb,x\n' 'expected an integer' summarize.rt
check_failure 'time,litres,hours\n2024-01-01T00:00:00Z,1,0\n' 'hours must be positive' monthly.rt
# Each block fits in i64, but their combined volume does not.
overflow=$(awk 'BEGIN {
    print "time,litres,hours"
    print "2024-01-01T00:00:00Z,9223372036854775807,1"
    for (i=0; i<1023; i++) print "2024-01-01T00:00:00Z,0,1"
    print "2024-01-01T00:00:00Z,10,1"
}')
check_failure "$overflow" 'monthly total outside i64 range' monthly.rt
check_failure 'unknown' 'expected an Arrow IPC or Parquet file' convert.rt
check_failure 'PAR1' 'Parquet input' convert.rt
check_failure 'ARROW1' 'Arrow input' convert.rt
