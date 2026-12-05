#!/usr/bin/env bash
# Sweep genotypes over a blight × growth grid, one process per (genotype, cell),
# all cores in parallel. Linux, macOS or WSL (not Windows: Smart App Control).
#
#   experiments/group4/sweep.sh OUT POPULATION FIRST_SEED SEEDS GENOTYPE...
#
#   POPULATION  clonal: 300 Dictys of one genotype
#               mixed:  50 Dictys + 50 each of Wardens, Locusts, Envoys, Barons, Sunchasers
#   GENOTYPE    a file name in experiments/group4/genotypes without .json
#   env         BLIGHTS="0 0.04" GROWTHS="40" MONTHS=12 JOBS=<3/4 of cores>
#
# Writes OUT/<population>/<genotype>/b<blight>_g<growth>.csv, .events.csv and
# .monthly.csv (per month, with the blight rate our agents believe in).
set -euo pipefail
[ $# -ge 5 ] || { sed -n 2,13p "$0"; exit 2; }
out=$1 pop=$2 seed=$3 seeds=$4
shift 4
BLIGHTS=${BLIGHTS:-"0 0.02 0.04 0.06 0.08 0.10 0.14 0.20"}
GROWTHS=${GROWTHS:-"25 30 35 40 45"}
MONTHS=${MONTHS:-12}
JOBS=${JOBS:-$(($(nproc) * 3 / 4))} # leave the machine usable
# The engine is single-threaded: one OS thread per process and a lazier GC
# make a sweep about twice as fast and change no result.
export GOMAXPROCS=${GOMAXPROCS:-1} GOGC=${GOGC:-400}
cd "$(dirname "$0")/../.."
case $pop in
clonal) popflags="-clonal -agent-copies 150 -opponent-copies 150 -opponents warden" ;;
mixed) popflags="-agent-copies 50 -opponent-copies 50 -opponents warden,locust,envoy,baron,sunchaser" ;;
*) echo "population must be clonal or mixed" >&2; exit 2 ;;
esac
for g in "$@"; do
	[ -f "experiments/group4/genotypes/$g.json" ] || { echo "no genotype $g" >&2; exit 2; }
done
bin=$(mktemp -d)/dictylab
go run ./experiments/group4/gen >/dev/null
go build -o "$bin" ./experiments/group4/cmd/dictylab
export bin popflags seed seeds MONTHS out pop
run_one() {
	g=$1 b=$2 r=$3
	dir="$out/$pop/$g"
	mkdir -p "$dir"
	stem="$dir/b${b}_g${r}"
	[ -s "$stem.csv" ] && return 0 # resume: skip finished cells
	# shellcheck disable=SC2086
	"$bin" $popflags -agent-name "$g" -genes "experiments/group4/genotypes/$g.json" \
		-set blightChance="$b" -set dailyGrowthPercent="$r" -months "$MONTHS" \
		-seed "$seed" -seeds "$seeds" -output "$stem.csv.tmp" -events "$stem.events.csv" -monthly "$stem.monthly.csv" 2>"$stem.log" &&
		mv "$stem.csv.tmp" "$stem.csv" && rm -f "$stem.log" || echo "FAILED $g b=$b g=$r (see $stem.log)" >&2
}
export -f run_one
start=$(date +%s)
for g in "$@"; do for b in $BLIGHTS; do for r in $GROWTHS; do echo "$g $b $r"; done; done; done |
	xargs -P "$JOBS" -L 1 bash -c 'run_one "$@"' _
echo "sweep $pop: $# genotype(s) in $(($(date +%s) - start)) s -> $out/$pop" >&2
