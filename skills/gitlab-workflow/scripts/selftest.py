"""Offline self-check for request URL parsing and FORGE_GITLAB_HOSTS. Run: python -B selftest.py"""
import os
import forge_transport as t

for url in ('https://gitlab.vnext.vn/ips/rag/-/merge_requests/11',
            'https://gitlab.vnext.vn/ips/rag/merge_requests/11',
            'https://gitlab.vnext.vn/ips/rag/merge_requests/11/diffs',
            'https://gitlab.vnext.vn/ips/rag/-/merge_requests/11/diffs'):
    got = t._url_identity(url, allow_ssh=False)
    assert (got['path'], got['number']) == ('ips/rag', 11), (url, got)

assert t._url_identity('https://gitlab.vnext.vn/a/b/c', allow_ssh=False)['number'] is None

os.environ.pop('FORGE_GITLAB_HOSTS', None)
assert t.self_hosted_gitlab_hosts() == set()
os.environ['FORGE_GITLAB_HOSTS'] = ' GitLab.Vnext.vn, bad host,x/y'
assert t.self_hosted_gitlab_hosts() == {'gitlab.vnext.vn'}
print('ok')
