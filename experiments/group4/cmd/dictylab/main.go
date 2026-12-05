// Command dictylab runs Group 4's agent natively inside the official
// experiment runner (experiments/agenttest). It accepts every agenttest flag
// and writes the same results CSV. The only difference is how our agent is
// called: directly, through package dicty, instead of through a JSON worker
// process, which is about a thousand times faster.
//
// Extra flags (all optional):
//
//	-genes FILE|JSON  override genes, e.g. -genes '{"generosity":0}'
//	-clonal           every agent in the world runs our agent
//	-events FILE      also write per-world event metrics (blights, rescues...)
//	-monthly FILE     also write per-month survival, satisfaction, blights and
//	                  the blight rate our agents believe in (v6 sensing)
//	-show-genes       print the gene values after overrides and exit
//	-skip-check       run even if dicty is stale against teams/group-4
//	-detach           keep the engine's JSON copy of each observation (slow;
//	                  for checking that the fast default changes nothing)
//
// Run from the repository root, e.g.
//
//	go run ./experiments/group4/cmd/dictylab -agent-name WT -opponents warden -output -
package main

import (
	"encoding/csv"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"reflect"
	"sort"
	"strconv"
	"strings"

	"selforg-garden/experiments/agenttest"
	"selforg-garden/experiments/group4/dicty"
	"selforg-garden/experiments/group4/labsrc"
	"selforg-garden/pkg/society"
)

func main() {
	if err := run(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, "dictylab:", err)
		os.Exit(2)
	}
}

type labFlags struct {
	genes, events, trace, monthly        string
	clonal, showGenes, skipCheck, detach bool
}

func run(args []string) error {
	lab, rest, err := splitArgs(args)
	if err != nil {
		return err
	}
	if err := checkFresh(); err != nil && !lab.skipCheck {
		return err
	}
	if lab.genes != "" {
		if err := applyGenes(lab.genes); err != nil {
			return err
		}
	}
	if lab.showGenes {
		return printGenes()
	}
	var events *eventLog
	if lab.events != "" {
		if events, err = newEventLog(lab.events); err != nil {
			return err
		}
		defer events.close()
	}
	var monthly *monthLog
	if lab.monthly != "" {
		if monthly, err = newMonthLog(lab.monthly); err != nil {
			return err
		}
		defer monthly.close()
	}
	var trace *traceLog
	if lab.trace != "" {
		if trace, err = newTraceLog(lab.trace); err != nil {
			return err
		}
		defer trace.close()
	}
	attach := func(w *society.World) (func(), error) {
		w.RawViews = !lab.detach
		ours := map[int]bool{}
		// As in ImportExperimentStrategy. agenttest reuses this Teams slice
		// for every seed, so the changes must be valid when New sees them again.
		for i := range w.Teams {
			if i == 0 || lab.clonal {
				w.Teams[i].Policy, w.Teams[i].StrategyID = "custom", "dictylab"
				if prefix := w.Teams[0].Name + "/"; i > 0 && !strings.HasPrefix(w.Teams[i].Name, prefix) {
					w.Teams[i].Name = prefix + strconv.Itoa(i)
				}
			}
		}
		t := &tracker{w: w, ours: ours, trace: trace}
		for _, a := range w.Agents {
			if a.Team == 0 || lab.clonal {
				ours[a.ID] = true
				w.Deciders[a.ID] = func(v society.Observation) society.Decision {
					t.scan()
					if v.Phase == "month_end" {
						t.sampleBeliefs(v.Month)
					}
					return dicty.LabDecide(v)
				}
			}
		}
		return func() {
			t.scan()
			if events != nil {
				events.write(w, t, lab.clonal)
			}
			if monthly != nil {
				monthly.write(w, t)
			}
		}, nil
	}
	return agenttest.Run(attach, rest)
}

// splitArgs removes our flags and leaves agenttest's flags in order.
func splitArgs(args []string) (labFlags, []string, error) {
	var lab labFlags
	var rest []string
	for i := 0; i < len(args); i++ {
		name, value, hasValue := strings.Cut(strings.TrimLeft(args[i], "-"), "=")
		if !strings.HasPrefix(args[i], "-") {
			rest = append(rest, args[i])
			continue
		}
		takeValue := func() (string, error) {
			if hasValue {
				return value, nil
			}
			if i+1 >= len(args) {
				return "", fmt.Errorf("-%s needs a value", name)
			}
			i++
			return args[i], nil
		}
		var err error
		switch name {
		case "genes":
			lab.genes, err = takeValue()
		case "events":
			lab.events, err = takeValue()
		case "trace":
			lab.trace, err = takeValue()
		case "monthly":
			lab.monthly, err = takeValue()
		case "clonal":
			lab.clonal = !hasValue || value == "true"
		case "show-genes":
			lab.showGenes = true
		case "skip-check":
			lab.skipCheck = true
		case "detach":
			lab.detach = true
		default:
			rest = append(rest, args[i])
		}
		if err != nil {
			return lab, nil, err
		}
	}
	return lab, rest, nil
}

