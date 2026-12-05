// Package dicty is a native copy of Group 4's agent for the lab harness.
//
// The *_gen.go files are generated from teams/group-4 by
// experiments/group4/gen; never edit them. This file supplies what the
// official runtime adds around a submitted agent: the type aliases and
// NewRandom from societyWrapper in internal/societyapi/society_strategy.go,
// plus the worker's panic and JSON handling.
package dicty

import (
	"bytes"
	"encoding/json"
	"math/rand"

	"selforg-garden/pkg/society"
)

type View = society.Observation
type Action = society.Decision
type Rule = society.Rule
type Proposal = society.ProposalInput
type Order = society.Order
type Offer = society.Offer
type RecordQuery = society.RecordQuery
type VoteChoice = society.VoteChoice

func NewRandom(seed int64) *rand.Rand { return rand.New(rand.NewSource(seed)) }

// LabDecide calls Decide as the official worker does. The engine has already
// passed the observation through JSON (detachView) for any custom decider. A
// panic becomes the wrapper's error, and the decision makes the same JSON
// round trip as the worker's reply, so it fails in exactly the same cases.
func LabDecide(v society.Observation) society.Decision {
	a := labInvoke(v)
	b, err := json.Marshal(a)
	if err != nil {
		return society.Decision{Error: "strategy returned an invalid decision: values must be finite and memory valid JSON"}
	}
	var out society.Decision
	d := json.NewDecoder(bytes.NewReader(b))
	d.DisallowUnknownFields()
	if err := d.Decode(&out); err != nil {
		return society.Decision{Error: "strategy returned an invalid decision"}
	}
	return out
}

func labInvoke(v View) (a Action) {
	defer func() {
		if recover() != nil {
			a = Action{Error: "strategy panicked"}
		}
	}()
	return Decide(v)
}

// LabBlightRate is the blight rate a cell with this private memory believes
// in (sense.go), for the harness's monthly log.
func LabBlightRate(memory json.RawMessage, s society.Settings) float64 {
	return blightRate(View{Memory: memory, Settings: s})
}
