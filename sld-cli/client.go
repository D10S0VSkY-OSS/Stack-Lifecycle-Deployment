// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"
	"time"
)

// Client talks to the Stack Lifecycle Deployment REST API (and its assistant).
type Client struct {
	APIURL    string
	Token     string
	Workspace string // id or slug; empty: the caller's only workspace
	http      *http.Client
}

func NewClient(apiURL, token string) *Client {
	return &Client{
		APIURL: strings.TrimRight(apiURL, "/"),
		Token:  token,
		http:   &http.Client{Timeout: 120 * time.Second},
	}
}

// Login exchanges username/password for a bearer token (POST /api/v2/auth/token).
func (c *Client) Login(username, password string) error {
	creds, _ := json.Marshal(map[string]string{"username": username, "password": password})
	req, err := http.NewRequest("POST", c.APIURL+"/api/v2/auth/token", bytes.NewReader(creds))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := c.http.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	if resp.StatusCode >= 400 {
		return fmt.Errorf("login failed (%d): %s", resp.StatusCode, strings.TrimSpace(string(body)))
	}
	var out struct {
		AccessToken string `json:"access_token"`
	}
	if err := json.Unmarshal(body, &out); err != nil {
		return fmt.Errorf("bad login response: %w", err)
	}
	if out.AccessToken == "" {
		return fmt.Errorf("no access_token in response")
	}
	c.Token = out.AccessToken
	return nil
}

// maxRows caps how many rows a list follows through its pages.
const maxRows = 1000

// page is the v2 list envelope (keyset pagination).
type page struct {
	Items      []map[string]any `json:"items"`
	NextCursor *string          `json:"next_cursor"`
}

// getJSON GETs an /api/v2 path with the bearer token and decodes the body into out.
func (c *Client) getJSON(path string, out any) error {
	req, err := http.NewRequest("GET", c.APIURL+"/api/v2/"+strings.TrimLeft(path, "/"), nil)
	if err != nil {
		return err
	}
	req.Header.Set("Authorization", "Bearer "+c.Token)
	resp, err := c.http.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	if resp.StatusCode >= 400 {
		return fmt.Errorf("API %s (%d): %s", path, resp.StatusCode, strings.TrimSpace(string(body)))
	}
	if err := json.Unmarshal(body, out); err != nil {
		return fmt.Errorf("unexpected response for %s: %s", path, truncate(string(body), 200))
	}
	return nil
}

// ResolveWorkspace keeps the configured workspace, or picks the caller's only one.
func (c *Client) ResolveWorkspace() error {
	if c.Workspace != "" {
		return nil
	}
	var mine page
	if err := c.getJSON("workspaces", &mine); err != nil {
		return err
	}
	var slugs []string
	for _, w := range mine.Items {
		slugs = append(slugs, fmt.Sprint(w["slug"]))
	}
	if len(slugs) != 1 {
		return fmt.Errorf("pick a workspace with --workspace or SLD_WORKSPACE (yours: %s)",
			strings.Join(slugs, ", "))
	}
	c.Workspace = slugs[0]
	return nil
}

// GetList fetches a resource of the workspace, following its pages up to maxRows.
func (c *Client) GetList(resource string) ([]map[string]any, error) {
	base := "workspaces/" + url.PathEscape(c.Workspace) + "/" + resource + "?limit=200"
	var rows []map[string]any
	cursor := ""
	for len(rows) < maxRows {
		var p page
		path := base
		if cursor != "" {
			path += "&cursor=" + url.QueryEscape(cursor)
		}
		if err := c.getJSON(path, &p); err != nil {
			return nil, err
		}
		rows = append(rows, p.Items...)
		if p.NextCursor == nil || *p.NextCursor == "" {
			break
		}
		cursor = *p.NextCursor
	}
	return rows, nil
}

// Ask sends a question to the platform assistant (the API's AG-UI endpoint) and
// returns the answer's text, joined from the streamed TEXT_MESSAGE_CONTENT events.
func (c *Client) Ask(message string) (string, error) {
	payload, _ := json.Marshal(runInput(message))
	req, err := http.NewRequest("POST", c.APIURL+"/api/v2/workspaces/"+url.PathEscape(c.Workspace)+"/assistant/agui", bytes.NewReader(payload))
	if err != nil {
		return "", err
	}
	req.Header.Set("Authorization", "Bearer "+c.Token)
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Accept", "text/event-stream")
	resp, err := c.http.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 400 {
		body, _ := io.ReadAll(resp.Body)
		return "", fmt.Errorf("assistant error (%d): %s", resp.StatusCode, strings.TrimSpace(string(body)))
	}
	return answerText(resp.Body)
}

func runInput(message string) map[string]any {
	id := fmt.Sprintf("cli-%d", time.Now().UnixNano())
	return map[string]any{
		"threadId": id, "runId": id, "state": map[string]any{}, "tools": []any{},
		"context": []any{}, "forwardedProps": map[string]any{},
		"messages": []map[string]string{{"id": id, "role": "user", "content": message}},
	}
}

// answerText joins the text deltas of an AG-UI SSE stream; a RUN_ERROR becomes the error.
func answerText(body io.Reader) (string, error) {
	var sb strings.Builder
	scanner := bufio.NewScanner(body)
	scanner.Buffer(make([]byte, 64*1024), 16*1024*1024)
	for scanner.Scan() {
		line := scanner.Text()
		if !strings.HasPrefix(line, "data:") {
			continue
		}
		var event struct {
			Type    string `json:"type"`
			Delta   string `json:"delta"`
			Message string `json:"message"`
		}
		if json.Unmarshal([]byte(strings.TrimSpace(line[5:])), &event) != nil {
			continue
		}
		switch event.Type {
		case "TEXT_MESSAGE_CONTENT":
			sb.WriteString(event.Delta)
		case "RUN_ERROR":
			return "", fmt.Errorf("assistant: %s", event.Message)
		}
	}
	return strings.TrimSpace(sb.String()), scanner.Err()
}

func truncate(s string, n int) string {
	if len(s) > n {
		return s[:n] + "…"
	}
	return s
}