func checkFresh() error {
	root, err := labsrc.Root()
	if err != nil {
		return err
	}
	hash, err := labsrc.Hash(root)
	if err != nil {
		return err
	}
	if hash != dicty.LabSourceHash {
		return errors.New("experiments/group4/dicty is stale against teams/group-4: run `go run ./experiments/group4/gen` first")
	}
	return nil
}

// applyGenes reads a JSON object from a file or the argument itself and sets
// each named gene. Unknown genes and type mismatches are errors.
func applyGenes(arg string) error {
	data := []byte(arg)
	if !strings.HasPrefix(strings.TrimSpace(arg), "{") {
		b, err := os.ReadFile(arg)
		if err != nil {
			return err
		}
		data = b
	}
	var values map[string]json.RawMessage
	if err := json.Unmarshal(data, &values); err != nil {
		return fmt.Errorf("genes: %w", err)
	}
	genes := dicty.LabGenes()
	for name, raw := range values {
		if strings.HasPrefix(name, "_") {
			continue // comments, e.g. "_about"
		}
		ptr, ok := genes[name]
		if !ok {
			return fmt.Errorf("genes: unknown gene %q (known: %s)", name, strings.Join(geneNames(genes), ", "))
		}
		d := json.NewDecoder(strings.NewReader(string(raw)))
		if err := d.Decode(ptr); err != nil {
			return fmt.Errorf("genes: %s: %w", name, err)
		}
	}
	return nil
}

func geneNames(genes map[string]any) []string {
	names := make([]string, 0, len(genes))
	for name := range genes {
		names = append(names, name)
	}
	sort.Strings(names)
	return names
}

func printGenes() error {
	out := map[string]any{}
	for name, ptr := range dicty.LabGenes() {
		out[name] = reflect.ValueOf(ptr).Elem().Interface()
	}
	b, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		return err
	}
	fmt.Println(string(b))
	return nil
}

// tracker accumulates world events before the monthly reset clears them. It
// is called at the start of every one of our decisions, which happen at
// least once per phase while any of our agents is alive and at every day's
// close even when none is, and once more when the world ends.
type tracker struct {
	w      *society.World
	ours   map[int]bool
	pos    int // next unread index in w.Events
	lastID int // ID of the last event read
	lastAD int // last absolute day sampled

	counts  map[string]int
	amounts map[string]float64

	plotDays, govPlotDays, quotaPlotDays int
	fieldFraction                        float64

	trace                 *traceLog
	starvedOn, blightedOn map[int]int // exclusions per plot since the last daily sample

	// per month (index month-1): our agents' believed blight rate at the
	// month's end, and cumulative blight counts when it was sampled
	beliefs                    []belief
	blightsAt, failedAt, month []int
}

type belief struct{ mean, low, high float64 }

// ourIDs lists our agents in ID order, so float sums over them do not depend
// on map iteration order and the logs are byte-for-byte reproducible.
func (t *tracker) ourIDs() []int {
	ids := make([]int, 0, len(t.ours))
	for id := range t.ours {
		ids = append(ids, id)
	}
	sort.Ints(ids)
	return ids
}

// sampleBeliefs reads the blight rate each of our agents believes in from its
// private memory, once per month at month_end (after the last close).
func (t *tracker) sampleBeliefs(month int) {
	if len(t.beliefs) >= month {
		return
	}
	t.scan()
	b := belief{low: 1, high: 0}
	n := 0
	for _, id := range t.ourIDs() {
		p := dicty.LabBlightRate(t.w.Agents[id].Memory, t.w.Settings)
		b.mean += p
		b.low, b.high = min(b.low, p), max(b.high, p)
		n++
	}
	b.mean /= float64(max(1, n))
	for len(t.beliefs) < month-1 {
		t.beliefs = append(t.beliefs, belief{-1, -1, -1})
	}
	t.beliefs = append(t.beliefs, b)
	t.blightsAt = append(t.blightsAt, t.counts["blight"])
	t.failedAt = append(t.failedAt, t.counts["plot_failed"])
}

func (t *tracker) add(key string, amount float64) {
	if t.counts == nil {
		t.counts, t.amounts = map[string]int{}, map[string]float64{}
	}
	t.counts[key]++
	t.amounts[key] += amount
}

