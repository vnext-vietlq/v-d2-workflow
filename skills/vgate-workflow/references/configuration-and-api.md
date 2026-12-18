# Configuration and Redmine API

`REDMINE_URL` is the exact HTTPS origin plus optional deployment path, e.g. `https://tickets.example.test/redmine`. `REDMINE_TOKEN` is the personal API key sent only in `X-Redmine-API-Key`. `REDMINE_PROJECT` is an exact identifier or positive project ID, never a display-name search. These are runtime configuration; generation and help require none.

If **any** of the three process variables is present, all three must be nonempty. The process group wins over `--env-file`, without reading that file. Otherwise an explicit absolute external file may supply all three. Files must be outside Git/generated projects, regular and not symlinks. The one exception is the skill's own git-ignored `vgate-workflow/.env`, auto-loaded when no process variable or `--env-file` is given. No current-directory, global or application `.env` discovery. Only `KEY=VALUE`, full-line comments and paired quotes are accepted; duplicate/unknown keys, export syntax and interpolation are rejected. The sample is documentation, not a secret store.

Reject HTTP, userinfo, query/fragment, encoded separators and dot segments in the configured URL. Issue inputs are canonical positive decimal IDs or exact base `/issues/N` URLs with an optional `#note-N`. Do not infer IDs from labels or suffixes. Self-hosted instances and deployment paths are supported. No redirects or fallback hosts; TLS verification stays enabled.

| Capability            | Endpoint and binding                                                                                                                              |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Resolve project       | `GET /projects/{configured-id-or-identifier}.json`; verify returned identity                                                                      |
| Issue/context         | `GET /issues/N.json?include=journals,relations,watchers,children,attachments`; require matching project ID                                        |
| Project issues        | `GET /issues.json` with verified `project_id`, `subproject_id=!*`, `status_id=*`, bounded offset/limit                                            |
| Projects              | `GET /projects.json` with bounded offset/limit                                                                                                    |
| Metadata              | `GET /issue_statuses.json`, `/trackers.json`                                                                                                      |
| Project custom fields | `GET /projects/N.json?include=issue_custom_fields` (Redmine 4.2+); no administrator endpoint fallback                                             |
| Selected attachment   | Require membership in issue attachments, then `GET /attachments/N.json`; download only exact configured base `/attachments/download/N[/filename]` |
| Actor                 | `GET /users/current.json`; retain only positive actor ID. The response can contain an API key and must never be printed whole.                    |
| Publish               | `PUT /issues/N.json` with exactly `{"issue":{"notes":"approved body"}}`; 204 has no response journal ID                                           |

Journals include notes and `details` (`property`, `name`, `old_value`, `new_value`). Keep both, even when notes are empty. Redmine has no separate REST journal pagination contract here. Private notes, time detail and some related data depend on account permissions/plugins/version; missing data is not evidence of absence. Issue creation exists only through [create-issue](create-issue.md) (`POST /issues.json`). Status, progress, the `Merge Request` custom field and time logging are written only by [close-issue](close-issue.md) (`POST /time_entries.json`, then `PUT /issues/N.json`). Do not broaden scope to edit assignee, upload files or set private notes. Reads: `GET /time_entries.json?issue_id=N`, `GET /enumerations/time_entry_activities.json`.

Primary references: [REST authentication](https://www.redmine.org/projects/redmine/wiki/Rest_api), [issues and journals](https://www.redmine.org/projects/redmine/wiki/Rest_Issues), [projects](https://www.redmine.org/projects/redmine/wiki/Rest_Projects), [attachments](https://www.redmine.org/projects/redmine/wiki/Rest_Attachments), [users](https://www.redmine.org/projects/redmine/wiki/Rest_Users). Deployment version, role and markup still require validation on a user-authorized sandbox.
