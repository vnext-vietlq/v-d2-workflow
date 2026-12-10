"""Provider identity and private gh/glab transport for the Forge functions."""

from email.parser import Parser
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib import parse


GENERATED_PROVIDER = 'gitlab'


class ForgeError(Exception):
    """Carry a safe machine-readable workflow failure."""

    def __init__(self, code, message, exit_code=2):
        """Initialize a failure without retaining HTTP responses or credentials.

        @purpose Keep CLI diagnostics independent from transport implementation.
        @param code Stable error identifier.
        @param message Safe human-readable diagnostic.
        @param exit_code Contract exit status.
        """
        super().__init__(message)
        self.code, self.message, self.exit_code = code, message, exit_code


def _require_generated_provider(provider):
    """Reject identities outside the provider selected for this installed skill.

    @purpose Keep generated workflows bound to their provider before any CLI activity.
    @param provider Provider from explicit input, project configuration or repository identity.
    @throws ForgeError When a generated provider binding conflicts with the candidate.
    """
    if GENERATED_PROVIDER is not None and provider != GENERATED_PROVIDER:
        raise ForgeError('CONFIG_CONFLICT', 'This installed Forge skill supports only ' + GENERATED_PROVIDER
                         + '; regenerate the skill to use another provider.', 2)


def redact(value, token=None):
    """Remove credentials from text and recursively from JSON-compatible values.

    @purpose Prevent accidental credential disclosure in CLI diagnostics.
    @param value Text or JSON-compatible diagnostic to sanitize.
    @param token Optional literal to remove instead of known process token values.
    @returns Sanitized value of the same JSON shape.
    """
    if isinstance(value, dict):
        return {redact(key, token): redact(item, token) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item, token) for item in value]
    if not isinstance(value, str):
        return value
    tokens = ([token] if token is not None else [os.environ.get(key, '') for key in
              ('GH_TOKEN', 'GITHUB_TOKEN', 'GH_ENTERPRISE_TOKEN', 'GITHUB_ENTERPRISE_TOKEN',
               'GITLAB_TOKEN', 'GITLAB_ACCESS_TOKEN', 'OAUTH_TOKEN', 'OAUTH2_REFRESH_TOKEN',
               'JOB_TOKEN', 'CI_JOB_TOKEN', 'GIT_ACCESS_TOKEN')])
    for secret in tokens:
        if secret:
            value = value.replace(secret, '[REDACTED]')
    value = re.sub(r'(https?://)[^/@\s]+@', r'\1[REDACTED]@', value)
    value = re.sub(r'(?i)(authorization|private-token)(\s*[:=]\s*)[^\r\n]+',
                   r'\1\2[REDACTED]', value)
    return re.sub(r'\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|glpat-[A-Za-z0-9_-]+)',
                  '[REDACTED]', value)


def git(args, cwd, check=True):
    """Run a local Git command directly without shell interpretation.

    @purpose Share a safe subprocess boundary across context and draft commands.
    @param args Git arguments as separate strings, including option terminators.
    @param cwd Repository working directory.
    @param check False only for optional local probes; suppresses nonzero status.
    @returns Raw stdout, preserving NUL separators and trailing newlines.
    @throws ForgeError On missing Git, timeout or checked Git failure.
    """
    try:
        result = subprocess.run(['git', *args], cwd=cwd,
                                capture_output=True, encoding='utf-8', errors='replace',
                                timeout=30, check=False, shell=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ForgeError('GIT_FAILED', 'Git could not run; verify Git is installed and on PATH.') from exc
    if result.returncode and check:
        raise ForgeError('GIT_FAILED', 'Git failed: ' + redact(result.stderr.strip()))
    return result.stdout if result.returncode == 0 else ''


def _url_identity(value, allow_ssh=True):
    """Parse repository locations before token access.

    @purpose Normalize HTTPS and SSH locations without trusting hostname substrings.
    @param value Repository or request location.
    @param allow_ssh Whether clone URL forms are accepted.
    @returns Parsed host, path, SSH flag and optional request number/provider.
    @throws ForgeError On credentials, unsafe syntax or incomplete repository paths.
    """
    if not isinstance(value, str) or not value or re.search(r'[\s\\\x00-\x1f]', value):
        raise ForgeError('INVALID_REPOSITORY', 'A safe repository URL is required.')
    scp = re.fullmatch(r'([^/@:]+)@([^/:]+):(.+)', value) if allow_ssh else None
    if scp:
        value = 'ssh://' + scp[1] + '@' + scp[2] + '/' + scp[3]
    try:
        parsed = parse.urlsplit(value)
        ssh = parsed.scheme == 'ssh' and allow_ssh
        if parsed.scheme != 'https' and not ssh:
            raise ValueError('scheme')
        if not parsed.hostname or parsed.password is not None or (parsed.username and not ssh):
            raise ValueError('credentials')
        if parsed.query or parsed.fragment:
            raise ValueError('query')
        port = parsed.port
        host = parsed.hostname.lower()
        if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', host):
            raise ValueError('host')
        authority = host + (':' + str(port) if port and port != (22 if ssh else 443) else '')
        if ssh and port:
            authority = host  # SSH service ports do not identify the web origin.
        path = parse.unquote(parsed.path).strip('/')
        if any(part in ('', '.', '..') for part in path.split('/')) or re.search(r'[\s\\?#\x00-\x1f]', path):
            raise ValueError('path')
    except ValueError as exc:
        raise ForgeError('INVALID_REPOSITORY', 'Use an HTTPS web URL or SSH clone URL without credentials, query or fragment.') from exc
    number, provider = None, None
    # Accept the legacy `/merge_requests/N` form and browser tab suffixes such as `/diffs`.
    match = re.fullmatch(r'(.+?)(?:/-)?/merge_requests/([1-9][0-9]*)(?:/[a-z_]+)?', path)
    if match:
        path, number, provider = match[1], int(match[2]), 'gitlab'
    else:
        match = re.fullmatch(r'([^/]+/[^/]+)/pull/([1-9][0-9]*)', path)
        if match:
            path, number, provider = match[1], int(match[2]), 'github'
    path = path[:-4] if path.endswith('.git') else path
    if len(path.split('/')) < 2 or not path.split('/')[-1]:
        raise ForgeError('INVALID_REPOSITORY', 'Repository must contain namespace and project.')
    return {'host': authority, 'path': path, 'ssh': ssh, 'number': number, 'provider': provider}


def self_hosted_gitlab_hosts():
    """Return GitLab hosts the user opted into through FORGE_GITLAB_HOSTS.

    @purpose Let the wrapper reach a self-hosted GitLab without hard-coding its host.
    @returns Lower-cased bare hostnames from the comma-separated variable.
    """
    return {h.strip().lower() for h in os.environ.get('FORGE_GITLAB_HOSTS', '').split(',')
            if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]*', h.strip())}


def resolve_repository(args, cwd):
    """Resolve repository/provider sources and reject conflicts before HTTP.

    @purpose Bind operations to the selected Git remote or explicit URL without environment setup.
    @param args Namespace containing repository, provider, request and remote.
    @param cwd Directory used for manifest and optional Git remote discovery.
    @returns Provider, host, path, web_url, api_base and optional request identity.
    @throws ForgeError On invalid configuration, conflicting identity sources or a generated-provider mismatch.
    """
    cwd = Path(cwd).resolve()
    configured = None
    for directory in (cwd, *cwd.parents):
        manifest = directory / 'frontend-bootstrap.json'
        if manifest.is_file():
            try:
                data = json.loads(manifest.read_text(encoding='utf-8'))
                configured = data['options']['gitProvider']
            except (OSError, ValueError, KeyError, TypeError) as exc:
                raise ForgeError('INVALID_CONFIG', 'Manifest must contain options.gitProvider.') from exc
            break
    provider_arg = getattr(args, 'provider', None)
    for candidate in (configured, provider_arg):
        if candidate is not None and candidate not in ('github', 'gitlab'):
            raise ForgeError('INVALID_CONFIG', 'Provider must be github or gitlab.')
        if candidate is not None:
            _require_generated_provider(candidate)
    if configured and provider_arg and configured != provider_arg:
        raise ForgeError('CONFIG_CONFLICT', 'Explicit provider conflicts with the bootstrap manifest.')
    locations = []
    explicit = getattr(args, 'repository', None)
    if explicit:
        locations.append(('repository', _url_identity(explicit)))
    remote = getattr(args, 'remote', None) or 'origin'
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]*', remote):
        raise ForgeError('INVALID_CONFIG', 'Remote name is invalid.')
    remote_url = git(['remote', 'get-url', '--', remote], cwd, check=False).strip()
    operation = getattr(args, 'operation', None)
    explicit_review = operation not in (None, 'prepare-pr', 'create-pr', 'inspect-repository') and (
        explicit or (getattr(args, 'request', None) and not str(args.request).isdigit()))
    if remote_url and not explicit_review:
        locations.append(('remote', _url_identity(remote_url)))
    request_arg = getattr(args, 'request', None)
    number = None
    if request_arg is not None:
        if re.fullmatch(r'[1-9][0-9]*', str(request_arg)):
            number = int(request_arg)
        else:
            req = _url_identity(str(request_arg), allow_ssh=False)
            if not req['number']:
                raise ForgeError('INVALID_REQUEST', 'Request must be a positive number or PR/MR URL.')
            number = req['number']
            locations.append(('request', req))
    if not locations:
        if operation == 'collect-review-context' and getattr(args, 'mode', None) in ('working-tree', 'staged', 'commit', 'branch'):
            return None
        raise ForgeError('MISSING_REPOSITORY', 'Configure a Git remote or provide --repository or a PR/MR URL through --request.')
    chosen = locations[0][1]
    # An SSH alias is only usable with an explicit web repository identity.
    if chosen['ssh'] and '.' not in chosen['host']:
        raise ForgeError('INVALID_REPOSITORY', 'SSH aliases require an explicit HTTPS repository URL.')
    cloud = {'github.com': 'github', 'gitlab.com': 'gitlab'}
    provider = provider_arg or configured or chosen['provider'] or cloud.get(chosen['host'])
    if not provider:
        raise ForgeError('MISSING_PROVIDER', 'Custom hosts require an explicit provider.')
    _require_generated_provider(provider)
    for source, candidate in locations:
        same_path = candidate['path'].casefold() == chosen['path'].casefold() if provider == 'github' else candidate['path'] == chosen['path']
        alias = (source == 'remote' and candidate['ssh'] and '.' not in candidate['host']
                 and not chosen['ssh'] and bool(explicit))
        if not same_path or (candidate['host'] != chosen['host'] and not alias):
            raise ForgeError('CONFIG_CONFLICT', 'Repository, request and remote identities disagree.')
        observed_provider = candidate['provider'] or cloud.get(candidate['host'])
        if observed_provider and observed_provider != provider:
            raise ForgeError('CONFIG_CONFLICT', 'Provider conflicts with a repository or request host.')
        if candidate['number'] and number and candidate['number'] != number:
            raise ForgeError('CONFIG_CONFLICT', 'Request numbers disagree.')
    if provider == 'github' and len(chosen['path'].split('/')) != 2:
        raise ForgeError('INVALID_REPOSITORY', 'GitHub requires exactly owner/repository.')
    # API identity is derived metadata for drafts/receipts, never a user override.
    api_base = ('https://api.github.com' if provider == 'github' and chosen['host'] == 'github.com'
                else 'https://' + chosen['host'] + ('/api/v3' if provider == 'github' else '/api/v4'))
    repository_path = chosen['path']
    web_url = 'https://' + chosen['host'] + '/' + chosen['path']
    number = number or chosen['number']
    request_info = None if number is None else {'number': number, 'url': web_url + ('/pull/' if provider == 'github' else '/-/merge_requests/') + str(number)}
    return {'provider': provider, 'host': chosen['host'], 'path': repository_path,
            'web_url': web_url, 'api_base': api_base, 'request': request_info}


