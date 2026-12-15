// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

package main

import (
	"encoding/csv"
	"fmt"
	"os"
	"sort"
	"strings"
)

// columnsFor returns a stable, curated column order per resource kind, falling
// back to the union of keys (sorted) for anything not listed.
func columnsFor(kind string, rows []map[string]any) []string {
	curated := map[string][]string{
		"deployments": {"id", "name", "stack", "project", "environment", "action", "username", "tf_version", "drift", "created_at"},
		"stacks":      {"id", "name", "git_repo", "branch", "iac_type", "tf_version", "project_ids", "description"},
		"users":       {"id", "user_id", "username", "email", "is_owner", "joined_at"},
		"tasks":       {"id", "deployment_id", "action", "name", "username", "project_id", "created_at"},
		"activity":    {"id", "username", "action", "created_at"},
	}
	if cols, ok := curated[kind]; ok {
		return cols
	}
	seen := map[string]bool{}
	var cols []string
	for _, r := range rows {
		for k := range r {
			if !seen[k] {
				seen[k] = true
				cols = append(cols, k)
			}
		}
	}
	sort.Strings(cols)
	return cols
}

// neutralize defuses CSV formula injection: a cell that a spreadsheet would
// interpret as a formula (starts with = + - @ tab CR) is prefixed with a
// single quote (OWASP-recommended). Applied to every value and header.
func neutralize(s string) string {
	if s == "" {
		return s
	}
	switch s[0] {
	case '=', '+', '-', '@', '\t', '\r':
		return "'" + s
	}
	return s
}

func cell(v any) string {
	switch t := v.(type) {
	case nil:
		return ""
	case []any:
		parts := make([]string, 0, len(t))
		for _, e := range t {
			parts = append(parts, fmt.Sprint(e))
		}
		return strings.Join(parts, ", ")
	case map[string]any:
		if m, ok := t["monthly"]; ok {
			return fmt.Sprint(m)
		}
		parts := make([]string, 0, len(t))
		for k, e := range t {
			parts = append(parts, fmt.Sprintf("%s=%v", k, e))
		}
		return strings.Join(parts, "; ")
	default:
		return fmt.Sprint(t)
	}
}

// writeCSV writes rows to path with the curated columns for the kind.
func writeCSV(path, kind string, rows []map[string]any) (int, error) {
	f, err := os.Create(path)
	if err != nil {
		return 0, err
	}
	defer f.Close()
	w := csv.NewWriter(f)
	defer w.Flush()
	cols := columnsFor(kind, rows)
	header := make([]string, len(cols))
	for i, c := range cols {
		header[i] = neutralize(c)
	}
	if err := w.Write(header); err != nil {
		return 0, err
	}
	for _, r := range rows {
		rec := make([]string, len(cols))
		for i, c := range cols {
			rec[i] = neutralize(cell(r[c]))
		}
		if err := w.Write(rec); err != nil {
			return 0, err
		}
	}
	return len(rows), w.Error()
}
