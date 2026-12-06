{{- define "raegan.name" -}}
raegan
{{- end -}}

{{- define "raegan.labels" -}}
app.kubernetes.io/name: {{ include "raegan.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}
