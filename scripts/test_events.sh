#!/usr/bin/env bash
# Emit a full pipeline event sequence to the test endpoint for UI verification
BASE="http://localhost:4000/api/test/emit"
RUN_ID="${1:-demo01}"

post() {
  curl -s -X POST -H "Content-Type: application/json" -d "$1" "$BASE"
  echo ""
}

echo "=== Emitting pipeline events for run_id=$RUN_ID ==="

post "{\"event\":\"pipeline:start\",\"data\":{\"run_id\":\"$RUN_ID\",\"topic\":\"Python asyncio patterns\",\"model_name\":\"qwen3:27b\",\"pipeline_stages\":[\"researcher\",\"synthesizer\",\"critic\",\"writer\"],\"timestamp\":\"2024-01-01T00:00:00Z\"}}"
echo "pipeline:start sent"
sleep 0.8

for agent in researcher synthesizer critic writer; do
  post "{\"event\":\"agent:start\",\"data\":{\"run_id\":\"$RUN_ID\",\"agent_name\":\"$agent\",\"model_name\":\"qwen3:27b\",\"prompt_text\":\"Task for $agent\",\"timestamp\":\"2024-01-01T00:00:01Z\"}}"
  echo "agent:start $agent"
  sleep 0.4

  post "{\"event\":\"agent:thinking\",\"data\":{\"run_id\":\"$RUN_ID\",\"agent_name\":\"$agent\",\"content\":\"[$agent] processing...\",\"timestamp\":\"2024-01-01T00:00:02Z\"}}"
  post "{\"event\":\"agent:thinking\",\"data\":{\"run_id\":\"$RUN_ID\",\"agent_name\":\"$agent\",\"content\":\"[$agent] almost done...\",\"timestamp\":\"2024-01-01T00:00:03Z\"}}"
  sleep 0.6

  if [ "$agent" = "critic" ]; then
    SUMMARY="{\\\"score\\\":0.87,\\\"approved\\\":true,\\\"rationale\\\":\\\"Content is accurate and well-structured.\\\",\\\"issues\\\":[]}"
  else
    SUMMARY="$agent completed successfully with good output."
  fi
  post "{\"event\":\"agent:complete\",\"data\":{\"run_id\":\"$RUN_ID\",\"agent_name\":\"$agent\",\"output_summary\":\"$SUMMARY\",\"duration_ms\":2500,\"timestamp\":\"2024-01-01T00:00:04Z\"}}"
  echo "agent:complete $agent"
  sleep 0.4
done

post "{\"event\":\"pipeline:complete\",\"data\":{\"run_id\":\"$RUN_ID\",\"output_path\":\"/kb/python-asyncio-$RUN_ID.md\",\"total_duration_ms\":12000,\"timestamp\":\"2024-01-01T00:00:20Z\"}}"
echo "pipeline:complete sent — done!"
