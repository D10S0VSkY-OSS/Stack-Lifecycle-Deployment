// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

package main

import (
	"fmt"
	"sort"
	"strings"

	"github.com/charmbracelet/bubbles/textinput"
	"github.com/charmbracelet/bubbles/viewport"
	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
)

// Resource list commands → API path.
var listPaths = map[string]string{
	"deployments": "deployments",
	"stacks":      "stacks",
	"tasks":       "tasks",
	"activity":    "activity",
	"users":       "members",
}

// All top-level commands, used for autocomplete.
var commands = []string{
	"deployments", "stacks", "tasks", "activity", "users",
	"ask", "export", "help", "clear", "quit", "exit",
}

var (
	titleStyle  = lipgloss.NewStyle().Bold(true).Foreground(lipgloss.Color("#6366F1"))
	accentStyle = lipgloss.NewStyle().Foreground(lipgloss.Color("#06B6D4"))
	mutedStyle  = lipgloss.NewStyle().Foreground(lipgloss.Color("#8A93A2"))
	errStyle    = lipgloss.NewStyle().Foreground(lipgloss.Color("#EF4444"))
	okStyle     = lipgloss.NewStyle().Foreground(lipgloss.Color("#10B981"))
	headStyle   = lipgloss.NewStyle().Bold(true).Foreground(lipgloss.Color("#EEEEEE")).Background(lipgloss.Color("#2A3346")).Padding(0, 1)
	hintStyle   = lipgloss.NewStyle().Foreground(lipgloss.Color("#54607A"))
)

