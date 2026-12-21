# Cloudflare GLM provider smoke test

This test makes exactly one small text-generation request to the temporary model
`@cf/zai-org/glm-4.7-flash`. It does not access GitHub repositories, execute code,
or create a task. It prints only the model ID, token counts, and an estimated cost.

## 1. Create a least-privilege API token

In Cloudflare, create an API token scoped to the account that hosts Workers AI.
Grant only the **Workers AI Read** permission required for the account AI API.
Do not use a Global API Key or an account-administrator token.

## 2. Store credentials in GitHub Actions secrets

In the private repository, open **Settings → Secrets and variables → Actions**
and create these repository secrets:

- `CLOUDFLARE_ACCOUNT_ID`
- `CLOUDFLARE_API_TOKEN`

Never put either value in source files, commit messages, issues, or this chat.

## 3. Trigger the smoke test

If the label `run-cloudflare-smoke` does not exist, create it under **Settings → Labels**. Then add it to PR #1. The dedicated workflow runs only when that label is added. Remove and re-add the label to run it again.

The Cloudflare job does not run on ordinary pushes or normal PR synchronization events; it is isolated to the label event. If the secrets are missing, the job fails with a safe message
without printing secret values.

## Cost accounting

The provider records prompt/completion token counts and estimates cost using the
published GLM-4.7-Flash unit rates, rounded upward to avoid undercounting. This is
an estimate, not a replacement for Cloudflare billing records. Review the model
page before changing the model or rates.

Official references:
- https://developers.cloudflare.com/workers-ai/models/glm-4.7-flash/
- https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/
