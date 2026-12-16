// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

// sld-cli — an interactive terminal UI for Stack Lifecycle Deployment (Bubble Tea).
//
// Connects to the platform REST API, lists resources with command autocomplete,
// exports them to CSV, and lets you ask the platform assistant.
//
// Config (env):
//
//	SLD_API_URL      base URL of the API        (default http://localhost:8000)
//	SLD_WORKSPACE    workspace id or slug (or --workspace; default: your only one)
//	SLD_TOKEN        a platform bearer token / API key (skip interactive login)
//	SLD_USER/SLD_PASS  credentials for non-interactive login
//
// Usage:
//
//	sld-cli                      # interactive TUI
//	sld-cli export stacks s.csv  # one-shot: export a list to CSV (no TUI)
//	sld-cli --workspace acme     # work in that workspace
package main

import (
	"bufio"
	"flag"
	"fmt"
	"os"
	"strings"

	tea "github.com/charmbracelet/bubbletea"
	"golang.org/x/term"
)

func env(key, def string) string {
	if v := strings.TrimSpace(os.Getenv(key)); v != "" {
		return v
	}
	return def
}

func main() {
	apiURL := env("SLD_API_URL", "http://localhost:8000")
	token := env("SLD_TOKEN", "")
	workspace := flag.String("workspace", env("SLD_WORKSPACE", ""), "workspace id or slug")
	flag.Parse()
	args := flag.Args()

	client := NewClient(apiURL, token)
	client.Workspace = *workspace

	// Authenticate if we don't already have a token.
	if client.Token == "" {
		user := env("SLD_USER", "")
		pass := env("SLD_PASS", "")
		if user == "" {
			user, pass = promptLogin()
		}
		if err := client.Login(user, pass); err != nil {
			fmt.Fprintln(os.Stderr, "login error:", err)
			os.Exit(1)
		}
	}

	if err := client.ResolveWorkspace(); err != nil {
		fmt.Fprintln(os.Stderr, "workspace:", err)
		os.Exit(1)
	}

	// One-shot mode: `sld-cli export <kind> <file>` (handy for scripts/cron).
	if len(args) >= 3 && args[0] == "export" {
		kind, file := args[1], args[2]
		path := listPaths[kind]
		if path == "" {
			fmt.Fprintln(os.Stderr, "unknown kind:", kind)
			os.Exit(1)
		}
		rows, err := client.GetList(path)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		n, err := writeCSV(file, kind, rows)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		fmt.Printf("exported %d %s rows -> %s\n", n, kind, file)
		return
	}

	p := tea.NewProgram(newModel(client), tea.WithAltScreen())
	if _, err := p.Run(); err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(1)
	}
}

func promptLogin() (string, string) {
	r := bufio.NewReader(os.Stdin)
	fmt.Print("Username: ")
	user, _ := r.ReadString('\n')
	fmt.Print("Password: ")
	// Read the password with terminal echo disabled so it never hits the screen
	// or scrollback. Fall back to a plain read if stdin isn't a TTY (e.g. piped).
	var pass string
	if term.IsTerminal(int(os.Stdin.Fd())) {
		b, err := term.ReadPassword(int(os.Stdin.Fd()))
		fmt.Println()
		if err == nil {
			pass = string(b)
		}
	} else {
		pass, _ = r.ReadString('\n')
	}
	return strings.TrimSpace(user), strings.TrimSpace(pass)
}
