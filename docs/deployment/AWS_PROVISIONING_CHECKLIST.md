# AWS Provisioning Checklist (Phase A)

> Goal: one host running prod (+ staging as isolated project on the same host).
> Check each box with evidence (command output, screenshot, ID). Nothing here
> contains secrets — IDs and hostnames are fine to record.
> Prereqs: AWS account with credits, chosen region (e.g. `ap-south-1` if most
> users are in BD, else cheapest latency to you), production domain decided
> before §6 (currently placeholder `domain.com`).

## 1. IAM (admin workstation)

- [ ] Create IAM role for EC2 (instance profile): attach `AmazonSSMManagedInstanceCore` + inline `docs/deployment/ssm-iam-policy.json` (replace `<careeros-ssm-kms-key-id>` with your KMS key ID first).
- [ ] Create KMS key `careeros-ssm` (single region) for SSM SecureStrings; note key ID → policy file + this ledger.
- [ ] Create OIDC deploy role for GitHub Actions (`token.actions.githubusercontent.com`, audience `sts.amazonaws.com`, condition `sub = repo:Nobi004/Job_apply_agent:*`); note ARN → GH secret `AWS_ROLE_TO_ASSUME`.
- Evidence: role ARNs recorded in go-live ledger.

## 2. EC2 host

```bash
# Console or CLI (adjust AMI to current Ubuntu 22.04 in your region):
aws ec2 run-instances \
  --image-id resolve:ssm:/aws/service/canonical/ubuntu/server/22.04/stable/current/amd64/hvm/ebs-gp3/ami-id \
  --instance-type t3.small --count 1 \
  --iam-instance-profile Name=careeros-host \
  --block-device-mappings 'DeviceName=/dev/sda1,Ebs={VolumeSize=30,VolumeType=gp3}' \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=careeros-prod}]'
```

- [ ] Instance running, SSM connected (`aws ssm describe-instance-information`), no public SSH key attached (SSM-only).
- [ ] Allocate + associate Elastic IP; record IP (DNS `api.` points here later).
- [ ] Security group `careeros-prod-sg`: ingress `80/tcp 0.0.0.0/0`, `443/tcp 0.0.0.0/0`; NO `22/5432/6379/8000` ingress; egress all.
- [ ] Record: instance ID → GH secret `SSM_INSTANCE_ID`; region → `AWS_REGION`; EIP.

## 3. Host bootstrap (via SSM Session Manager)

```bash
aws ssm start-session --target <instance-id>   # no SSH keys needed
sudo -i
# deploy checkout:
mkdir -p /opt/careeros && chown careeros:careeros /opt/careeros  # after bootstrap creates user
```

- [ ] Copy repo to `/opt/careeros` (git clone + checkout release SHA), run `sudo ./scripts/bootstrap_aws_host.sh`; reboot; verify `systemctl is-active careeros-compose` (will fail until env present — expected, record it).
- [ ] Install + enable Caddy with the `api.` Caddyfile from `docs/deployment/AWS.md` §1; `caddy validate`.

## 4. Secrets (SSM)

```bash
# From admin workstation — one param per key (values never logged):
aws ssm put-parameter --name /careeros/prod/POSTGRES_PASSWORD --type SecureString --value '...'
# ... repeat per docs/deployment/SECRETS.md key list, plus /careeros/staging/* (different values!)
```

- [ ] Prod + staging prefixes populated (staging values DIFFERENT — verify with `--dry-run` name lists, never print values).
- [ ] On host: `sudo ./scripts/fetch_ssm_params.sh --env prod`; `stat -c '%a %U' /etc/careeros/.env.prod` → `600 careeros`.

## 5. R2 (Cloudflare dashboard / API)

- [ ] Buckets: `careeros-files-prod`, `careeros-files-staging`, `careeros-backups-prod` — all PRIVATE, versioning on.
- [ ] API token scoped to those buckets; store as `/careeros/prod/R2_*` (+ staging equivalents).
- [ ] Lifecycle rule on backups bucket mirroring daily-7/weekly-4.

## 6. First boot + staging on same host

```bash
cd /opt/careeros
sudo -u careeros docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
./scripts/prod_checks.sh --app-dir /opt/careeros   # must print ALL CHECKS PASSED
# staging (isolated project, ports 8001):
sudo -u careeros docker compose -p careeros-staging -f docker-compose.yml -f docker-compose.staging.yml up -d
curl -sf http://127.0.0.1:8001/ready
```

- [ ] `prod_checks.sh` green; staging `/ready` green; `docker ps` shows ONE scheduler per project.

## 7. Hand off to Phase B

- [ ] Paste all recorded IDs/URLs into `docs/release/PRODUCTION_GO_LIVE.md`; flip Backup row when first nightly artifact lands in R2; begin staging E2E.
