# Team runbook (how it actually runs)

- The dev Compose stack is above. Prod is "the same thing" on a small cloud account.
- The prod Postgres was created in the console; backups are "RDS defaults", nobody remembers the last restore test.
- Deploys: engineer copies manifests and runs kubectl apply -f from a laptop with the admin kubeconfig.
- Secrets: DATABASE_URL and STS_TOKEN are pasted into two prod Deployments by hand (kubectl edit).
- IAM: one shared `admin-bot` IAM user with an access key in a shared vault note.
- Worker calls the payments provider on the open internet.
- RTO/RPO: never measured.
