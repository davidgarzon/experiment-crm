#!/usr/bin/env bash
set -euo pipefail

BASE="http://localhost:8000"

echo "=== Health check ==="
curl -s "$BASE/health" | python3 -m json.tool

echo -e "\n=== Create experiment ==="
EXPERIMENT=$(curl -s -X POST "$BASE/experiments" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Homepage CTA Color",
    "hypothesis": "Changing CTA button from blue to green increases signups by 15%",
    "primary_metric": "signup_rate",
    "baseline": 3.2,
    "target": 3.7
  }')
echo "$EXPERIMENT" | python3 -m json.tool
ID=$(echo "$EXPERIMENT" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")

echo -e "\n=== List experiments ==="
curl -s "$BASE/experiments" | python3 -m json.tool

echo -e "\n=== Get experiment by ID ==="
curl -s "$BASE/experiments/$ID" | python3 -m json.tool

echo -e "\n=== Update to running ==="
curl -s -X PATCH "$BASE/experiments/$ID" \
  -H "Content-Type: application/json" \
  -d '{"status": "running", "confidence": 45}' | python3 -m json.tool

echo -e "\n=== Add decision notes ==="
curl -s -X POST "$BASE/experiments/$ID/notes" \
  -H "Content-Type: application/json" \
  -d '{"who": "alice", "note": "Launched to 10% of users"}' | python3 -m json.tool

curl -s -X POST "$BASE/experiments/$ID/notes" \
  -H "Content-Type: application/json" \
  -d '{"who": "bob", "note": "p-value dropped below 0.05 after 3 days"}' | python3 -m json.tool

echo -e "\n=== Complete with decision ==="
curl -s -X PATCH "$BASE/experiments/$ID" \
  -H "Content-Type: application/json" \
  -d '{"status": "completed", "decision": "ship", "confidence": 96, "learning": "Green CTA outperformed blue by 18%"}' | python3 -m json.tool

echo -e "\n=== Verify decision_log is populated ==="
curl -s "$BASE/experiments/$ID" | python3 -c "
import sys, json
exp = json.load(sys.stdin)
print(f'  decision_log has {len(exp[\"decision_log\"])} entries:')
for entry in exp['decision_log']:
    who = entry['who'] or '(anonymous)'
    print(f'    [{entry[\"at\"]}] {who}: {entry[\"note\"]}')
"

echo -e "\n=== Filter by status ==="
curl -s "$BASE/experiments?status=completed" | python3 -m json.tool

echo -e "\n=== Export CSV ==="
CSV=$(curl -s "$BASE/experiments/export.csv")
echo "  Header:"
echo "    $(echo "$CSV" | head -1)"
echo "  First row:"
echo "    $(echo "$CSV" | sed -n '2p')"

echo -e "\nDone!"
