#!/usr/bin/env python3
"""Publish only the Go binary and Windows MSI; never overwrite a published release."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ASSETS = ('rustdesk-control-linux-amd64', 'rustdesk-managed-windows-amd64.msi')
VERSION = (Path(__file__).resolve().parents[1] / 'managed-client/core/VERSION').read_text().strip()
REPOSITORY = 'phil616/rustdesk-control'


def gh(*args):
    return subprocess.check_output(['gh', *args], text=True)


def find_release(repository, tag):
    # The tag lookup only covers published releases. Listing with write access
    # also returns drafts, and lookup errors must abort the release.
    pages = json.loads(gh('api', '--paginate', '--slurp', f'repos/{repository}/releases?per_page=100'))
    return next((release for page in pages for release in page if release['tag_name'] == tag), None)


def main():
    directory = Path('dist/release')
    if sorted(p.name for p in directory.iterdir()) != sorted(ASSETS):
        raise SystemExit('Release directory must contain exactly the two supported binaries')
    tag, commit = os.environ['RELEASE_TAG'], os.environ['RELEASE_COMMIT']
    repository = os.environ['GH_REPO']
    if repository != REPOSITORY:
        raise SystemExit(f'Managed updates are pinned to {REPOSITORY}')
    if not re.fullmatch(r'v' + re.escape(VERSION) + r'(?:-[0-9A-Za-z.-]+)?', tag):
        raise SystemExit('Release tag must match managed-client/core/VERSION')
    existing = find_release(repository, tag)
    if existing and not existing['draft']:
        raise SystemExit('Release already published; create a new tag instead of replacing binaries')
    if existing and any(a['name'] not in ASSETS for a in existing['assets']):
        raise SystemExit('Existing draft contains unexpected assets; review it before retrying')
    hashes = '\n'.join(f'{hashlib.sha256((directory / name).read_bytes()).hexdigest()}  {name}' for name in ASSETS)
    notes = f'''Two supported targets only:
- `rustdesk-control-linux-amd64`: Go control plane with embedded Web UI.
- `rustdesk-managed-windows-amd64.msi`: Windows x64 modified RustDesk MSI installer (upstream 1.4.9).

Managed client version: {VERSION}. Updates are distributed only by `{REPOSITORY}`.
Stable releases in this repository are the publisher-selected security patch channel.
Upstream RustDesk feature releases do not trigger managed updates.

The Windows MSI is unsigned; installation is required and retains UAC prompts.
The service starts automatically at boot; the tray starts at sign-in.
Build success does not certify real-device remote login or reboot acceptance.

License: AGPL-3.0-only for project changes; upstream/dependency notices retained.
[Deployment and build documentation](https://github.com/{repository}/tree/{commit}/docs)
[Corresponding source and license instructions](https://github.com/{repository}/blob/{commit}/docs/LICENSING.md)
The control plane serves `/source.tar.gz` and `/LICENSE`. The Windows MSI payload
contains `corresponding-source.tar.gz`, `SOURCE-CODE.md`, and license notices.
GitHub's automatic repository source snapshots contain the control project and
patches; they do not by themselves contain the expanded RustDesk checkout.

Commit: `{commit}`

SHA-256:
```
{hashes}
```
'''
    with tempfile.TemporaryDirectory() as tmp:
        body = Path(tmp) / 'release.md'
        body.write_text(notes, encoding='utf-8')
        if not existing:
            args = ['release', 'create', tag, '--verify-tag', '--draft', '--title', tag, '--notes-file', str(body)]
            if '-' in tag:
                args.append('--prerelease')
            gh(*args)
        else:
            gh('release', 'edit', tag, '--notes-file', str(body))
        gh('release', 'upload', tag, *(str(directory / name) for name in ASSETS), '--clobber')
        draft = find_release(repository, tag)
        if not draft or not draft['draft']:
            raise SystemExit('Expected an unpublished draft after uploading assets')
        actual = draft['assets']
        if sorted(a['name'] for a in actual) != sorted(ASSETS):
            raise SystemExit('Asset validation failed; release remains a draft')
        for asset in actual:
            payload = (directory / asset['name']).read_bytes()
            expected = 'sha256:' + hashlib.sha256(payload).hexdigest()
            if asset.get('digest') != expected or asset.get('size') != len(payload):
                raise SystemExit('Asset digest/size validation failed; release remains a draft')
        gh('release', 'edit', tag, '--draft=false')


if __name__ == '__main__':
    main()
