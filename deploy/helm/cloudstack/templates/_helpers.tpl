{{- define "cs.name" -}}
{{- if contains .Chart.Name .Release.Name }}{{ .Release.Name | trunc 40 | trimSuffix "-" }}{{ else }}{{ printf "%s-%s" .Release.Name .Chart.Name | trunc 40 | trimSuffix "-" }}{{ end -}}
{{- end }}

{{- define "cs.secret" -}}
{{- required "secrets.existingSecret is required: create it first (see the Kubernetes guide)" .Values.secrets.existingSecret -}}
{{- end }}

{{/* (dict "root" $ "component" "api") */}}
{{- define "cs.selector" -}}
app.kubernetes.io/name: cloudstack
app.kubernetes.io/instance: {{ .root.Release.Name }}
app.kubernetes.io/component: {{ .component }}
{{- end }}

{{- define "cs.labels" -}}
{{ include "cs.selector" . }}
app.kubernetes.io/version: {{ .root.Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .root.Release.Service }}
helm.sh/chart: {{ .root.Chart.Name }}-{{ .root.Chart.Version }}
{{- end }}

{{- define "cs.image" -}}
{{ .root.Values.image.registry }}/sld-{{ .name }}:{{ .root.Values.image.tag | default .root.Chart.AppVersion }}
{{- end }}

{{- define "cs.pgHost" -}}
{{- if .Values.postgres.enabled }}{{ include "cs.name" . }}-postgres{{ else }}{{ required "postgres.host is required when postgres.enabled is false" .Values.postgres.host }}{{ end -}}
{{- end }}

{{- define "cs.redisHost" -}}
{{- if .Values.redis.enabled }}{{ include "cs.name" . }}-redis{{ else }}{{ required "redis.host is required when redis.enabled is false" .Values.redis.host }}{{ end -}}
{{- end }}

{{/* One variable from the platform Secret: (dict "root" $ "name" "DB_PASS" "key" "SLD_PG_PASSWORD") */}}
{{- define "cs.fromSecret" -}}
- name: {{ .name }}
  valueFrom: {secretKeyRef: {name: {{ include "cs.secret" .root }}, key: {{ .key | default .name }}}}
{{- end }}

{{- define "cs.env.database" -}}
- {name: DB_ENGINE, value: postgresql+psycopg}
- {name: DB_HOST, value: {{ include "cs.pgHost" . | quote }}}
- {name: DB_PORT, value: {{ .Values.postgres.port | quote }}}
- {name: DB_NAME, value: {{ .Values.postgres.database | quote }}}
- {name: DB_USERNAME, value: {{ .Values.postgres.user | quote }}}
{{ include "cs.fromSecret" (dict "root" . "name" "DB_PASS" "key" "SLD_PG_PASSWORD") }}
{{- end }}

{{- define "cs.env.broker" -}}
{{- if .Values.rabbitmq.enabled }}
- {name: BROKER_TYPE, value: amqp}
- {name: BROKER_SERVER, value: {{ include "cs.name" . }}-rabbitmq}
- {name: BROKER_SERVER_PORT, value: "5672"}
- {name: BROKER_USER, value: cloudstack}
{{ include "cs.fromSecret" (dict "root" . "name" "BROKER_PASSWD" "key" "SLD_RABBIT_PASSWORD") }}
{{- else }}
- {name: BROKER_TYPE, value: redis}
- {name: BROKER_SERVER, value: {{ include "cs.redisHost" . | quote }}}
- {name: BROKER_SERVER_PORT, value: "6379"}
- {name: BROKER_USER, value: ""}
- {name: BROKER_PASSWD, value: ""}
{{- end }}
{{- end }}

{{/* Queue, job results and locks: the API, the scheduler and the IaC worker. */}}
{{- define "cs.env.jobs" -}}
{{ include "cs.env.broker" . }}
- {name: BACKEND_TYPE, value: db+postgresql+psycopg}
- {name: BACKEND_SERVER, value: "{{ include "cs.pgHost" . }}:{{ .Values.postgres.port }}"}
- {name: BACKEND_DB, value: {{ .Values.postgres.database | quote }}}
- {name: BACKEND_USER, value: {{ .Values.postgres.user | quote }}}
{{ include "cs.fromSecret" (dict "root" . "name" "BACKEND_PASSWD" "key" "SLD_PG_PASSWORD") }}
- {name: SLD_CACHE_SERVER, value: {{ include "cs.redisHost" . | quote }}}
- {name: SLD_REMOTE_STATE, value: "http://{{ include "cs.name" . }}-remote-state:8080"}
{{ include "cs.fromSecret" (dict "root" . "name" "SLD_SECRET_KEY") }}
{{ include "cs.fromSecret" (dict "root" . "name" "SLD_SECRET_VAULT") }}
{{- if .Values.opa.enabled }}
- {name: SLD_OPA_URL, value: "http://{{ include "cs.name" . }}-opa:8181"}
{{- end }}
{{- end }}

{{- define "cs.env.api" -}}
{{ include "cs.env.database" . }}
{{ include "cs.env.jobs" . }}
{{ include "cs.fromSecret" (dict "root" . "name" "SLD_REMOTE_STATE_TOKEN") }}
{{ include "cs.fromSecret" (dict "root" . "name" "SLD_STATE_TOKEN_KEY") }}
{{ include "cs.fromSecret" (dict "root" . "name" "SLD_MCP_DELEGATION_KEY") }}
- {name: SLD_CLAUDE_CODE_MCP_URL, value: "http://{{ include "cs.name" . }}-mcp:9009/mcp"}
- {name: SLD_SCAN_RESULTS_URL, value: "redis://{{ include "cs.redisHost" . }}/0"}
- {name: SLD_SCAN_WORKER, value: {{ .Values.scanner.enabled | quote }}}
- {name: SLD_SSO_WEB_URL, value: {{ .Values.publicUrl | quote }}}
- {name: SLD_SSO_SIGNUP, value: "false"}
- {name: SLD_TRUSTED_PROXY_HEADER, value: x-forwarded-for}
{{ include "cs.extraEnv" .Values.api.extraEnv }}
{{- end }}

{{- define "cs.extraEnv" -}}
{{- range $name, $value := . }}
- {name: {{ $name }}, value: {{ $value | quote }}}
{{- end }}
{{- end }}

{{/* Pod settings every service shares: (dict "root" $ "uid" 10000) */}}
{{- define "cs.pod" -}}
enableServiceLinks: false
automountServiceAccountToken: false
{{- with .root.Values.image.pullSecrets }}
imagePullSecrets: {{ toJson . }}
{{- end }}
securityContext:
  runAsNonRoot: true
  runAsUser: {{ .uid }}
  runAsGroup: {{ .gid | default .uid }}
  fsGroup: {{ .gid | default .uid }}
  seccompProfile: {type: RuntimeDefault}
{{- end }}

{{- define "cs.container" -}}
securityContext: {allowPrivilegeEscalation: false, capabilities: {drop: [ALL]}}
{{- end }}
