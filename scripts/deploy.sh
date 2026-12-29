#!/bin/sh
# Build the image from the Dockerfile (Cloud Build) and deploy it to Cloud Run (Day 13).
#   sh scripts/deploy.sh
# Uploads only what .gcloudignore allows (app/, docs/TABLES.md, requirements.txt,
# Dockerfile). Secrets come from Secret Manager at startup; nothing secret is in the image.
set -eu
PROJECT=gen-lang-client-0110972456   # the billed project (Cloud Run needs billing)
REGION=us-east5                      # Columbus, Ohio: next to Neon's aws-us-east-2
SA="@$PROJECT.iam.gserviceaccount.com"
DEMO_HOST=civic-api-408605137306.us-east5.run.app
# Public site key registered for DEMO_HOST. Cloud Run verifies tokens using its service identity.
DEMO_SITE_KEY="${DEMO_RECAPTCHA_SITE_KEY:-6LdlU1MuAAAAAFHMeDk7rxN34eKytpSlXqss1ivr}"

# The keyed API's in-memory counters are scoped to one instance.
# TRUSTED_PROXIES=1: read the client's address from Google's front end.
gcloud run deploy civic-api --source . --region "$REGION" --project "$PROJECT" --quiet \
  --build-service-account "projects/$PROJECT/serviceAccounts/civic-build$SA" \
  --service-account "civic-api$SA" --allow-unauthenticated \
  --max-instances 1 --concurrency 8 --cpu 1 --memory 512Mi --timeout 60 \
  --set-env-vars "TRUSTED_PROXIES=1,RATE_LIMIT_TOTAL_PER_DAY=100,LLM_REQUESTS_PER_MINUTE=120,DEMO_RECAPTCHA_SITE_KEY=$DEMO_SITE_KEY,DEMO_RECAPTCHA_PROJECT=$PROJECT,DEMO_RECAPTCHA_HOSTNAME=$DEMO_HOST" \
  --set-secrets GEMINI_API_KEY=gemini-paid-demo-key:latest,SERVICE_API_KEY=service-api-key:latest,READONLY_DATABASE_URL=readonly-database-url:latest,DEMO_QUOTA_DATABASE_URL=demo-quota-database-url:latest
