# Staging: synthetic data only, smallest tiers, scale to zero.
env_name    = "staging"
app_env     = "development" # one-time codes go to the log; production would refuse to start
ai_provider = "fake"        # switch to vertex_gemini to test the real model on synthetic topics

db_tier              = "db-f1-micro"
db_disk_gb           = 10
db_high_availability = false
redis_memory_gb      = 1
api_min_instances    = 0
web_min_instances    = 0
deletion_protection  = false

# Set per project, or pass with -var:
# project_id  = "balkadu-staging"
# domain      = "staging.example.in"
# alert_email = "you@example.com"
# api_image   = "asia-south1-docker.pkg.dev/balkadu-staging/balkadu-staging/api:<tag>"
# web_image   = "asia-south1-docker.pkg.dev/balkadu-staging/balkadu-staging/web:<tag>"
