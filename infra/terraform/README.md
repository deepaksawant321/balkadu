# BALKADU infrastructure (Terraform, Google Cloud)

One root module, applied once per environment (staging, production), each in **its own GCP project** with its own state.

> **Status: written, never applied.** Terraform was not installed where this was written, so `terraform validate`
> and `plan` have not run; only the syntax was checked. Expect to fix small things on the first `plan`.
> **Production cannot run yet** (see "Before production" below).

## What it creates
| File | Creates |
|---|---|
| `main.tf` | API enablement, Artifact Registry (immutable tags), service accounts and their roles |
| `network.tf` | Private network and subnet, Cloud NAT (outbound only), private services access |
| `data.tf` | Cloud SQL PostgreSQL 16 (private address only, TLS only, daily backups kept 30 days, point-in-time recovery 7 days), Redis 7 with AUTH |
| `secrets.tf` | Random keys, database URL and Redis URL in Secret Manager; read access only for the API's identity |
| `run.tf` | Cloud Run services `api` and `web` (reachable only through the load balancer), jobs `migrate`, `maintenance` and `dispatch` (same API image, different command) |
| `lb.tf` | HTTPS load balancer with a managed certificate, `/api/*` to the API and the rest to the web app, HTTP redirects to HTTPS, Cloud Armor (SQL injection and XSS rules, per-address rate limit) |
| `scheduler.tf` | Cloud Scheduler starts the nightly job at 02:30 India time and the alert dispatch job every 10 minutes (`dispatch_schedule`) |
| `monitoring.tf` | Uptime check on `/api/health`; alerts: site down, API 5xx above 2%, database CPU above 80%, nightly job failed, scheduler error, alert dispatch gave up on a message, dispatch scheduler error |

## First time
1. Create a project per environment and link billing. Create a **versioned** GCS bucket for state; only the people who run Terraform may read it (the state holds the generated keys and the database password).
2. `gcloud auth application-default login` (or use Workload Identity Federation in CI).
3. ```
   cd infra/terraform
   terraform init -backend-config="bucket=<state bucket>" -backend-config="prefix=balkadu/staging"
   terraform apply -target=google_artifact_registry_repository.images -var-file=environments/staging.tfvars \
     -var project_id=... -var domain=... -var alert_email=... -var api_image=x -var web_image=x
   ```
   (The images don't exist yet, so create only the registry first.)
4. Build and push the images (`backend/Dockerfile` from the repository root; `frontend/Dockerfile` with `--build-arg NEXT_PUBLIC_API_MODE=live`) to the `image_repository` output.
5. `terraform apply` again with the real `api_image` and `web_image`.
6. Run the migrations: `gcloud run jobs execute <migrate_job> --region asia-south1 --wait`.
7. Point an A record for `domain` at `lb_ip`. The certificate becomes ACTIVE some minutes after the record resolves.

## Each release
Build and push new images, run the `migrate` job, then `terraform apply` with the new image tags. Migrations are forward-only and follow expand, migrate, contract, so the previous revision keeps working while traffic moves. Cloud Run keeps previous revisions, so a bad release is rolled back by moving traffic back.

## Before production
- The API refuses to start with `BALKADU_ENV=production` until there is a **real SMS provider**, a **real email provider** and an **approved consent method**; the code has only console and test providers today. Staging runs as `development` (codes are written to the log, so use synthetic data only).
- `ai_models` must be set to the model IDs the evals chose. Each needs a row in `ai.model_prices` or calls fail closed.
- Keep `admin_api_enabled = false` until staff sign-in has a second factor or sits behind IAP.
- Pick the domain (open question Q-1).

## Known gaps (also in docs/07-execution/IMPLEMENTATION_STATUS.md)
- The API, migration job and nightly job share one database user (created through Cloud SQL, so it can create extensions). A separate, narrower runtime role is a later step.
- The services allow `allUsers` to invoke (traffic is still limited to the load balancer by ingress). If your organisation forbids it, use IAP or a service identity.
- No Cloud CDN on the web backend; the web app's `_next/static` files could be cached there.
- IAP in front of `/admin` is not set up. Alerts that need app metrics (queue age, AI error rate and cost, safety-case SLA) wait for the app to export them. There is no "no nightly log in 26 hours" alert (Cloud Monitoring cannot express it); the job failing and the scheduler failing are watched instead.
- Staging and production are not deployed from CI yet (no pipeline exists), image scanning and SBOMs are not wired, and Cloud KMS keys for the consent and conversation tables are not set up.
- Memorystore Basic has no replica; Cloud SQL is zonal until `db_high_availability` is switched on.