func (t *tracker) scan() {
	events := t.w.Events
	if t.pos > len(events) || (t.pos > 0 && events[t.pos-1].ID != t.lastID) {
		t.pos = 0 // the month was reset; IDs keep rising, so skip those already read
	}
	for ; t.pos < len(events); t.pos++ {
		e := events[t.pos]
		if e.ID <= t.lastID {
			continue
		}
		t.lastID = e.ID
		ours := e.Actor >= 0 && t.ours[e.Actor]
		switch e.Kind {
		case "blight", "bumper", "blight_rescued", "plot_failed", "funding", "rejected", "ration_breach":
			t.add(e.Kind, e.Amount)
		case "gift", "donation":
			t.add(e.Kind, e.Amount)
			if ours {
				t.add("our_"+e.Kind, e.Amount)
			}
		case "excluded":
			cause := "starved"
			if strings.HasPrefix(e.Message, "The plot failed after blight") {
				cause = "blight"
			}
			t.add("excluded_"+cause, 0)
			if t.trace != nil {
				if t.starvedOn == nil {
					t.starvedOn, t.blightedOn = map[int]int{}, map[int]int{}
				}
				if cause == "starved" {
					t.starvedOn[e.Plot]++
				} else {
					t.blightedOn[e.Plot]++
				}
			}
			if ours {
				t.add("our_excluded_"+cause, 0)
			}
		}
	}
	if t.w.AbsoluteDay != t.lastAD {
		t.lastAD = t.w.AbsoluteDay
		stock, capacity := 0, 0
		for _, p := range t.w.Plots {
			stock += p.Stock
			capacity += p.Capacity
			t.plotDays++
			if p.Government {
				t.govPlotDays++
			}
			if p.Rules["quota"].Mode == "limited" {
				t.quotaPlotDays++
			}
		}
		if capacity > 0 {
			t.fieldFraction += float64(stock) / float64(capacity)
		}
		if t.trace != nil {
			t.trace.write(t)
			t.starvedOn, t.blightedOn = nil, nil
		}
	}
}

// traceLog writes one row per plot per day, sampled at the day's first
// decision, for diagnosing what happens inside a world.
type traceLog struct {
	file   *os.File
	writer *csv.Writer
}

func newTraceLog(path string) (*traceLog, error) {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return nil, err
	}
	f, err := os.Create(path)
	if err != nil {
		return nil, err
	}
	l := &traceLog{file: f, writer: csv.NewWriter(f)}
	return l, l.writer.Write([]string{"seed", "absolute_day", "month", "day", "phase", "plot", "residents", "stock",
		"capacity", "government", "harvest_order", "quota", "trade_rep", "trade_food", "resident_food",
		"mean_body", "starved", "blight_excluded", "crop_event", "aid_needed", "our_residents", "trade_rep_ours"})
}

func (l *traceLog) write(t *tracker) {
	w := t.w
	for _, p := range w.Plots {
		residents, ours, food, body := 0, 0, 0, 0.0
		for _, a := range w.Agents {
			if a.Alive && a.Plot == p.ID {
				residents++
				if t.ours[a.ID] {
					ours++
				}
				food += a.Food
				body += a.Body
			}
		}
		rep, repFood := -1, 0
		if id, ok := p.Roles["trade"]; ok && id >= 0 && id < len(w.Agents) {
			rep, repFood = id, w.Agents[id].Food
		}
		quota := ""
		if q := p.Rules["quota"]; q.Mode == "limited" {
			quota = num(q.Amount)
		}
		_ = l.writer.Write([]string{
			strconv.FormatInt(w.Seed, 10), strconv.Itoa(w.AbsoluteDay), strconv.Itoa(w.Month), strconv.Itoa(w.Day),
			w.Phase, strconv.Itoa(p.ID), strconv.Itoa(residents), strconv.Itoa(p.Stock), strconv.Itoa(p.Capacity),
			strconv.FormatBool(p.Government), p.Rules["harvestOrder"].Mode, quota, strconv.Itoa(rep),
			strconv.Itoa(repFood), strconv.Itoa(food), num(body / float64(max(1, residents))),
			strconv.Itoa(t.starvedOn[p.ID]), strconv.Itoa(t.blightedOn[p.ID]), p.CropEvent, strconv.Itoa(p.AidNeeded),
			strconv.Itoa(ours), strconv.FormatBool(rep >= 0 && t.ours[rep]),
		})
	}
}

func (l *traceLog) close() {
	l.writer.Flush()
	_ = l.file.Close()
}

