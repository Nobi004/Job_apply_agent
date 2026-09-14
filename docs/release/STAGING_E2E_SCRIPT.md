# Staging E2E manual script — release lifecycle (REL-007)

Deterministic click-through of the full journey against a staging host
running the Compose stack. Journey order (binding): register -> login ->
profile -> upload -> parse -> confirm-import -> primary -> job -> ATS ->
recommend -> application -> artifact -> state update -> restart re-verify.

Conventions:

- `BASE` is the staging web URL (Compose default: `http://localhost:8000`).
- On Windows PowerShell 5.1 `curl` is aliased to `Invoke-WebRequest`;
  use `curl.exe` there. All commands below are POSIX `curl`.
- Passwords and OTP codes appear ONLY as placeholders (`<password>`,
  `<otp-code>`). Never paste real values into transcripts or tickets.
- Save the JWT to a temp file outside the repo, e.g.
  `TOKEN=$(cat /tmp/staging-token)`; never print it (`grep` transcripts
  for `eyJ` before sharing).
- Do NOT run `docker compose down -v` at any point (destroys staging data).
- Do NOT gate on `bot`/`scheduler` health status (known-unhealthy in
  staging); gate only on `web` + `postgres` healthy.

## 0. Preconditions

```sh
docker compose ps            # web + postgres must be healthy
curl -s $BASE/health         # expect {"status":"ok",...}
curl -s $BASE/version        # expect {"version":"..."}
```

Prepare a resume fixture (plain text is fine):

```sh
cat > /tmp/staging-resume.txt <<'EOF'
Staging User
staging-e2e@example.com
+1-555-0100
Skills: Python, SQL, Docker
Experience:
Senior Backend Dev at Acme (2020-2024)
EOF
```

Use a fresh address per run (register is 409 on duplicates):

```sh
EMAIL="staging-e2e-$(date +%s)@example.com"
```

## 1. Register -> 201

```sh
curl -s -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"username\":\"staging-e2e\",\"password\":\"<password>\",\"full_name\":\"Staging User\"}"
```

Expect `201` with `{access_token, user: {id, email}, candidate_id}`.
Save the token: `TOKEN=<access_token from the 201 body>`.

## 2. Verify email (OTP, then login gate)

Request a code (authenticated as the new user):

```sh
curl -s -X POST $BASE/auth/resend -H "Authorization: Bearer $TOKEN"
# expect 200 {"detail":"Verification code sent"}
```

Read `<otp-code>` from the mailbox, then:

```sh
curl -s -X POST $BASE/auth/verify \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"code":"<otp-code>"}'
# expect 200 {"detail":"Email verified"}
```

Fallback (SMTP unconfigured in staging): mark verified directly in PG —
this is a staging-only shortcut, never used in production:

```sh
docker compose exec postgres psql -U careeros -d careeros \
  -c "UPDATE users SET email_verified_at=now() WHERE email='$EMAIL';"
```

## 3. Login -> 200

```sh
curl -s -X POST $BASE/auth/login \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"<password>\"}"
```

Expect `200` with a fresh `access_token`. Refresh `TOKEN` from this body.
Unverified addresses get `403 {"message":"Email not verified"}` — repeat step 2.

## 4. Profile read + update -> 200

```sh
curl -s $BASE/profile -H "Authorization: Bearer $TOKEN"
# expect 200, "email" == $EMAIL

curl -s -X PUT $BASE/profile \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"Senior Backend Developer"}'
# expect 200, "title" == "Senior Backend Developer"
```

## 5. Upload resume -> 201 (server-side parse)

```sh
curl -s -X POST $BASE/resumes \
  -H "Authorization: Bearer $TOKEN" \
  -F 'file=@/tmp/staging-resume.txt;type=text/plain' \
  -F 'label=Backend' -F 'role_tag=backend'
```

Expect `201` with `{id, role_tag: "backend", parsed: {...}}`.
Save `RESUME_ID=<id>`. Parse preview must show
`parsed.contact.email == "staging-e2e@example.com"` and `Python` in
`parsed.skills`.

## 6. Retrieve -> 200

