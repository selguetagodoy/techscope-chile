# TechScope — Cloudflare Worker

Production service: https://techscope-status.selguetagodoy.workers.dev

- GET /health: availability and whether authenticated dispatch is configured.
- GET /status: public source status from GitHub Pages.
- GET /runs: recent real runs published by GitHub Actions as a timestamped snapshot, not live execution progress.
- GET /refresh: redirects to the native GitHub Actions workflow, where authorized administrators can execute it.
- POST /refresh: authenticated API dispatch to the fixed workflow on main; disabled unless both secrets are configured.

## Development

Use a supported Node version (24.22+ in the 24.x line), run npm ci, then npm run test:api and npm run build. Deploy with npm run deploy from this directory using an authorized Cloudflare CLI session. Never commit credentials.

## Optional direct API dispatch

Create a fine-grained GitHub token limited to selguetagodoy/techscope-chile, with Actions: Read and write only. Set it as the encrypted Worker secret GITHUB_ACTIONS_TOKEN. Configure OPERATOR_TOKEN with a separate high-entropy secret. Keep both out of source control and public JavaScript. See https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event.

The public site uses the native GitHub authorization path; it never needs these secrets. An authenticated API caller can send POST /refresh with Authorization: Bearer <operator token>. A 202 means GitHub accepted the request, not that collection finished. Check /runs for completion.