def _object(value, label):
    """Require an API object rather than silently accepting malformed data.

    @purpose Keep partial/error responses out of duplicate and revision decisions.
    @param value Parsed API JSON.
    @param label Safe diagnostic label.
    @returns The validated dictionary.
    @throws ForgeError When the response is not an object.
    """
    if not isinstance(value, dict):
        raise ForgeError('INVALID_RESPONSE', label + ' response must be an object.', 6)
    return value


def _sha(value):
    """Validate immutable commit identifiers.

    @purpose Reject unfinished or malformed remote revision data.
    @param value Candidate SHA from API metadata.
    @returns Valid SHA string.
    @throws ForgeError If the revision is not yet available.
    """
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-fA-F]{40,64}', value):
        raise ForgeError('REVISION_UNAVAILABLE', 'Remote revision is incomplete; collect again later.', 6)
    return value


class Provider:
    """Private CLI adapter for GitHub.com, GitLab.com and opted-in self-hosted GitLab (FORGE_GITLAB_HOSTS)."""

    def __init__(self, repo, environ=None, *, cwd=None):
        """Bind transport to a resolved identity without accessing credentials.

        @purpose Allow offline inspection and draft commands without authentication.
        @param repo Canonical repository returned by resolve_repository.
        @param environ Optional process environment mapping.
        @param cwd Project directory for every CLI probe and request; defaults to current directory.
        @throws ForgeError If provider binding or cloud API origin does not match the repository.
        """
        _require_generated_provider(repo['provider'])
        self.repo = repo
        self.provider = repo['provider']
        self.environ = os.environ if environ is None else environ
        self.cwd = Path(cwd if cwd is not None else '.').resolve()
        self.api_base = repo['api_base'].rstrip('/')
        self.cli = 'gh' if self.provider == 'github' else 'glab'
        self._cli_ready = False
        self._authenticated = False
        if (self.provider == 'github' and repo['host'] == 'github.com' and self.api_base != 'https://api.github.com'
                or self.provider == 'gitlab' and repo['host'] == 'gitlab.com' and self.api_base != 'https://gitlab.com/api/v4'):
            raise ForgeError('INVALID_API_BASE', 'Cloud repository identity requires the official HTTPS API origin and path.')

    def _cli_env(self):
        """Build a noninteractive environment using only CLI-managed credentials.

        @purpose Suppress debug and auth-state overrides while preserving the CLI's saved config directory.
        @returns Child environment with native saved-session authentication.
        """
        removed = {'GH_TOKEN', 'GITHUB_TOKEN', 'GH_ENTERPRISE_TOKEN', 'GITHUB_ENTERPRISE_TOKEN',
                   'GITLAB_TOKEN', 'GITLAB_ACCESS_TOKEN', 'OAUTH_TOKEN', 'CI_JOB_TOKEN',
                   'GLAB_IS_OAUTH2', 'OAUTH2_REFRESH_TOKEN', 'OAUTH2_EXPIRY_DATE', 'JOB_TOKEN',
                   'GLAB_ENABLE_CI_AUTOLOGIN',
                   'GIT_ACCESS_TOKEN', 'GIT_API_BASE_URL', 'GH_HOST', 'GH_REPO', 'GITLAB_HOST',
                   'GITLAB_API_HOST', 'GITLAB_API_PROTOCOL', 'GH_DEBUG', 'GLAB_DEBUG',
                   'GLAB_DEBUG_HTTP', 'DEBUG', 'GIT_TRACE', 'GIT_TRACE_CURL', 'GIT_CURL_VERBOSE',
                   'GITLAB_SKIP_TLS_VERIFY', 'GITLAB_SUBFOLDER', 'GH_HTTP_UNIX_SOCKET',
                   'CLICOLOR_FORCE', 'GH_FORCE_TTY', 'FORCE_COLOR'}
        env = {key: value for key, value in self.environ.items() if key.upper() not in removed}
        env.update({'GH_PROMPT_DISABLED': '1', 'GLAB_NO_PROMPT': 'true', 'NO_PROMPT': '1',
                    'GH_NO_UPDATE_NOTIFIER': '1', 'GH_NO_EXTENSION_UPDATE_NOTIFIER': '1',
                    'GLAB_CHECK_UPDATE': 'false', 'GLAB_SEND_TELEMETRY': 'false', 'NO_COLOR': '1', 'CLICOLOR': '0',
                    'GH_PAGER': 'cat', 'GLAB_PAGER': 'cat', 'PAGER': 'cat', 'TERM': 'dumb'})
        return env

    def _ensure_cli(self):
        """Check local CLI capabilities before any authenticated request.

        @purpose Fail before writes when the provider CLI is unavailable or incompatible.
        @throws ForgeError If version/help probes cannot run or required flags are absent.
        """
        if self._cli_ready:
            return
        install_url = 'https://cli.github.com/' if self.provider == 'github' else 'https://docs.gitlab.com/cli/#install-the-cli'
        unavailable_message = (self.cli + ' could not be verified for ' + self.repo['host'] + '. '
                               'Check ' + self.cli + ' on PATH with `' + self.cli + ' --version`. '
                               'If ' + self.cli + ' is not installed, install it from ' + install_url + ' and retry.')
        for args in ([self.cli, '--version'], [self.cli, 'api', '--help']):
            try:
                result = subprocess.run(args, cwd=self.cwd, capture_output=True,
                                        encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL,
                                        env=self._cli_env(), timeout=15, check=False, shell=False)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise ForgeError('CLI_UNAVAILABLE', unavailable_message, 7) from exc
            if result.returncode:
                raise ForgeError('CLI_UNAVAILABLE', unavailable_message, 7)
            if args[-1] == '--help' and not all(flag in result.stdout for flag in ('--hostname', '--method', '--include', '--input')):
                raise ForgeError('UNSUPPORTED', self.cli + ' api lacks required flags; update the CLI before continuing.', 7)
        self._check_cli_config()
        self._cli_ready = True

    def _check_cli_config(self):
        """Probe only nonsecret CLI settings that can redirect cloud traffic.

        @purpose Reject alternate API origins and disabled TLS before using saved login.
        @throws ForgeError On unsupported transport settings or unreadable configuration.
        """
        allowed = ({'http_unix_socket': {''}} if self.provider == 'github' else
                   {'api_host': {'', 'gitlab.com', *self_hosted_gitlab_hosts()}, 'api_protocol': {'', 'https'},
                    'skip_tls_verify': {'', 'false', '0'}, 'subfolder': {''}})
        for key, values in allowed.items():
            args = [self.cli, 'config', 'get', key]
            if self.provider == 'gitlab':
                args += ['--host', self.repo['host']]
            try:
                result = subprocess.run(args, cwd=self.cwd, capture_output=True, encoding='utf-8', errors='replace',
                                        stdin=subprocess.DEVNULL, env=self._cli_env(), timeout=15,
                                        check=False, shell=False)
            except (OSError, subprocess.TimeoutExpired) as exc:
                install_url = 'https://cli.github.com/' if self.provider == 'github' else 'https://docs.gitlab.com/cli/#install-the-cli'
                message = (self.cli + ' transport settings could not be checked. Verify ' + self.cli
                           + ' on PATH with `' + self.cli + ' --version`. If ' + self.cli
                           + ' is not installed, install it from ' + install_url + ' and retry.')
                raise ForgeError('CLI_UNAVAILABLE', message, 7) from exc
            missing = (self.provider == 'github' and result.returncode == 1 and not result.stdout.strip()
                       and 'could not find key "http_unix_socket"' in result.stderr.lower())
            if result.returncode and not missing:
                raise ForgeError('UNSUPPORTED', 'CLI transport configuration could not be verified; inspect its nonsecret settings.', 7)
            if result.stdout.strip().lower() not in values:
                raise ForgeError('UNSUPPORTED', 'CLI custom API hosts, insecure TLS, deployment subpaths and sockets are unsupported.', 7)

    def _response(self, stdout):
        """Parse one CLI --include status/header block and its JSON body text.

        @purpose Separate trusted status metadata from untrusted CLI diagnostics.
        @param stdout Captured CLI standard output, never a debug stream.
        @returns HTTP status, case-insensitive headers and undecoded body text.
        @throws ValueError If the response is oversized, missing or malformed.
        """
        if not isinstance(stdout, str) or len(stdout.encode('utf-8')) > 32 * 1024 * 1024:
            raise ValueError('response size')
        normalized = stdout.replace('\r\n', '\n')
        block, separator, body = normalized.partition('\n\n')
        lines = block.split('\n')
        status = re.fullmatch(r'HTTP/\d(?:\.\d)?\s+([1-5][0-9]{2})(?:\s+[^\n]*)?', lines[0])
        if not separator or not status or any(not re.fullmatch(r'[^\s:]+:\s*[^\n]*', line) for line in lines[1:]):
            raise ValueError('missing response headers')
        return int(status[1]), Parser().parsestr('\n'.join(lines[1:]) + '\n\n'), body

    @property
    def project_path(self):
        """Return the API project prefix with namespace-safe encoding.

        @purpose Reuse the canonical project boundary for every endpoint.
        @returns API-relative path with leading slash.
        """
        if self.provider == 'github':
            return '/repos/' + '/'.join(parse.quote(part, safe='') for part in self.repo['path'].split('/'))
        return '/projects/' + parse.quote(self.repo['path'], safe='')

    def _url(self, path):
        """Validate an endpoint or pagination link before CLI authentication.

        @purpose Restrict wrapper-controlled destinations to the HTTPS API origin.
        @param path Relative API path or complete URL from a provider response.
        @returns Validated absolute URL.
        @throws ForgeError On origin changes, credentials or traversal.
        """
        url = path if '://' in path else self.api_base + '/' + path.lstrip('/')
        try:
            parsed, base = parse.urlsplit(url), parse.urlsplit(self.api_base)
            same_origin = (parsed.scheme, parsed.hostname, parsed.port or 443) == (base.scheme, base.hostname, base.port or 443)
            if (not same_origin or parsed.scheme != 'https' or parsed.username or parsed.password or parsed.fragment
                    or not parsed.path.startswith(base.path.rstrip('/') + '/')
                    or '..' in parse.unquote(parsed.path).split('/') or re.search(r'[\s\\]', url)):
                raise ValueError('origin')
        except ValueError as exc:
            raise ForgeError('UNSAFE_URL', 'API endpoint or pagination escaped the configured origin.', 2) from exc
        return url

    def _request(self, method, path, payload=None, *, read_only=False):
        """Invoke the bound provider CLI for an explicit API operation.

        @purpose Retry only reads at the wrapper level and preserve unknown writes.
        @param method GET, POST or PUT. @param read_only Internal GraphQL query effect.
        @param path Validated provider path.
        @param payload Prepared JSON body sent on stdin, never in command arguments.
        @returns Parsed JSON and response headers.
        @throws ForgeError For missing CLI/auth, API failures or unknown writes.
        """
        url = self._url(path)
        if self.repo['host'] not in ('github.com', 'gitlab.com') and not (
                self.provider == 'gitlab' and self.repo['host'] in self_hosted_gitlab_hosts()):
            raise ForgeError('UNSUPPORTED', 'Self-hosted deployments are enabled only for hosts listed in FORGE_GITLAB_HOSTS (GitLab).', 7)
        if method not in ('GET', 'POST', 'PUT'):
            raise ForgeError('INVALID_INPUT', 'Unsupported internal HTTP method.')
        writing = method != 'GET' and not read_only
        self._ensure_cli()
        parsed, base = parse.urlsplit(url), parse.urlsplit(self.api_base)
        endpoint = parsed.path[len(base.path):].lstrip('/')
        if parsed.query:
            endpoint += '?' + parsed.query
        if endpoint.startswith('-') or re.search(r'[{}]|:(?:branch|fullpath|group|id|namespace|repo|user|username)\b', endpoint):
            raise ForgeError('UNSAFE_URL', 'API endpoint contains CLI option or placeholder syntax.', 2)
        args = [self.cli, 'api', endpoint, '--hostname', self.repo['host'],
                '--method', method, '--include', '--header', 'Content-Type: application/json']
        if self.provider == 'github':
            args += ['--header', 'Accept: application/vnd.github+json', '--header', 'X-GitHub-Api-Version: 2022-11-28']
        body = ''
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False)
            args += ['--input', '-']
        provider_name = 'GitHub' if self.provider == 'github' else 'GitLab'
        auth_message = (provider_name + ' login for ' + self.repo['host'] + ' is unavailable. '
                        'In your own terminal, run `' + self.cli + ' auth login --hostname '
                        + self.repo['host'] + '`, then retry this operation.')
        attempts = 0
        while True:
            try:
                result = subprocess.run(args, cwd=self.cwd, input=body, capture_output=True, encoding='utf-8',
                                        errors='replace', env=self._cli_env(), timeout=30,
                                        check=False, shell=False)
            except (OSError, subprocess.TimeoutExpired) as exc:
                if writing:
                    raise ForgeError('UNKNOWN_OUTCOME', 'CLI mutation outcome was not confirmed; reconcile before retry.', 9) from exc
                if attempts < 2:
                    attempts += 1
                    time.sleep(0.25 * attempts)
                    continue
                raise ForgeError('TEMPORARY_READ', 'CLI read failed; verify runtime and connectivity before collecting again.', 6) from exc
            try:
                status, response_headers, raw = self._response(result.stdout)
            except ValueError as exc:
                if writing:
                    raise ForgeError('UNKNOWN_OUTCOME', 'CLI mutation response was not confirmed; reconcile before retry.', 9) from exc
                auth_failure = (result.returncode == 4 and self.provider == 'github' or
                                self.provider == 'gitlab' and result.returncode and
                                re.search(r'failed to read the (?:access token|job token|OAuth2 refresh token) for|'
                                          r'OAuth2 authentication is configured for .+ but no access or refresh token was found',
                                          result.stderr, re.I))
                if auth_failure:
                    raise ForgeError('AUTH_REQUIRED', auth_message, 3) from exc
                raise ForgeError('CLI_READ_FAILED', 'CLI returned no valid API response; verify its saved login and connectivity.', 6) from exc
            limited = status == 429 or status == 403 and (response_headers.get('Retry-After') or response_headers.get('X-RateLimit-Remaining') == '0')
            temporary = limited or status >= 500
            if not writing and temporary and attempts < 2:
                wait = response_headers.get('Retry-After')
                if wait is None and response_headers.get('X-RateLimit-Reset'):
                    try:
                        wait = str(max(0, float(response_headers['X-RateLimit-Reset']) - time.time()))
                    except ValueError:
                        wait = '3'
                try:
                    delay = float(wait) if wait is not None else 0.25 * (2 ** attempts)
                except ValueError:
                    delay = 3
                if 0 <= delay <= 2:
                    attempts += 1
                    time.sleep(delay)
                    continue
            if writing and (status < 200 or status >= 500 or status == 408 or 300 <= status < 400
                                     or 200 <= status < 300 and result.returncode):
                raise ForgeError('UNKNOWN_OUTCOME', 'CLI did not confirm mutation outcome; reconcile before retry.', 9)
            if temporary:
                raise ForgeError('RATE_LIMITED' if writing else 'TEMPORARY_READ', 'Provider is temporarily unavailable or rate limited.', 6)
            if not 200 <= status < 300:
                code, message, exit_code = {
                    400: ('INVALID_INPUT', 'Provider rejected the request input.', 2),
                    401: ('AUTH_REQUIRED', auth_message, 3),
                    403: ('PERMISSION_DENIED', 'Provider denied access.', 3),
                    404: ('INACCESSIBLE', 'Resource is missing or inaccessible to the signed-in account.', 4),
                    409: ('STALE_REVISION', 'Provider state changed; refresh context.', 5),
                    422: ('INVALID_INPUT', 'Provider validation failed; review the prepared input.', 2),
                }.get(status, ('HTTP_ERROR', 'Provider returned HTTP ' + str(status) + '.', 6))
                raise ForgeError(code, message, exit_code)
            try:
                if result.returncode:
                    raise ValueError('CLI unsuccessful')
                return json.loads(raw), response_headers
            except ValueError as exc:
                if writing:
                    raise ForgeError('UNKNOWN_OUTCOME', 'CLI mutation JSON could not be validated; reconcile before retry.', 9) from exc
                raise ForgeError('INVALID_RESPONSE', 'CLI read returned invalid JSON or exited unsuccessfully.', 6) from exc

    def _get(self, path):
        """Read one API resource.

        @purpose Keep endpoint access private to the provider adapter.
        @param path API endpoint.
        @returns Parsed JSON.
        @throws ForgeError On unsuccessful reads.
        """
        return self._request('GET', path)[0]

    def _post(self, path, payload):
        """Invoke one mutation after CLI identity preflight, without wrapper retry.

        @purpose Keep write authorization and journaling in the workflow owner.
        @param path API endpoint.
        @param payload Explicit prepared JSON body.
        @returns Parsed response JSON.
        @throws ForgeError On failed or unknown mutation outcomes.
        """
        if not self._authenticated:
            self.current_user()
        return self._request('POST', path, payload)[0]

    def _pages(self, path):
        """Exhaust API pagination with origin, loop and schema guards.

        @purpose Never interpret partial or failed duplicate lookups as empty.
        @param path Collection API endpoint with optional query parameters.
        @returns Complete list of API objects.
        @throws ForgeError On malformed/incomplete pagination or any read failure.
        """
        url = self._url(path)
        split = parse.urlsplit(url)
        query = dict(parse.parse_qsl(split.query))
        query['per_page'] = '100'
        url = parse.urlunsplit(split._replace(query=parse.urlencode(query)))
        result, seen, total_bytes = [], set(), 0
        while url:
            url = self._url(url)
            if url in seen or len(seen) >= 1000:
                raise ForgeError('INCOMPLETE_PAGINATION', 'API pagination repeated or exceeded its safe bound.', 6)
            seen.add(url)
            data, headers = self._request('GET', url)
            if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
                raise ForgeError('INVALID_RESPONSE', 'Paginated API response must be a list of objects.', 6)
            result.extend(data)
            total_bytes += len(json.dumps(data).encode('utf-8'))
            if len(result) > 100000 or total_bytes > 32 * 1024 * 1024:
                raise ForgeError('INCOMPLETE_PAGINATION', 'API collection exceeded its item or byte budget.', 6)
            link_header = headers.get('Link', '')
            all_links = re.findall(r'<([^>]+)>\s*;\s*rel=["\']?([a-z ]+)["\']?', link_header, re.I)
            if link_header and not all_links:
                raise ForgeError('INCOMPLETE_PAGINATION', 'API returned malformed pagination links.', 6)
            for linked_url, _ in all_links:
                self._url(parse.urljoin(url, linked_url))
            links = [linked_url for linked_url, relation in all_links if 'next' in relation.split()]
            if len(links) > 1:
                raise ForgeError('INCOMPLETE_PAGINATION', 'API returned ambiguous pagination.', 6)
            next_page = headers.get('X-Next-Page', '')
            if links:
                url = self._url(parse.urljoin(url, links[0]))
            elif next_page:
                if not re.fullmatch(r'[1-9][0-9]*', next_page):
                    raise ForgeError('INCOMPLETE_PAGINATION', 'API returned an invalid next page.', 6)
                split = parse.urlsplit(url)
                query = dict(parse.parse_qsl(split.query))
                query['page'] = next_page
                url = parse.urlunsplit(split._replace(query=parse.urlencode(query)))
            else:
                url = None
        return result

    def _request_path(self, number):
        """Build a request endpoint from a validated number.

        @purpose Prevent request identifiers from becoming arbitrary URL paths.
        @param number Positive pull request number or merge request IID.
        @returns API-relative request path.
        @throws ForgeError On invalid request identifiers.
        """
        if isinstance(number, bool) or not re.fullmatch(r'[1-9][0-9]*', str(number)):
            raise ForgeError('INVALID_REQUEST', 'Request number must be positive.')
        return self.project_path + ('/pulls/' if self.provider == 'github' else '/merge_requests/') + str(number)

    def request_metadata(self, number):
        """Read immutable revision and source/target identities for a PR/MR.

        @purpose Anchor context and write preflight to the same provider snapshot.
        @param number Pull request number or merge request IID.
        @returns Normalized revision, branch, repository and state information.
        @throws ForgeError On malformed metadata, unavailable diffs or identity drift.
        """
        path = self._request_path(number)
        data = _object(self._get(path), 'Request')
        try:
            if self.provider == 'github':
                if data['number'] != int(number):
                    raise KeyError('number')
                base, head = _object(data['base'], 'Base'), _object(data['head'], 'Head')
                if not all(isinstance(value, str) and value for value in (base['ref'], head['ref'])) or data['state'] not in ('open', 'closed'):
                    raise KeyError('branches or state')
                target = base['repo']['full_name']
                if target.casefold() != self.repo['path'].casefold():
                    raise ForgeError('CONFIG_CONFLICT', 'Request target repository does not match the configured repository.')
                return {'base_sha': _sha(base['sha']), 'head_sha': _sha(head['sha']),
                        'source_branch': head['ref'], 'target_branch': base['ref'],
                        'source_repository': (head.get('repo') or {}).get('full_name'),
                        'target_repository': target, 'state': data['state'],
                        'changed_files': data.get('changed_files'), 'commit_count': data.get('commits'),
                        'title': data.get('title', ''), 'body': data.get('body') or ''}
            if data['iid'] != int(number) or data['project_id'] != data['target_project_id']:
                raise KeyError('iid/project')
            if (not all(isinstance(data[key], int) and not isinstance(data[key], bool) and data[key] > 0 for key in ('project_id', 'source_project_id', 'target_project_id'))
                    or not all(isinstance(data[key], str) and data[key] for key in ('source_branch', 'target_branch'))
                    or data['state'] not in ('opened', 'closed', 'merged', 'locked')):
                raise KeyError('project identity, branches or state')
            refs = _object(data['diff_refs'], 'Diff refs')
            revision = {'base_sha': _sha(refs['base_sha']), 'head_sha': _sha(refs['head_sha']),
                        'start_sha': _sha(refs['start_sha']), 'source_branch': data['source_branch'],
                        'target_branch': data['target_branch'], 'state': data['state'],
                        'source_repository': str(data['source_project_id']),
                        'target_repository': str(data['target_project_id']),
                        'source_project_id': data['source_project_id'], 'target_project_id': data['target_project_id'],
                        'title': data.get('title', ''), 'body': data.get('description') or ''}
            versions = self._pages(path + '/versions')
            matching = [version for version in versions
                        if version.get('base_commit_sha') == revision['base_sha']
                        and version.get('head_commit_sha') == revision['head_sha']
                        and version.get('start_commit_sha') == revision['start_sha']]
            if not matching or any(not isinstance(version.get('id'), int) for version in matching):
                raise ForgeError('REVISION_UNAVAILABLE', 'No diff version matches the merge request revision; collect again later.', 6)
            revision['diff_version'] = max(version['id'] for version in matching)
            return revision
        except (KeyError, TypeError, AttributeError) as exc:
            raise ForgeError('INVALID_RESPONSE', 'Request metadata is incomplete or inconsistent.', 6) from exc

    def collect_request_context(self, number):
        """Collect a coherent provider snapshot with explicit diff limitations.

        @purpose Prevent review hunks from different revisions being combined.
        @param number Pull request number or merge request IID.
        @returns Request context, files, commits, revisions and coverage.
        @throws ForgeError On repeated revision drift or failed provider reads.
        """
        path = self._request_path(number)
        for attempt in range(2):
            before = self.request_metadata(number)
            reasons, missing = [], []
            if self.provider == 'github':
                raw_files = self._pages(path + '/files')
                if before['changed_files'] is None:
                    reasons.append('Provider omitted total changed file count.')
                elif before['changed_files'] != len(raw_files):
                    reasons.append('Returned files differ from the provider changed-file count.')
                if len(raw_files) >= 3000:
                    reasons.append('GitHub file endpoint has a 3000-file limit.')
            else:
                version = _object(self._get(path + '/versions/' + str(before['diff_version'])), 'Diff version')
                if (version.get('id') != before['diff_version'] or version.get('base_commit_sha') != before['base_sha']
                        or version.get('head_commit_sha') != before['head_sha'] or version.get('start_commit_sha') != before['start_sha']):
                    raise ForgeError('STALE_REVISION', 'Pinned diff version no longer matches request metadata.', 5)
                raw_files = version.get('diffs')
                if not isinstance(raw_files, list) or not all(isinstance(item, dict) for item in raw_files):
                    raise ForgeError('INVALID_RESPONSE', 'Version diffs are missing or malformed.', 6)
                if version.get('state') != 'collected':
                    reasons.append('GitLab diff state is incomplete or unknown.')
                if str(version.get('real_size', '')) != str(len(raw_files)):
                    reasons.append('GitLab version size differs from returned diffs or is unknown.')
            files = []
            for item in raw_files:
                if self.provider == 'github':
                    new_path = item.get('filename')
                    old_path = item.get('previous_filename') or new_path
                    status = {'removed': 'deleted'}.get(item.get('status'), item.get('status'))
                    patch = item.get('patch')
                else:
                    old_path, new_path, patch = item.get('old_path'), item.get('new_path'), item.get('diff')
                    status = 'renamed' if item.get('renamed_file') else 'added' if item.get('new_file') else 'deleted' if item.get('deleted_file') else 'modified'
                if not isinstance(old_path, str) or not isinstance(new_path, str) or not old_path or not new_path:
                    raise ForgeError('INVALID_RESPONSE', 'Diff response contains a missing file path.', 6)
                binary = isinstance(patch, str) and ('GIT binary patch' in patch or patch.startswith('Binary files '))
                complete = _complete_patch(patch) and not binary and not item.get('collapsed') and not item.get('too_large')
                if self.provider == 'github' and complete:
                    additions = sum(line.startswith('+') and not line.startswith('+++ ') for line in patch.splitlines())
                    deletions = sum(line.startswith('-') and not line.startswith('--- ') for line in patch.splitlines())
                    if item.get('additions') != additions or item.get('deletions') != deletions:
                        complete = False
                if not complete:
                    missing.append(new_path)
                files.append({'old_path': old_path, 'new_path': new_path, 'status': status,
                              'patch': patch if isinstance(patch, str) else None, 'binary': binary,
                              'patch_complete': complete})
            raw_commits = self._pages(path + '/commits')
            if self.provider == 'github' and (before['commit_count'] != len(raw_commits) or len(raw_commits) >= 250):
                reasons.append('GitHub commit list is capped at 250 or differs from the provider count.')
            commits = []
            for commit in raw_commits:
                detail = _object(commit.get('commit'), 'Commit') if self.provider == 'github' else commit
                commits.append({'sha': _sha(commit.get('sha') if self.provider == 'github' else commit.get('id')),
                                'message': detail.get('message', '')})
            after = self.request_metadata(number)
            if before != after:
                if attempt == 0:
                    continue
                raise ForgeError('STALE_REVISION', 'Request changed during collection; review a fresh snapshot.', 5)
            if missing:
                reasons.append('Some files are binary, collapsed, too large, truncated or lack verified hunks.')
            request_info = {'number': int(number), 'url': self.repo['web_url'] + ('/pull/' if self.provider == 'github' else '/-/merge_requests/') + str(number)}
            return {'mode': 'request', 'provider': self.provider, 'repository': self.repo,
                    'request': request_info, 'revision': before,
                    'coverage': {'status': 'partial' if reasons else 'complete', 'reasons': reasons, 'missing_files': missing},
                    'files': files, 'commits': commits}

    def list_discussions(self, number, include_threads=False):
        """Enumerate comments, review summaries and replies without mutating them.

        @purpose Preserve remote IDs and positions for review and reconciliation.
        @param number Pull request number or merge request IID.
        @param include_threads Include current thread IDs/state for authorized actions.
        @returns Items and explicit coverage, including provider resolution state.
        @throws ForgeError On incomplete pagination or malformed comment objects.
        """
        path = self._request_path(number)
        items = []
        if self.provider == 'github':
            collections = [('general', self.project_path + '/issues/' + str(number) + '/comments'),
                           ('inline', path + '/comments'), ('review', path + '/reviews')]
            for kind, endpoint in collections:
                for comment in self._pages(endpoint):
                    item = _comment(comment, kind, 'user')
                    if kind == 'inline':
                        item['position'] = {key: comment[key] for key in ('commit_id', 'path', 'line', 'side', 'start_line', 'start_side', 'subject_type')
                                            if comment.get(key) is not None}
                        if comment.get('in_reply_to_id') is not None:
                            item['reply_to'] = comment['in_reply_to_id']
                        item['revision'] = {'head_sha': comment.get('commit_id')}
                        item['original_position'] = {key: comment[key] for key in ('original_commit_id', 'original_line', 'original_start_line') if key in comment}
                    if kind == 'review':
                        item['state'] = comment.get('state')
                        item['revision'] = {'head_sha': comment.get('commit_id')}
                    items.append(item)
            reasons = ['GitHub REST comments do not expose thread resolution state.']
        else:
            for discussion in self._pages(path + '/discussions'):
                notes = discussion.get('notes')
                if not isinstance(notes, list) or not notes or not discussion.get('id'):
                    raise ForgeError('INVALID_RESPONSE', 'Discussion is missing its notes or identity.', 6)
                first_id = notes[0].get('id') if isinstance(notes[0], dict) else None
                for note in notes:
                    note = _object(note, 'Note')
                    item = _comment(note, 'inline' if note.get('position') else 'general', 'author')
                    item['discussion_id'] = discussion['id']
                    item['url'] = self.repo['web_url'] + '/-/merge_requests/' + str(number) + '#note_' + str(item['remote_id'])
                    if note.get('position') is not None:
                        position = _object(note['position'], 'Position')
                        item['position'] = _without_nulls(position)
                        item['revision'] = {key: position.get(key) for key in ('base_sha', 'head_sha', 'start_sha')}
                    if note['id'] != first_id:
                        item['reply_to'] = first_id
                    for key in ('resolved', 'resolvable', 'system'):
                        if key in note:
                            item[key] = note[key]
                    items.append(item)
            reasons = []
        result = {'items': items, 'coverage': {'status': 'complete', 'reasons': reasons, 'missing_files': []}}
        if include_threads:
            result['threads'] = self.list_threads(number)
            result['coverage']['reasons'] = []
        return result

    def _graphql(self, query, variables, *, mutation=False):
        """Execute a fixed internal GraphQL operation with explicit effect semantics.

        @purpose Do not retry mutations or treat HTTP 200 with errors as success.
        @param query Internal constant query. @param variables Structured operation inputs.
        @param mutation Whether the operation writes remotely.
        @returns Validated GraphQL data object.
        @throws ForgeError On unsupported provider, errors or unknown mutation outcomes.
        """
        if self.provider != 'github':
            raise ForgeError('UNSUPPORTED', 'This GraphQL operation is unavailable for this provider.', 7)
        value = self._request('POST', '/graphql', {'query': query, 'variables': variables}, read_only=not mutation)[0]
        if not isinstance(value, dict) or value.get('errors') or not isinstance(value.get('data'), dict):
            raise ForgeError('UNKNOWN_OUTCOME' if mutation else 'GRAPHQL_ERROR',
                             'GraphQL response did not confirm the requested operation.', 9 if mutation else 6)
        return value['data']

    def list_threads(self, number):
        """Collect thread identities and current capabilities separately from comments.

        @purpose Supply exact reply/resolve targets without inventing resolution state.
        @param number Validated PR/MR number.
        @returns Threads with root-comment identity, body fingerprint and state.
        @throws ForgeError On malformed or incomplete state/pagination.
        """
        if self.provider == 'gitlab':
            threads = []
            for discussion in self._pages(self._request_path(number) + '/discussions'):
                notes = discussion.get('notes')
                if not isinstance(notes, list) or not notes or not isinstance(notes[0], dict):
                    raise ForgeError('INVALID_RESPONSE', 'Discussion root is unavailable.', 6)
                root = notes[0]
                if (not isinstance(discussion.get('id'), str) or not discussion['id']
                        or not isinstance(root.get('id'), int) or isinstance(root['id'], bool) or root['id'] < 1
                        or not isinstance(root.get('body'), str)
                        or root.get('resolved') is not None and not isinstance(root['resolved'], bool)
                        or not isinstance(root.get('resolvable', False), bool)):
                    raise ForgeError('INVALID_RESPONSE', 'Discussion identity or state is malformed.', 6)
                threads.append({'id': discussion['id'], 'root_comment_id': root['id'],
                                'root_body_hash': hashlib.sha256(root.get('body', '').encode()).hexdigest(),
                                'resolved': root.get('resolved'), 'resolvable': root.get('resolvable', False),
                                'can_reply': not root.get('system', False) and not discussion.get('individual_note', False),
                                'can_resolve': None})
            return threads
        owner, name = self.repo['path'].split('/')
        query = '''query($owner:String!,$name:String!,$number:Int!,$after:String){
          repository(owner:$owner,name:$name){pullRequest(number:$number){reviewThreads(first:100,after:$after){
            nodes{id isResolved isOutdated viewerCanResolve viewerCanReply comments(first:1){nodes{databaseId body}}}
            pageInfo{hasNextPage endCursor}}}}}'''
        threads, seen, cursor = [], set(), None
        for _ in range(100):
            data = self._graphql(query, {'owner': owner, 'name': name, 'number': int(number), 'after': cursor})
            try:
                connection = data['repository']['pullRequest']['reviewThreads']
                for node in connection['nodes']:
                    root = node['comments']['nodes'][0]
                    if (not all(isinstance(node[key], bool) for key in ('isResolved', 'isOutdated', 'viewerCanResolve', 'viewerCanReply'))
                            or not isinstance(node['id'], str) or not node['id']
                            or not isinstance(root['databaseId'], int) or isinstance(root['databaseId'], bool)
                            or root['databaseId'] < 1 or not isinstance(root['body'], str)):
                        raise ValueError('thread state')
                    threads.append({'id': node['id'], 'root_comment_id': root['databaseId'],
                                    'root_body_hash': hashlib.sha256(root['body'].encode()).hexdigest(),
                                    'resolved': node['isResolved'], 'outdated': node['isOutdated'],
                                    'resolvable': True, 'can_resolve': node['viewerCanResolve'], 'can_reply': node['viewerCanReply']})
                page = connection['pageInfo']
                if not page['hasNextPage']:
                    return threads
                cursor = page['endCursor']
                if not cursor or cursor in seen:
                    raise ValueError('cursor')
                seen.add(cursor)
            except (KeyError, TypeError, IndexError, ValueError, AttributeError):
                raise ForgeError('INVALID_RESPONSE', 'Thread state or pagination is incomplete.', 6) from None
        raise ForgeError('INCOMPLETE_PAGINATION', 'Thread pagination exceeded its limit.', 6)

    def thread_state(self, number, thread_id):
        """Resolve a thread only inside the selected request.

        @purpose Prevent a node/discussion ID from targeting another PR/MR.
        @param number Request identity. @param thread_id Selected thread ID.
        @returns Unique current thread state.
        @throws ForgeError If the thread is missing or ambiguous.
        """
        matches = [thread for thread in self.list_threads(number) if thread['id'] == thread_id]
        if len(matches) != 1:
            raise ForgeError('THREAD_UNAVAILABLE', 'Thread is absent from the selected request.', 4)
        return matches[0]

    def resolve_thread(self, number, thread_id):
        """Resolve one already-authorized discussion, without modifying its comments.

        @purpose Keep resolution distinct from reply and local code fixes.
        @param number Selected request. @param thread_id Preflight-verified thread ID.
        @returns Confirmed state for journaling.
        @throws ForgeError For denied or uncertain writes.
        """
        if self.provider == 'github':
            query = 'mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id isResolved}}}'
            value = self._graphql(query, {'id': thread_id}, mutation=True)
            node = (value.get('resolveReviewThread') or {}).get('thread') or {}
            if node.get('id') != thread_id or node.get('isResolved') is not True:
                raise ForgeError('UNKNOWN_OUTCOME', 'Resolution was not confirmed.', 9)
        else:
            self._request('PUT', self._request_path(number) + '/discussions/' + parse.quote(thread_id, safe=''), {'resolved': True})
        try:
            state = self.thread_state(number, thread_id)
        except ForgeError:
            raise ForgeError('UNKNOWN_OUTCOME', 'Resolution was sent but its state could not be read back.', 9) from None
        if state.get('resolved') is not True:
            raise ForgeError('UNKNOWN_OUTCOME', 'Discussion did not confirm resolved state.', 9)
        return {'id': thread_id, 'resolved': True}

    def review_comments(self, number, review_id):
        """Read full PR comments belonging to a submitted review for reconciliation.

        @purpose Preserve line/side and range coordinates absent from the review-specific response.
        @param number PR number. @param review_id Confirmed review identifier.
        @returns Full comment records filtered by pull_request_review_id across all pages.
        @throws ForgeError On invalid identity or incomplete reads.
        """
        if self.provider != 'github' or not isinstance(review_id, int) or review_id < 1:
            raise ForgeError('INVALID_INPUT', 'A GitHub review ID is required.')
        return [comment for comment in self._pages(self._request_path(number) + '/comments')
                if comment.get('pull_request_review_id') == review_id]

    def enrich_context(self, context):
        """Add pinned comparison-base and CI evidence to a remote snapshot.

        @purpose Distinguish review source, target tip and checks actually reported by CI.
        @param context Collected request context, updated with optional evidence.
        @returns Context with explicit supplementary coverage.
        @throws ForgeError If the request moves during enrichment.
        """
        revision = context['revision']
        reasons = []
        if self.provider == 'github':
            try:
                comparison = self._get(self.project_path + '/compare/' + revision['base_sha'] + '...' + revision['head_sha'])
                revision['diff_base_sha'] = _sha(comparison.get('merge_base_commit', {}).get('sha'))
            except ForgeError as error:
                reasons.append('Comparison base unavailable: ' + error.code)
        else:
            revision['diff_base_sha'] = revision['base_sha']
        try:
            context['checks'] = self.collect_checks(context)
        except ForgeError as error:
            reasons.append('CI unavailable: ' + error.code)
            context['checks'] = {'items': [], 'coverage': 'unknown'}
        actual = self.request_metadata(context['request']['number'])
        if any(actual.get(key) != revision.get(key) for key in ('head_sha', 'base_sha', 'start_sha', 'diff_version', 'source_repository')):
            raise ForgeError('STALE_REVISION', 'Request changed while collecting supplementary context.', 5)
        context['requirements'] = {'title': revision.get('title', ''), 'body': revision.get('body', '')}
        context['supplementary_coverage'] = {'status': 'partial' if reasons else 'complete', 'reasons': reasons}
        return context

    def collect_checks(self, context):
        """Read CI results without starting or rerunning jobs.

        @purpose Keep check evidence associated with its actual commit SHA.
        @param context Pinned request or remote-ref context.
        @returns Raw check records and explicit source SHA/coverage.
        @throws ForgeError On failed or malformed provider reads.
        """
        sha = _sha(context['revision']['head_sha'])
        source = context['revision'].get('source_repository') or self.repo['path']
        prefix = self.project_path
        if self.provider == 'github':
            if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', str(source)):
                raise ForgeError('INVALID_RESPONSE', 'Invalid CI source repository.', 6)
            prefix = '/repos/' + source
        if self.provider == 'gitlab':
            endpoint = self._request_path(context['request']['number']) + '/pipelines' if context.get('request') else self.project_path + '/pipelines?sha=' + sha
            items = self._pages(endpoint)
        else:
            items, page = [], 1
            while True:
                value = _object(self._get(prefix + f'/commits/{sha}/check-runs?per_page=100&page={page}'), 'Checks')
                chunk = value.get('check_runs')
                total = value.get('total_count')
                if (not isinstance(total, int) or isinstance(total, bool) or total < 0
                        or not isinstance(chunk, list) or not all(isinstance(item, dict) for item in chunk)):
                    raise ForgeError('INVALID_RESPONSE', 'Check runs are malformed.', 6)
                items.extend(chunk)
                if len(items) >= total:
                    break
                if not chunk or page >= 100:
                    raise ForgeError('INCOMPLETE_PAGINATION', 'Check runs could not be fully collected.', 6)
                page += 1
            items += self._pages(prefix + f'/commits/{sha}/statuses')
        return {'reviewed_head': sha, 'repository': source, 'items': items, 'coverage': 'complete',
                'note': 'Provider CI evidence, not tests run by the reviewer; compare each pipeline/head SHA.'}

    def read_source(self, context, path=None, side='head', list_tree=False):
        """Read a full file or tree from the exact source repository and SHA.

        @purpose Prevent fork code and old-side callers from being read at local HEAD.
        @param context Remote context. @param path Repository-relative file or directory.
        @param side base or head. @param list_tree Return names instead of file content.
        @returns Content/tree with repository, commit and blob identity.
        @throws ForgeError On missing, unsafe, truncated, binary or oversized source.
        """
        from forge_drafts import _safe_diff_path, _secret_path
        if side not in ('base', 'head') or (path is not None and (not _safe_diff_path(path) or _secret_path(path))):
            raise ForgeError('INVALID_INPUT', 'Select a safe source path and side.')
        revision = context['revision']
        sha = _sha(revision.get('head_sha' if side == 'head' else 'diff_base_sha'))
        source = revision.get('source_repository') if side == 'head' else revision.get('target_repository', self.repo['path'])
        if not source:
            raise ForgeError('SOURCE_UNAVAILABLE', 'Source repository was deleted or is unavailable.', 4)
        if self.provider == 'github':
            if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', source):
                raise ForgeError('INVALID_RESPONSE', 'Invalid source repository identity.', 6)
            prefix = '/repos/' + source
            tree = _object(self._get(prefix + '/git/trees/' + sha + '?recursive=1'), 'Tree')
            entries = tree.get('tree')
            if tree.get('truncated') or not isinstance(entries, list):
                raise ForgeError('SOURCE_LIMIT', 'Source tree is truncated or unavailable.', 7)
        else:
            if not str(source).isdigit() and source != self.repo['path']:
                raise ForgeError('INVALID_RESPONSE', 'Invalid source project identity.', 6)
            prefix = '/projects/' + parse.quote(str(source), safe='')
            entries = self._pages(prefix + '/repository/tree?recursive=true&ref=' + sha)
        if len(entries) > 100000 or not all(isinstance(item, dict) for item in entries):
            raise ForgeError('SOURCE_LIMIT', 'Invalid or oversized source tree.', 7)
        if list_tree:
            return {'repository': source, 'sha': sha, 'files': [item for item in entries
                    if path is None or item.get('path') == path or str(item.get('path', '')).startswith(path + '/') ]}
        matches = [item for item in entries if item.get('path') == path]
        if len(matches) != 1 or matches[0].get('mode') not in ('100644', '100755') or matches[0].get('type') != 'blob':
            raise ForgeError('SOURCE_UNAVAILABLE', 'Source is missing, a symlink, directory or submodule.', 4)
        entry = matches[0]
        blob = _sha(entry.get('sha') or entry.get('id'))
        value = _object(self._get(prefix + ('/git/blobs/' if self.provider == 'github' else '/repository/blobs/') + blob), 'Blob')
        if value.get('encoding') != 'base64' or not isinstance(value.get('content'), str):
            raise ForgeError('SOURCE_UNAVAILABLE', 'Complete text blob is unavailable.', 7)
        try:
            raw = base64.b64decode(''.join(value['content'].split()), validate=True)
            content = raw.decode('utf-8')
        except (ValueError, UnicodeError):
            raise ForgeError('SOURCE_UNAVAILABLE', 'Blob is not valid UTF-8 source.', 7) from None
        digest = hashlib.new('sha256' if len(blob) == 64 else 'sha1', b'blob ' + str(len(raw)).encode() + b'\x00' + raw).hexdigest()
        if digest != blob:
            raise ForgeError('INVALID_RESPONSE', 'Blob content does not match its Git identity.', 6)
        if len(raw) > 1024 * 1024 or '\x00' in content or content.startswith('version https://git-lfs.github.com/spec/'):
            raise ForgeError('SOURCE_LIMIT', 'Large, binary or LFS pointer source is excluded.', 7)
        return {'path': path, 'side': side, 'repository': source, 'sha': sha, 'blob': blob, 'content': content}

    def collect_ref_context(self, base, head):
        """Compare explicit remote refs without using or changing the local checkout.

        @purpose Review a remote branch before a PR/MR exists.
        @param base Confirmed comparison ref. @param head Source ref.
        @returns Pinned, nonpublishable context with partial coverage for missing or count-mismatched patches.
        @throws ForgeError On missing refs, malformed comparison or ref drift.
        """
        if not all(isinstance(ref, str) and ref and not ref.startswith('-') for ref in (base, head)):
            raise ForgeError('INVALID_INPUT', 'Remote-ref review requires --base and --head.')
        def resolve(ref):
            """Resolve one provider ref. @purpose Pin comparisons. @param ref Explicit ref.

            @returns Commit SHA. @throws ForgeError If inaccessible or malformed.
            """
            value = self._get(self.project_path + ('/commits/' if self.provider == 'github' else '/repository/commits/') + parse.quote(ref, safe=''))
            return _sha(value.get('sha') if self.provider == 'github' else value.get('id'))
        base_sha, head_sha = resolve(base), resolve(head)
        if self.provider == 'github':
            value = _object(self._get(self.project_path + '/compare/' + base_sha + '...' + head_sha), 'Comparison')
            diff_base = _sha(value.get('merge_base_commit', {}).get('sha'))
            raw_files = value.get('files')
        else:
            diff_base = _sha(self._get(self.project_path + '/repository/merge_base?' + parse.urlencode({'refs[]': [base_sha, head_sha]}, doseq=True)).get('id'))
            value = _object(self._get(self.project_path + '/repository/compare?' + parse.urlencode({'from': base_sha, 'to': head_sha, 'straight': 'false'})), 'Comparison')
            raw_files = value.get('diffs')
        if not isinstance(raw_files, list) or not all(isinstance(item, dict) for item in raw_files):
            raise ForgeError('INVALID_RESPONSE', 'Comparison files are unavailable.', 6)
        files, missing = [], []
        for item in raw_files:
            new = item.get('filename') if self.provider == 'github' else item.get('new_path')
            old = (item.get('previous_filename') or new) if self.provider == 'github' else item.get('old_path')
            patch = item.get('patch') if self.provider == 'github' else item.get('diff')
            complete = _complete_patch(patch) and not item.get('collapsed') and not item.get('too_large')
            if self.provider == 'github' and complete:
                # Compare API patches contain hunks, so +++/--- can be actual changed text.
                counts = {'additions': sum(line.startswith('+') for line in patch.splitlines()),
                          'deletions': sum(line.startswith('-') for line in patch.splitlines())}
                complete = all(type(item.get(key)) is int and item[key] == count
                               for key, count in counts.items())
            if not isinstance(old, str) or not isinstance(new, str):
                raise ForgeError('INVALID_RESPONSE', 'Comparison paths are invalid.', 6)
            if not complete:
                missing.append(new)
            files.append({'old_path': old, 'new_path': new, 'patch': patch, 'patch_complete': complete})
        if (base_sha, head_sha) != (resolve(base), resolve(head)):
            raise ForgeError('STALE_REVISION', 'Remote refs changed during comparison.', 5)
        reasons = ['Some comparison hunks are unavailable.'] if missing else []
        if value.get('compare_timeout') or self.provider == 'github' and len(files) >= 300:
            reasons.append('Provider comparison limit or timeout; use pinned Git objects for additional evidence.')
        context = {'mode': 'remote-ref', 'provider': self.provider, 'repository': self.repo, 'request': None,
                'revision': {'base_sha': base_sha, 'head_sha': head_sha, 'diff_base_sha': diff_base,
                             'source_repository': self.repo['path'], 'target_repository': self.repo['path']},
                'files': files, 'coverage': {'status': 'partial' if reasons else 'complete', 'reasons': reasons, 'missing_files': missing}}
        try:
            context['checks'] = self.collect_checks(context)
        except ForgeError as error:
            context['checks'] = {'items': [], 'coverage': 'unknown', 'reason': error.code}
        return context

    def inspect_repository(self):
        """Verify the configured repository using the saved provider CLI login.

        @purpose Keep repository inspection inside a named, bounded provider operation.
        @returns Canonical repository identity after a matching remote response.
        @throws ForgeError On access failure, missing identity or mismatched repository.
        """
        value = _object(self._get(self.project_path), 'Repository')
        name = value.get('full_name' if self.provider == 'github' else 'path_with_namespace')
        if not isinstance(name, str) or (name.casefold() != self.repo['path'].casefold()
                                        if self.provider == 'github' else name != self.repo['path']):
            raise ForgeError('INVALID_RESPONSE', 'Remote repository identity does not match the configured repository.', 6)
        return dict(self.repo)

    def current_user(self):
        """Read the authenticated actor used to reconcile operation markers.

        @purpose Avoid treating another author's text as a successful mutation.
        @returns Provider user ID.
        @throws ForgeError On missing user identity or failed authentication.
        """
        self._authenticated = False
        value = _object(self._get('/user'), 'Current user')
        if not isinstance(value.get('id'), int) or isinstance(value['id'], bool) or value['id'] <= 0:
            raise ForgeError('INVALID_RESPONSE', 'Current user identity is missing.', 6)
        self._authenticated = True
        return value['id']

    def branch_sha(self, branch):
        """Read an exact published branch without pushing or fetching locally.

        @purpose Require create preflight to match the prepared source commit.
        @param branch Source or target branch name.
        @returns Published immutable commit SHA.
        @throws ForgeError If inaccessible, unpublished or malformed.
        """
        if not isinstance(branch, str) or not branch or re.search(r'[\x00-\x1f]', branch):
            raise ForgeError('INVALID_INPUT', 'A branch name is required.')
        suffix = '/branches/' if self.provider == 'github' else '/repository/branches/'
        try:
            result = _object(self._get(self.project_path + suffix + parse.quote(branch, safe='')), 'Branch')
        except ForgeError as exc:
            if exc.code == 'INACCESSIBLE':
                raise ForgeError('SOURCE_NOT_PUBLISHED', 'Branch is not published or is inaccessible; no push was attempted.', 5) from exc
            raise
        commit = _object(result.get('commit'), 'Branch commit')
        return _sha(commit.get('sha') if self.provider == 'github' else commit.get('id'))

    def find_requests(self, source, target):
        """Find existing open requests by exact source/target repository identity.

        @purpose Fail closed when duplicate lookup cannot be verified.
        @param source Source branch name in the configured repository.
        @param target Target branch name in the configured repository.
        @returns Normalized matching request identities, bodies and revisions.
        @throws ForgeError On lookup failure or invalid response shape.
        """
        if not all(isinstance(branch, str) and branch for branch in (source, target)):
            raise ForgeError('INVALID_INPUT', 'Source and target branches are required.')
        if self.provider == 'github':
            query = parse.urlencode({'state': 'open', 'head': self.repo['path'].split('/')[0] + ':' + source, 'base': target})
            candidates = self._pages(self.project_path + '/pulls?' + query)
            project_id = None
        else:
            query = parse.urlencode({'state': 'opened', 'scope': 'all', 'source_branch': source, 'target_branch': target})
            project = _object(self._get(self.project_path), 'Project')
            project_id = project.get('id')
            if not isinstance(project_id, int):
                raise ForgeError('INVALID_RESPONSE', 'Project ID is missing; duplicate lookup cannot be verified.', 6)
            candidates = self._pages(self.project_path + '/merge_requests?' + query)
        result = []
        for candidate in candidates:
            try:
                if self.provider == 'github':
                    head, base = candidate['head'], candidate['base']
                    source_repo, target_repo = head['repo']['full_name'], base['repo']['full_name']
                    if (head['ref'], base['ref']) != (source, target):
                        raise KeyError('branches')
                    if target_repo.casefold() != self.repo['path'].casefold():
                        raise KeyError('target repository')
                    if source_repo.casefold() != self.repo['path'].casefold():
                        continue
                    item = {'number': candidate['number'], 'url': candidate['html_url'],
                            'head_sha': _sha(head['sha']), 'base_sha': _sha(base['sha']),
                            'source_repository': source_repo, 'target_repository': target_repo,
                            'author_id': candidate['user']['id'], 'body': candidate.get('body') or ''}
                else:
                    if (candidate['source_branch'], candidate['target_branch']) != (source, target) or candidate['target_project_id'] != project_id:
                        raise KeyError('branches or target project')
                    if candidate['source_project_id'] != project_id:
                        continue
                    # List responses may omit diff_refs. Fetch the canonical request
                    # rather than inferring a base SHA from a branch with newer commits.
                    detail = _object(self._get(self._request_path(candidate['iid'])), 'Request')
                    refs = detail['diff_refs']
                    item = {'number': candidate['iid'], 'url': candidate['web_url'],
                            'head_sha': _sha(refs['head_sha']), 'base_sha': _sha(refs['base_sha']),
                            'source_repository': str(project_id), 'target_repository': str(project_id),
                            'author_id': candidate['author']['id'], 'body': candidate.get('description') or ''}
                item.update({'remote_id': candidate['id'], 'title': candidate['title'],
                             'source_branch': source, 'target_branch': target})
                if not isinstance(item['number'], int) or not isinstance(item['author_id'], int) or not isinstance(item['title'], str):
                    raise KeyError('identity')
                result.append(item)
            except (KeyError, TypeError, AttributeError) as exc:
                raise ForgeError('INVALID_RESPONSE', 'Duplicate lookup returned incomplete or inconsistent request data.', 6) from exc
        return result