```sh
curl -s $BASE/resumes/$RESUME_ID -H "Authorization: Bearer $TOKEN"
# expect 200, "id" == $RESUME_ID
```

## 7. Confirm-import -> 200

```sh
curl -s -X POST $BASE/resumes/$RESUME_ID/confirm \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"fields":{"skills":["Python"]},"mark_primary":true}'
# expect 200 {"merged":{"skills":1},"resume_id":$RESUME_ID}
```

## 8. Set primary -> 200

```sh
curl -s -X PATCH $BASE/resumes/$RESUME_ID/primary \
  -H "Authorization: Bearer $TOKEN"
# expect 200 {"is_primary":true,...}
```

## 9. Create job (seeded — no POST /jobs route)

Jobs enter via search ingest; for a deterministic staging run insert one
directly (use a unique URL per run):

```sh
docker compose exec postgres psql -U careeros -d careeros -c \
  "INSERT INTO jobs_v2(title, company_name, source, url, description, location)
   VALUES ('Senior Backend Developer','Acme','staging-e2e',
           'https://example.com/staging-$(date +%s)',
           'Senior Python backend role requiring Python, SQL, and Docker.','Remote')
   RETURNING id;"
```

Save `JOB_ID=<returned id>`.

## 10. ATS check -> 200

```sh
curl -s -X POST $BASE/ats/check \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"resume_id\":$RESUME_ID,\"jd_text\":\"Senior Python backend role requiring Python, SQL, and Docker.\"}"
```

Expect `200` with `0 <= score <= 100` plus `gaps`/`suggestions`.

## 11. Recommend resume -> 200

```sh
curl -s "$BASE/applications/recommend-resume?job_id=$JOB_ID" \
  -H "Authorization: Bearer $TOKEN"
# expect 200 {"resume_id":$RESUME_ID,"score":<number>}
```

## 12. Create application -> 201

```sh
curl -s -X POST $BASE/applications \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"job_id\":$JOB_ID,\"resume_id\":$RESUME_ID,\"notes\":\"staging e2e\"}"
```

Expect `201` with `{id, status: "discovered", source_resume_id: $RESUME_ID}`.
Save `APP_ID=<id>`.

## 13. Attach artifact -> 201

```sh
STORAGE=$(docker compose exec postgres psql -U careeros -d careeros -tA \
  -c "SELECT storage_path FROM resumes WHERE id=$RESUME_ID;")
curl -s -X POST "$BASE/applications/$APP_ID/documents?doc_type=resume&file_path=$STORAGE&quality_score=80&truth_level=USER_PROVIDED" \
  -H "Authorization: Bearer $TOKEN"
# expect 201 {"doc_type":"resume","file_path":"<same path>",...}
```

## 14. State update -> 200

```sh
curl -s -X PATCH $BASE/applications/$APP_ID/status \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"status":"qualified","trigger":"user_action"}'
# expect 200 {"status":"qualified",...}
```

Valid first hop from `discovered` is `qualified` (or `rejected`); deeper
transitions must follow the state machine (`qualified` -> `shortlisted` /
`prepared`, ...).

## 15. Restart + re-verify persistence

```sh
docker compose restart web postgres
# wait until: docker compose ps shows web + postgres healthy (~30-60s)

curl -s $BASE/resumes/$RESUME_ID -H "Authorization: Bearer $TOKEN"
# expect 200, "is_primary" == true  (login again at step 3 if the token expired)

curl -s $BASE/applications/$APP_ID -H "Authorization: Bearer $TOKEN"
# expect 200, "status" == "qualified", "source_resume_id" == $RESUME_ID
```

Both rows must survive the restart unchanged — that is the persistence
proof. Record the before/after bodies in the release transcript.

## Failure handling

- Any step returning an unexpected status: stop, capture the status +
  body (redact tokens), and file it against the release checklist before
  proceeding. Do not skip steps — the journey is order-dependent.
- `409` on register: the address already exists; use a fresh `$EMAIL`.
- `403 Email not verified` on login/upload/ATS: repeat step 2.
- `404` on resume/application GETs after restart: persistence FAILED —
  escalate as P1, do not release.
