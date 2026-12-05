// Package labsrc fingerprints Group 4's submitted agent sources so the lab
// harness can refuse to run a stale native copy of them.
package labsrc

import (
	"crypto/sha256"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

// AgentDir is the submitted agent's folder, relative to the repository root.
var AgentDir = filepath.Join("teams", "group-4")

// Files lists the agent's Go sources in a stable order.
func Files(root string) ([]string, error) {
	files, err := filepath.Glob(filepath.Join(root, AgentDir, "*.go"))
	if err != nil {
		return nil, err
	}
	if len(files) == 0 {
		return nil, fmt.Errorf("no Go files in %s", filepath.Join(root, AgentDir))
	}
	sort.Strings(files)
	return files, nil
}

// Read returns a source with Windows line endings normalised, so a checkout
// with core.autocrlf gives the same fingerprint as one without.
func Read(path string) (string, error) {
	b, err := os.ReadFile(path)
	if err != nil {
		return "", err
	}
	return strings.ReplaceAll(string(b), "\r\n", "\n"), nil
}

// Hash fingerprints every Go source of the agent, names included.
func Hash(root string) (string, error) {
	files, err := Files(root)
	if err != nil {
		return "", err
	}
	h := sha256.New()
	for _, path := range files {
		text, err := Read(path)
		if err != nil {
			return "", err
		}
		fmt.Fprintf(h, "%s\x00%x\x00", filepath.Base(path), sha256.Sum256([]byte(text)))
	}
	return fmt.Sprintf("%x", h.Sum(nil)[:12]), nil
}

// Root walks up from the working directory to the folder holding go.mod.
func Root() (string, error) {
	dir, err := os.Getwd()
	if err != nil {
		return "", err
	}
	for {
		if _, err := os.Stat(filepath.Join(dir, "go.mod")); err == nil {
			return dir, nil
		}
		parent := filepath.Dir(dir)
		if parent == dir {
			return "", errors.New("run from inside the somas-garden repository")
		}
		dir = parent
	}
}