def _complete_patch(patch):
    """Check unified hunk lengths instead of trusting a truncated patch string.

    @purpose Mark missing/binary/truncated data as partial review coverage.
    @param patch Provider unified diff text.
    @returns True only when at least one complete hunk is present.
    """
    if not isinstance(patch, str) or not patch:
        return False
    expected = None
    actual = [0, 0]
    count = 0
    for line in patch.splitlines():
        match = re.match(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', line)
        if match:
            if expected is not None and actual != expected:
                return False
            expected = [int(match[2] or 1), int(match[4] or 1)]
            actual, count = [0, 0], count + 1
        elif expected is not None:
            if line.startswith(' '):
                actual[0] += 1
                actual[1] += 1
            elif line.startswith('-'):
                actual[0] += 1
            elif line.startswith('+'):
                actual[1] += 1
            elif not line.startswith('\\ No newline at end of file'):
                return False
    return count > 0 and actual == expected


def _comment(value, kind, author_key):
    """Normalize only comment fields required by review and reconciliation.

    @purpose Avoid leaking unrelated API response data into workflow output.
    @param value Remote comment/note/review object.
    @param kind General, inline or review-summary discriminator.
    @param author_key Provider-specific author field.
    @returns Minimal normalized comment object.
    @throws ForgeError If identity/body/author cannot be verified.
    """
    value = _object(value, 'Comment')
    author = _object(value.get(author_key), 'Comment author')
    if not isinstance(value.get('id'), int) or not isinstance(author.get('id'), int) or not isinstance(value.get('body'), str):
        raise ForgeError('INVALID_RESPONSE', 'Comment identity, body or author is missing.', 6)
    return {'remote_id': value['id'], 'body': value['body'], 'author_id': author['id'],
            'url': value.get('html_url') or value.get('web_url'), 'position': None, 'kind': kind}


def _without_nulls(value):
    """Remove omitted provider position fields recursively.

    @purpose Normalize GitLab line ranges for comparison with prepared payloads.
    @param value API position or nested line-range object.
    @returns Position preserving concrete values and excluding absent fields.
    """
    if isinstance(value, dict):
        return {key: _without_nulls(item) for key, item in value.items() if item is not None}
    return value
