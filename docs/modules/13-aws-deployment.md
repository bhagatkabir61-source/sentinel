# Module 13 — AWS Deployment

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M5 | 12 | — (v1 complete) | FR-74, NFR-08 |

## 1. Purpose
Run Sentinel on **AWS** with the same behavior as locally: scenarios pass, dashboards work, secrets are handled properly — at a cost suitable for a personal project.

## 2. What you'll learn
- Packaging and pushing images to a registry (**ECR**).
- Basic AWS networking and security: VPC, security groups, IAM roles (least privilege).
- Secrets management (SSM Parameter Store / Secrets Manager) instead of `.env` files.
- Infrastructure as code basics, and the cost trade-off between self-hosted and managed services.

## 3. Scope
**In**
- Deployment v1: one EC2 instance running Docker Compose (production profile), images from ECR.
- Secrets from SSM Parameter Store injected at startup.
- Security groups: only ingestion API (and Grafana behind auth / IP allow-list) exposed.
- Logs to CloudWatch (or kept on instance with rotation — decide at pre-dev).
- Email: switch SMTP settings from Mailpit to **Amazon SES** (verified sender domain/address; SES sandbox limits noted).
- Backups: Postgres dump to S3 on a schedule.
- Re-run scenarios and failure tests against the cloud deployment.
- Teardown script (avoid surprise bills).

**Out**
- Kubernetes/EKS. Multi-AZ high availability. Managed Kafka (MSK) by default.

## 4. Design
```
Internet ──► [Security group: 443/8000 only] ──► EC2 (Docker Compose)
                                                  ├─ api, processor, detector, correlator, triage, notifier
                                                  ├─ kafka, postgres, clickhouse
                                                  └─ prometheus, grafana
EC2 IAM role ──► ECR (pull), SSM (read secrets), S3 (backups), CloudWatch (logs)
notifier ──SMTP/TLS──► Amazon SES ──► team mailboxes
```

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| EC2 + Compose first | Same setup as local; cheapest; easy to reason about. | ECS/EKS + MSK + RDS — more realistic production but costly and a large new learning surface. |
| SSM Parameter Store for secrets | Free tier, IAM-controlled. | `.env` copied to the server. |
| Teardown script | Prevent forgotten resources. | Manual cleanup. |
| Amazon SES for email | Native to AWS, cheap, SMTP-compatible — no code change from local Mailpit. | Running our own mail server — deliverability/spam problems. |

**Open (resolve at pre-dev)**
- IaC tool: Terraform vs AWS CDK vs documented console/CLI steps. *(Recommendation: Terraform — transferable skill.)*
- Optional upgrade path document: what changes when moving to RDS / MSK / ECS, and why a real hospital deployment would need it.
- TLS: Caddy/NGINX reverse proxy with Let's Encrypt vs ALB.

## 6. Deliverables
- IaC or scripted deployment, production Compose profile, secrets setup, backup job, teardown script, `docs/reports/aws-deployment.md` (including monthly cost estimate).

## 7. Acceptance criteria
- [ ] One documented command (or short sequence) deploys from scratch.
- [ ] Simulators (run locally) send to the AWS ingestion endpoint over TLS; LIS cascade scenario produces incident + email notification delivered via SES.
- [ ] No secrets in images, git or logs; IAM role has only needed permissions.
- [ ] Postgres backup exists in S3 and a restore has been tested once.
- [ ] Teardown removes all billable resources.
- [ ] Monthly cost estimate documented.

## 8. Break-it exercises
- Reboot the EC2 instance — does everything come back without manual steps?
- Remove an IAM permission — find the failure from logs alone.

## 9. Contract
- v1 complete. Next ideas: statistical detection, embedding-based correlation, Slack and webhook notifications (Module 14, optional), OpenTelemetry tracing, managed services.