const banner = ` ___  ___  ___   _   _
/ __|/ _ \| __| | | /_\    kiboUp Cloudstack AI CLI
\__ \ (_) | _|  | |/ _ \   infra copilot · read-only
|___/\___/|_| (_)_/_/ \_\`

type resultMsg struct {
	text string
	err  error
}

type model struct {
	client      *Client
	input       textinput.Model
	vp          viewport.Model
	out         strings.Builder
	suggestions []string
	busy        bool
	width       int
	height      int
	ready       bool
}

func newModel(c *Client) model {
	ti := textinput.New()
	ti.Placeholder = "type a command (Tab to complete, Enter to run, 'help')"
	ti.Prompt = accentStyle.Render("sld› ")
	ti.Focus()
	ti.CharLimit = 512
	m := model{client: c, input: ti}
	m.out.WriteString(titleStyle.Render(banner) + "\n\n")
	m.out.WriteString(mutedStyle.Render("Commands: ") + strings.Join(commands, ", ") + "\n")
	m.out.WriteString(mutedStyle.Render("Examples: ") + "deployments · export stacks stacks.csv · ask how many deployments failed\n\n")
	return m
}

func (m model) Init() tea.Cmd { return textinput.Blink }

func (m model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	var cmds []tea.Cmd
	switch msg := msg.(type) {
	case tea.WindowSizeMsg:
		m.width, m.height = msg.Width, msg.Height
		vpH := msg.Height - 4
		if vpH < 3 {
			vpH = 3
		}
		if !m.ready {
			m.vp = viewport.New(msg.Width, vpH)
			m.ready = true
		} else {
			m.vp.Width, m.vp.Height = msg.Width, vpH
		}
		m.vp.SetContent(m.out.String())
		m.vp.GotoBottom()
	case tea.KeyMsg:
		switch msg.Type {
		case tea.KeyCtrlC:
			return m, tea.Quit
		case tea.KeyTab:
			m.complete()
			return m, nil
		case tea.KeyEnter:
			line := strings.TrimSpace(m.input.Value())
			if line == "" {
				return m, nil
			}
			m.input.SetValue("")
			m.suggestions = nil
			if line == "quit" || line == "exit" {
				return m, tea.Quit
			}
			return m.run(line)
		}
	case resultMsg:
		m.busy = false
		if msg.err != nil {
			m.appendln(errStyle.Render("✗ " + msg.err.Error()))
		} else {
			m.appendln(msg.text)
		}
	}

	var cmd tea.Cmd
	m.input, cmd = m.input.Update(msg)
	cmds = append(cmds, cmd)
	m.refreshSuggestions()
	if m.ready {
		m.vp, cmd = m.vp.Update(msg)
		cmds = append(cmds, cmd)
	}
	return m, tea.Batch(cmds...)
}

func (m *model) refreshSuggestions() {
	val := strings.TrimSpace(m.input.Value())
	m.suggestions = nil
	if val == "" || strings.Contains(val, " ") {
		return
	}
	for _, c := range commands {
		if strings.HasPrefix(c, val) && c != val {
			m.suggestions = append(m.suggestions, c)
		}
	}
	sort.Strings(m.suggestions)
}

// complete fills the input with the longest common prefix of the suggestions
// (or the single match), mimicking shell Tab-completion.
func (m *model) complete() {
	if len(m.suggestions) == 0 {
		return
	}
	if len(m.suggestions) == 1 {
		m.input.SetValue(m.suggestions[0] + " ")
		m.input.CursorEnd()
		m.suggestions = nil
		return
	}
	lcp := m.suggestions[0]
	for _, s := range m.suggestions[1:] {
		for !strings.HasPrefix(s, lcp) && lcp != "" {
			lcp = lcp[:len(lcp)-1]
		}
	}
	if lcp != "" {
		m.input.SetValue(lcp)
		m.input.CursorEnd()
	}
}

func (m *model) appendln(s string) {
	m.out.WriteString(s + "\n")
	if m.ready {
		m.vp.SetContent(m.out.String())
		m.vp.GotoBottom()
	}
}

func (m model) run(line string) (tea.Model, tea.Cmd) {
	m.appendln(accentStyle.Render("sld› ") + line)
	fields := strings.Fields(line)
	cmd := fields[0]

	switch {
	case cmd == "help":
		m.appendln(helpText())
		return m, nil
	case cmd == "clear":
		m.out.Reset()
		m.out.WriteString(titleStyle.Render(banner) + "\n\n")
		m.vp.SetContent(m.out.String())
		return m, nil
	case listPaths[cmd] != "":
		path := listPaths[cmd]
		m.busy = true
		m.appendln(mutedStyle.Render("fetching " + cmd + "…"))
		c := m.client
		return m, func() tea.Msg {
			rows, err := c.GetList(path)
			if err != nil {
				return resultMsg{err: err}
			}
			return resultMsg{text: renderTable(cmd, rows)}
		}
	case cmd == "export":
		if len(fields) < 3 {
			m.appendln(errStyle.Render("usage: export <deployments|stacks|users|tasks|activity> <file.csv>"))
			return m, nil
		}
		kind, file := fields[1], fields[2]
		path := listPaths[kind]
		if path == "" {
			m.appendln(errStyle.Render("unknown kind: " + kind))
			return m, nil
		}
		m.busy = true
		c := m.client
		return m, func() tea.Msg {
			rows, err := c.GetList(path)
			if err != nil {
				return resultMsg{err: err}
			}
			n, err := writeCSV(file, kind, rows)
			if err != nil {
				return resultMsg{err: err}
			}
			return resultMsg{text: okStyle.Render(fmt.Sprintf("✓ exported %d %s rows → %s", n, kind, file))}
		}
	case cmd == "ask":
		if len(fields) < 2 {
			m.appendln(errStyle.Render("usage: ask <question>"))
			return m, nil
		}
		q := strings.TrimSpace(strings.TrimPrefix(line, "ask "))
		m.busy = true
		m.appendln(mutedStyle.Render("asking kiboUp Cloudstack AI…"))
		c := m.client
		return m, func() tea.Msg {
			ans, err := c.Ask(q)
			if err != nil {
				return resultMsg{err: err}
			}
			return resultMsg{text: okStyle.Render("kiboUp Cloudstack AI: ") + ans}
		}
	default:
		m.appendln(errStyle.Render("unknown command: " + cmd + " (try 'help')"))
		return m, nil
	}
}

func (m model) View() string {
	if !m.ready {
		return "loading…"
	}
	var b strings.Builder
	b.WriteString(m.vp.View())
	b.WriteString("\n")
	b.WriteString(m.input.View())
	if len(m.suggestions) > 0 {
		b.WriteString("  " + hintStyle.Render("↹ "+strings.Join(m.suggestions, " ")))
	}
	b.WriteString("\n" + hintStyle.Render("Tab complete · Enter run · ↑/↓ scroll · Ctrl+C quit"))
	return b.String()
}

func helpText() string {
	return strings.Join([]string{
		titleStyle.Render("Commands"),
		"  deployments | stacks | tasks | activity | users   list resources (scoped to you)",
		"  export <kind> <file.csv>                           write a resource list to CSV",
		"  ask <question>                                     ask the kiboUp Cloudstack AI assistant",
		"  clear                                              clear the screen",
		"  help                                               this help",
		"  quit | exit | Ctrl+C                               leave",
	}, "\n")
}

// renderTable renders rows as a compact aligned table using the curated columns.
func renderTable(kind string, rows []map[string]any) string {
	if len(rows) == 0 {
		return mutedStyle.Render("(no rows)")
	}
	cols := columnsFor(kind, rows)
	widths := make([]int, len(cols))
	for i, c := range cols {
		widths[i] = len(c)
	}
	cells := make([][]string, 0, len(rows))
	for _, r := range rows {
		row := make([]string, len(cols))
		for i, c := range cols {
			v := truncate(cell(r[c]), 28)
			row[i] = v
			if len(v) > widths[i] {
				widths[i] = len(v)
			}
		}
		cells = append(cells, row)
	}
	var b strings.Builder
	var head strings.Builder
	for i, c := range cols {
		head.WriteString(pad(c, widths[i]) + "  ")
	}
	b.WriteString(headStyle.Render(strings.TrimRight(head.String(), " ")) + "\n")
	for _, row := range cells {
		for i, v := range row {
			b.WriteString(pad(v, widths[i]) + "  ")
		}
		b.WriteString("\n")
	}
	b.WriteString(mutedStyle.Render(fmt.Sprintf("%d row(s)", len(rows))))
	return b.String()
}

func pad(s string, n int) string {
	if len(s) >= n {
		return s
	}
	return s + strings.Repeat(" ", n-len(s))
}
