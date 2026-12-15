// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestGetListFollowsPagesInTheWorkspace(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "Bearer tok" {
			w.WriteHeader(401)
			return
		}
		switch r.URL.Path {
		case "/api/v2/workspaces":
			fmt.Fprint(w, `{"items":[{"slug":"acme"}],"next_cursor":null}`)
		case "/api/v2/workspaces/acme/deployments":
			if r.URL.Query().Get("cursor") == "" {
				fmt.Fprint(w, `{"items":[{"id":"2"}],"next_cursor":"2"}`)
				return
			}
			fmt.Fprint(w, `{"items":[{"id":"1"}],"next_cursor":null}`)
		default:
			w.WriteHeader(404)
		}
	}))
	defer srv.Close()
	c := NewClient(srv.URL, "tok")
	if err := c.ResolveWorkspace(); err != nil || c.Workspace != "acme" {
		t.Fatalf("workspace %q, %v", c.Workspace, err)
	}
	rows, err := c.GetList("deployments")
	if err != nil || len(rows) != 2 || rows[1]["id"] != "1" {
		t.Fatalf("rows %v, %v", rows, err)
	}
}

func TestSeveralWorkspacesNeedAChoice(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, `{"items":[{"slug":"a"},{"slug":"b"}],"next_cursor":null}`)
	}))
	defer srv.Close()
	err := NewClient(srv.URL, "tok").ResolveWorkspace()
	if err == nil || !strings.Contains(err.Error(), "a, b") {
		t.Fatalf("want a choice error, got %v", err)
	}
	c := NewClient(srv.URL, "tok")
	c.Workspace = "b"
	if err := c.ResolveWorkspace(); err != nil || c.Workspace != "b" {
		t.Fatalf("a configured workspace is kept, got %q %v", c.Workspace, err)
	}
}