var eventColumns = []string{
	"blight", "bumper", "blight_rescued", "plot_failed",
	"excluded_blight", "excluded_starved", "our_excluded_blight", "our_excluded_starved",
	"gift", "our_gift", "donation", "our_donation", "funding", "rejected", "ration_breach",
}

type eventLog struct {
	file   *os.File
	writer *csv.Writer
}

func newEventLog(path string) (*eventLog, error) {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return nil, err
	}
	f, err := os.Create(path)
	if err != nil {
		return nil, err
	}
	l := &eventLog{file: f, writer: csv.NewWriter(f)}
	header := []string{"seed", "agent_name", "clonal", "blightChance", "dailyGrowthPercent", "months", "days", "plots", "agents", "our_agents"}
	for _, c := range eventColumns {
		header = append(header, c)
		if c == "gift" || c == "our_gift" || c == "donation" || c == "our_donation" {
			header = append(header, c+"_carrots")
		}
	}
	header = append(header, "plot_days", "gov_plot_days", "quota_plot_days", "mean_field_fraction")
	return l, l.writer.Write(header)
}

func (l *eventLog) write(w *society.World, t *tracker, clonal bool) {
	s := w.Settings
	row := []string{
		strconv.FormatInt(w.Seed, 10), w.Teams[0].Name, strconv.FormatBool(clonal),
		num(s.BlightChance), strconv.Itoa(s.DailyGrowthPercent), strconv.Itoa(s.Months), strconv.Itoa(s.Days),
		strconv.Itoa(len(w.Plots)), strconv.Itoa(len(w.Agents)), strconv.Itoa(len(t.ours)),
	}
	for _, c := range eventColumns {
		row = append(row, strconv.Itoa(t.counts[c]))
		if c == "gift" || c == "our_gift" || c == "donation" || c == "our_donation" {
			row = append(row, num(t.amounts[c]))
		}
	}
	days := max(1, t.lastAD)
	row = append(row, strconv.Itoa(t.plotDays), strconv.Itoa(t.govPlotDays), strconv.Itoa(t.quotaPlotDays), num(t.fieldFraction/float64(days)))
	_ = l.writer.Write(row)
	l.writer.Flush()
}

func (l *eventLog) close() {
	l.writer.Flush()
	_ = l.file.Close()
}

// monthLog writes one row per world per month: our agents' exclusions and
// mean satisfaction that month, the world's blights and lost plots, and the
// blight rate our agents believed in at the month's end.
type monthLog struct {
	file   *os.File
	writer *csv.Writer
}

func newMonthLog(path string) (*monthLog, error) {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return nil, err
	}
	f, err := os.Create(path)
	if err != nil {
		return nil, err
	}
	l := &monthLog{file: f, writer: csv.NewWriter(f)}
	return l, l.writer.Write([]string{"seed", "agent_name", "blightChance", "dailyGrowthPercent", "month", "our_agents",
		"our_exclusions", "our_mean_score", "exclusions", "blights", "plots_failed", "belief", "belief_min", "belief_max"})
}

func (l *monthLog) write(w *society.World, t *tracker) {
	s := w.Settings
	prevB, prevF := 0, 0
	for i, m := range w.Months {
		excl, score := 0, 0.0
		for _, id := range t.ourIDs() {
			score += m.Scores[id]
		}
		for _, tr := range m.Teams {
			if tr.Team == 0 || strings.HasPrefix(tr.Name, w.Teams[0].Name+"/") {
				excl += tr.Exclusions
			}
		}
		row := []string{strconv.FormatInt(w.Seed, 10), w.Teams[0].Name, num(s.BlightChance), strconv.Itoa(s.DailyGrowthPercent),
			strconv.Itoa(m.Month), strconv.Itoa(len(t.ours)), strconv.Itoa(excl), num(score / float64(max(1, len(t.ours)))),
			strconv.Itoa(m.Exclusions)}
		if i < len(t.beliefs) && t.beliefs[i].mean >= 0 {
			b := t.beliefs[i]
			row = append(row, strconv.Itoa(t.blightsAt[i]-prevB), strconv.Itoa(t.failedAt[i]-prevF), num(b.mean), num(b.low), num(b.high))
			prevB, prevF = t.blightsAt[i], t.failedAt[i]
		} else {
			row = append(row, "", "", "", "", "")
		}
		_ = l.writer.Write(row)
	}
	l.writer.Flush()
}

func (l *monthLog) close() {
	l.writer.Flush()
	_ = l.file.Close()
}

func num(v float64) string { return strconv.FormatFloat(v, 'f', -1, 64) }
