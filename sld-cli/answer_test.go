// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

package main

import (
	"strings"
	"testing"
)

func TestAnswerTextJoinsDeltasAndReportsRunErrors(t *testing.T) {
	stream := "data: {\"type\":\"RUN_STARTED\"}\n\n" +
		"data: {\"type\":\"TEXT_MESSAGE_CONTENT\",\"delta\":\"Hel\"}\n\n" +
		"data: {\"type\":\"TEXT_MESSAGE_CONTENT\",\"delta\":\"lo\"}\n\n"
	got, err := answerText(strings.NewReader(stream))
	if err != nil || got != "Hello" {
		t.Fatalf("got %q, %v", got, err)
	}
	_, err = answerText(strings.NewReader("data: {\"type\":\"RUN_ERROR\",\"message\":\"no pass\"}\n"))
	if err == nil || !strings.Contains(err.Error(), "no pass") {
		t.Fatalf("want run error, got %v", err)
	}
}
