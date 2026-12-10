# GitLab provider

Read [the common contract](script-contract.md) for the allowed functions, identity, JSON, receipt and retry rules. The verified cloud target is `gitlab.com` with `https://gitlab.com/api/v4`. Nested namespaces are encoded as one project path for lookup, then API operations use the numeric project ID. The wrapper uses `glab api` internally with the GitLab CLI's saved login. Human setup is [documented separately](script-contract.md#human-cli-setup). No Forge token or API base URL is required.

AI agents must call only the allowlisted `forge.py` commands. The endpoint map below documents adapter implementation; it is not permission to invoke `glab`, an API client or a provider connector directly. Missing CLI/login or an unsupported operation stops the operation without a fallback.

Self-hosted identity can be inspected offline, but network operations remain `UNSUPPORTED` before any CLI call. The reviewed glab 1.114.0 [HTTP client source](https://gitlab.com/gitlab-org/cli/-/blob/v1.114.0/internal/api/client.go) constructs a native client without a wrapper-controlled redirect policy. A metadata/version response alone cannot prove credential safety before redirects. Self-hosted GitLab is opt-in per host through `FORGE_GITLAB_HOSTS` (verified against `gitlab.vnext.vn` for GETs and inline note POSTs only, with the saved `glab` login); the redirect-safety caveat above still applies, so list only hosts you trust; custom ports/subpath deployments also remain disabled. A future narrowly scoped transport change needs credential-safe redirect evidence with fake credentials, TLS verification, then deployment metadata/version/capability checks. No token extraction or blanket hostname allow is added here. SSH aliases need the explicit canonical web URL.

## Endpoint map

Paths are relative to the verified API root; `id` is the resolved project ID.

| Purpose                     | Endpoint                                                                                                                                      |
| --------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Resolve project             | `GET /projects/{encoded namespace/project}`                                                                                                   |
| Request identity / commits  | `GET /projects/{id}/merge_requests/{iid}`, `/commits`                                                                                         |
| Coherent diff version       | `GET /projects/{id}/merge_requests/{iid}/versions`, `/versions/{version_id}`                                                                  |
| General feedback            | `GET/POST /projects/{id}/merge_requests/{iid}/notes`                                                                                          |
| Threads and replies         | `GET /projects/{id}/merge_requests/{iid}/discussions`                                                                                         |
| Publish inline feedback     | `POST /projects/{id}/merge_requests/{iid}/discussions`                                                                                        |
| Duplicate lookup / creation | `GET/POST /projects/{id}/merge_requests`                                                                                                      |
| Full source                 | `GET /projects/{source_id}/repository/tree?ref={sha}&recursive=true`, `/repository/blobs/{blob}`                                              |
| Remote comparison           | `GET /projects/{id}/repository/commits/{ref}`, `/repository/merge_base?refs[]=...`, `/repository/compare?from=...&to=...&straight=false`      |
| CI evidence                 | `GET /projects/{id}/merge_requests/{iid}/pipelines` or `/pipelines?sha={sha}`                                                                 |
| Reply / resolve             | `POST /projects/{id}/merge_requests/{iid}/discussions/{discussion}/notes`; `PUT /projects/{id}/merge_requests/{iid}/discussions/{discussion}` |

Use request IID, not its global ID, in MR endpoints. Text positions require `base_sha`, `start_sha`, `head_sha`, `old_path`, `new_path` and old/new line coordinates mapped from the same diff version. Multiline positions additionally require a verified `line_range` and line codes; reject ambiguous ranges instead of guessing. Version metadata and diff limits can leave coverage partial. See [merge requests](https://docs.gitlab.com/api/merge_requests/) and [discussions](https://docs.gitlab.com/api/discussions/).

Line codes use the SHA1 of `new_path` (falling back to `old_path`) plus the raw old/new parser cursors. An added or deleted line has one absent display coordinate, but its raw opposite-side cursor is retained; replacing that cursor with zero produces an incorrect range. This behavior is established by GitLab's [diff parser](https://gitlab.com/gitlab-org/gitlab/-/raw/master/lib/gitlab/diff/parser.rb), [line](https://gitlab.com/gitlab-org/gitlab/-/raw/master/lib/gitlab/diff/line.rb) and [file](https://gitlab.com/gitlab-org/gitlab/-/raw/master/lib/gitlab/diff/file.rb) source. It does not replace live deployment compatibility evidence.

General comments are notes; inline comments create discussions. Keep discussion and note IDs plus replies and provider-supplied resolvable/resolved state. Draft MR creation prefixes the title with `Draft:`. Replies use POST /projects/{id}/merge_requests/{iid}/discussions/{discussion_id}/notes; resolution uses PUT on that discussion with resolved=true, separate authorization and state readback. The script does not approve, bulk-publish Draft Notes or update descriptions. See [notes](https://docs.gitlab.com/api/notes/) and [draft merge requests](https://docs.gitlab.com/user/project/merge_requests/drafts/).

## Permissions and versions

Pinned tree/blob and comparison behavior follows the [repositories API](https://docs.gitlab.com/api/repositories/); pipeline records preserve their SHA and are not agent-run tests. Single notes that are not replyable discussions are not promoted to threads. Missing/unknown capabilities remain explicit. Resolve confirms state by reading the selected discussion after PUT; a failed readback is an unknown outcome, not a failed write to retry.

The saved CLI account needs a project role and credential scope allowed to perform the operation. Traditional token scopes, when used by that login, are `read_api` for reads and `api` for writes. Fine-grained scopes depend on the endpoint and deployment version; do not claim that `api` is always the narrowest available scope. Do not request administrator access or extract the stored credential. See [personal access token scopes](https://docs.gitlab.com/user/profile/personal_access_tokens/) and the [REST API](https://docs.gitlab.com/api/rest/).

Official documentation was researched on 2026-10-08. CLI argument/header handling was inspected with `glab` 1.114.0 and its [API command source](https://gitlab.com/gitlab-org/cli/-/blob/v1.114.0/internal/commands/api/http.go). The CLI owns redirects and authenticated transport; its output does not expose a redirect chain for Python to validate. Fixture tests cover cloud endpoint shapes and safety behavior. They do not establish self-hosted version support or prove a live write; record deployment/version evidence separately before extending that capability.
