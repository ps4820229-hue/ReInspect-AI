#!/usr/bin/env python3
"""Outbound, TLS-authenticated relay for the verified Jetson loopback robotics API.

Python standard library only. No ROS, SSH, serial, camera or motor access. The
action nonce and application bearer token remain in memory and are never logged.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import fcntl
import json
import math
import os
from pathlib import Path
import re
import signal
import ssl
import stat
import sys
import time
import uuid
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener

PREFIX = '/api/v2/integrations/robotics-bridge'
MAX_BYTES = 32 * 1024 * 1024
OPERATIONS = {'start': '/v1/mapping/start', 'stop': '/v1/mapping/stop',
              'resume': '/v1/mapping/resume', 'save': '/v1/maps/save',
              'load': '/v1/maps/load', 'reload-check': '/v1/maps/reload-check',
              'recover-check': '/v1/maps/recover-check'}
REMOTE_ID = re.compile(r'[a-f0-9]{32}\Z')
MAP_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')
SECRET_KEYS = {'action_nonce', 'nonce', 'password', 'authorization', 'bearer_token',
               'access_token', 'refresh_token', 'private_key'}


def utc():
    return datetime.now(timezone.utc).isoformat()


def private_json(path):
    """Read only a bounded owner-only regular file, resisting symlink races."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('Configuration and credential files must be owner-only regular files')
        raw = handle.read(65537)
    if len(raw) > 65536:
        raise ValueError('Private configuration exceeds its size limit')
    return json.loads(raw, parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def no_secrets(value):
    if isinstance(value, dict):
        if any(str(key).lower() in SECRET_KEYS for key in value):
            raise ValueError('Secret-bearing data cannot be forwarded')
        for child in value.values():
            no_secrets(child)
    elif isinstance(value, list):
        for child in value:
            no_secrets(child)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, newurl):
        return None


class JSONHTTP:
    def __init__(self, base, ca_file=None):
        p = urlsplit(base)
        if p.username or p.password or p.query or p.fragment or p.path not in ('', '/'):
            raise ValueError('Use an origin without credentials, query or path')
        if p.scheme != 'https' and not (p.scheme == 'http' and p.hostname == '127.0.0.1' and p.port == 8767):
            raise ValueError('HTTPS is required except the verified Jetson 127.0.0.1:8767 API')
        if not p.hostname:
            raise ValueError('Explicit server host required')
        context = ssl.create_default_context(cafile=ca_file) if p.scheme == 'https' else None
        handlers = [ProxyHandler({}), NoRedirect()]
        if context:
            handlers.append(HTTPSHandler(context=context))
        self.opener = build_opener(*handlers)
        self.base = base.rstrip('/')

    def call(self, method, path, payload=None, headers=None):
        if not path.startswith('/') or path.startswith('//'):
            raise ValueError('Relative endpoint required')
        raw = None if payload is None else json.dumps(payload, allow_nan=False, separators=(',', ':')).encode()
        if raw is not None and len(raw) > MAX_BYTES:
            raise ValueError('Payload exceeds bounded size')
        request = Request(self.base + path, data=raw, method=method,
                          headers={'Content-Type': 'application/json', **(headers or {})})
        try:
            response = self.opener.open(request, timeout=4)
        except HTTPError as response_error:
            response = response_error
        with response:
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError('Response exceeds bounded size')
            data = json.loads(body, parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))
            return response.status, data


def validate_config(config):
    allowed = {'application_origin', 'ca_file', 'credentials_file', 'token_file', 'property_id',
               'robot_id', 'device_id', 'state_file', 'commands_enabled', 'snapshot_interval',
               'auxiliary_interval', 'command_timeout'}
    if not isinstance(config, dict) or set(config) - allowed:
        raise ValueError('Unknown configuration fields')
    for key in ('application_origin', 'ca_file', 'property_id', 'robot_id', 'device_id', 'state_file'):
        if not isinstance(config.get(key), str) or not config[key] or len(config[key]) > 4096:
            raise ValueError('Missing or invalid required configuration')
    if urlsplit(config['application_origin']).scheme != 'https':
        raise ValueError('Application server requires authenticated HTTPS')
    if bool(config.get('credentials_file')) == bool(config.get('token_file')):
        raise ValueError('Configure exactly one existing credentials_file or token_file')
    if type(config.get('commands_enabled', False)) is not bool:
        raise ValueError('commands_enabled must be an explicit boolean')
    for key, default, low, high in [('snapshot_interval', 1, .5, 10), ('auxiliary_interval', 5, 5, 60), ('command_timeout', 90, 5, 180)]:
        value = config.get(key, default)
        if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError('Invalid bounded timing configuration')
    return config


class Journal:
    """Durable at-most-once action journal; never stores credentials or nonces."""
    def __init__(self, path):
        self.path = Path(path)
        parent = self.path.parent
        if not parent.is_dir() or parent.is_symlink():
            raise ValueError('Create an owner-only state directory first')
        info = parent.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('State directory must be owner-only')
        lock_fd = os.open(str(self.path) + '.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        self.lock = os.fdopen(lock_fd, 'a+')
        lock_info = os.fstat(lock_fd)
        if lock_info.st_uid != os.getuid() or lock_info.st_mode & 0o077:
            raise ValueError('State lock must be owner-only')
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.data = private_json(self.path) if self.path.exists() or self.path.is_symlink() else {'sequence': 0, 'requests': {}}
        if type(self.data.get('sequence')) is not int or self.data['sequence'] < 0 or not isinstance(self.data.get('requests'), dict):
            raise ValueError('Invalid journal; do not reset an existing journal automatically')
        self.save()

    def save(self):
        no_secrets(self.data)
        tmp = self.path.with_name('.' + self.path.name + '.' + uuid.uuid4().hex)
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'w') as handle:
            json.dump(self.data, handle, allow_nan=False, separators=(',', ':'))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)
        dfd = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)

    def next_sequence(self):
        self.data['sequence'] += 1
        self.save()
        return self.data['sequence']


class Relay:
    def __init__(self, config, local=None, application=None, journal=None):
        self.config = validate_config(config)
        self.scope = {'schema_version': '2.0', **{key: config[key] for key in ('property_id', 'robot_id', 'device_id')}}
        self.local = local or JSONHTTP('http://127.0.0.1:8767')
        self.application = application or JSONHTTP(config['application_origin'], config['ca_file'])
        self.journal = journal or Journal(config['state_file'])
        self.token = None
        self.nonce = None
        self.auxiliary = {'controller': None, 'maps': None, 'navigation': None}
        self.last_auxiliary = float('-inf')

    def authenticate(self):
        if self.config.get('token_file'):
            supplied = private_json(self.config['token_file'])
            token = supplied.get('token') if isinstance(supplied, dict) else None
        else:
            credentials = private_json(self.config['credentials_file'])
            identifier = credentials.get('identifier') or credentials.get('username') or credentials.get('email')
            if not isinstance(identifier, str) or not isinstance(credentials.get('password'), str):
                raise ValueError('Existing integration credential object required')
            code, value = self.application.call('POST', '/api/v1/auth/login',
                {'email': identifier, 'password': credentials['password'], 'application': 'integration'})
            if code != 200 or value.get('user', {}).get('role') != 'integration':
                raise RuntimeError('Dedicated integration authentication refused')
            token = value.get('token')
        if not isinstance(token, str) or not token or len(token) > 8192 or '\n' in token or '\r' in token:
            raise ValueError('Invalid integration session token')
        self.token = token

    def publish(self, path, payload):
        no_secrets(payload)
        if not self.token:
            self.authenticate()
        code, value = self.application.call('POST', PREFIX + path, payload, {'Authorization': 'Bearer ' + self.token})
        if code == 401:
            self.token = None  # Next cycle reauthenticates; actions are not repeated.
        if not 200 <= code < 300:
            raise RuntimeError('Application bridge request refused')
        return value

    def get_local(self, path):
        try:
            code, value = self.local.call('GET', path)
            no_secrets(value)
            return value if code == 200 and isinstance(value, dict) else None
        except Exception:
            return None  # Unknown/unavailable is not a fabricated successful reading.

    def snapshot(self):
        mapping = self.get_local('/v1/mapping/snapshot')
        if mapping is None:
            mapping = {'server_time': utc(), 'snapshot': None, 'age_s': None, 'fresh': False}
        tick = time.monotonic()
        if tick - self.last_auxiliary >= self.config.get('auxiliary_interval', 5):
            for name, path in [('controller', '/v1/controller/status'), ('maps', '/v1/maps'), ('navigation', '/v1/navigation/readiness')]:
                self.auxiliary[name] = self.get_local(path)
            self.last_auxiliary = tick
        # captured_at is when this API envelope was sampled, not a sensor stamp.
        # Original generated_at, ROS stamps, age_s/fresh remain unchanged inside.
        payload = {**self.scope, 'event_id': uuid.uuid4().hex, 'captured_at': utc(),
                   'sequence': self.journal.next_sequence(), 'data': {'mapping': mapping, **self.auxiliary}}
        if len(json.dumps(payload, allow_nan=False, separators=(',', ':')).encode()) > 12 * 1024 * 1024:
            raise ValueError('Snapshot exceeds backend size limit')
        return self.publish('/snapshot', payload)

    def command_payload(self, request):
        if set(request) - {'id', 'operation', 'map_name', 'create_version', 'expires_at', 'property_id', 'robot_id', 'device_id'}:
            raise ValueError('Unknown action fields rejected')
        operation = request.get('operation')
        if operation not in OPERATIONS:
            raise ValueError('Only verified non-motion mapping actions are permitted')
        for key in ('property_id', 'robot_id', 'device_id'):
            if key in request and request[key] != self.scope[key]:
                raise ValueError('Command scope mismatch')
        stamp = datetime.fromisoformat(request['expires_at'].replace('Z', '+00:00'))
        if stamp.tzinfo is None or stamp <= datetime.now(timezone.utc):
            raise ValueError('Expired action')
        body = {}
        if operation in ('save', 'load', 'reload-check', 'recover-check'):
            name = request.get('map_name')
            if not isinstance(name, str) or not MAP_NAME.fullmatch(name):
                raise ValueError('Safe explicit map name required')
            body['map_name'] = name
            if 'create_version' in request:
                if operation != 'save' or type(request['create_version']) is not bool:
                    raise ValueError('create_version applies only to map saving')
                body['create_version'] = request['create_version']
        elif request.get('map_name') is not None or 'create_version' in request:
            raise ValueError('Start, stop and resume accept no action parameters')
        return OPERATIONS[operation], body

    def report(self, identifier, status, receipt, remote_id=None):
        no_secrets(receipt)
        if len(json.dumps(receipt, allow_nan=False).encode()) > 65536:
            receipt = {'error': 'REMOTE_RECEIPT_EXCEEDS_64K_LIMIT'}
            status = 'UNKNOWN'
        result = {**self.scope, 'status': status, 'receipt': receipt}
        if remote_id:
            result['remote_request_id'] = remote_id
        self.publish('/requests/' + identifier + '/result', result)

    def execute_once(self, request):
        identifier = request.get('id')
        if not isinstance(identifier, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', identifier):
            return
        entries = self.journal.data['requests']
        if identifier in entries:
            return
        # Refuse unbounded durable state rather than discard at-most-once history.
        if len(entries) >= 10000:
            raise RuntimeError('Action journal full; operator review required')
        entry = {'status': 'UNKNOWN', 'reported': False, 'receipt': {'relay_error': 'ACTION_NOT_CONFIRMED'}, 'created_at': utc(), 'operation': request.get('operation')}
        entries[identifier] = entry
        self.journal.save()  # Persist before any remote POST: never replay an ambiguous action.
        submitted = False
        try:
            path, body = self.command_payload(request)
            if not self.nonce:
                code, value = self.local.call('GET', '/v1/session')
                nonce = value.get('action_nonce') if code == 200 else None
                if not isinstance(nonce, str) or not nonce or len(nonce) > 1024:
                    raise ValueError('Local action authorization unavailable')
                self.nonce = nonce
            submitted = True
            code, receipt = self.local.call('POST', path, body, {'X-ReInspect-Action': self.nonce})
            no_secrets(receipt)
            remote_id = receipt.get('request_id')
            if code == 403:
                self.nonce = None  # Refresh only for a different explicit action, never repeat this POST.
            if code == 202 and isinstance(remote_id, str) and REMOTE_ID.fullmatch(remote_id) and receipt.get('state') == 'QUEUED':
                entry.update(status='QUEUED', remote_request_id=remote_id, receipt=receipt,
                             deadline=time.time() + self.config.get('command_timeout', 90))
            elif code in (400, 403, 404, 409, 415, 429, 503):
                entry.update(status='FAILED', receipt=receipt)
            else:
                entry.update(receipt={'relay_error': 'AMBIGUOUS_ACTION_RESPONSE'})
        except (ValueError, KeyError, TypeError):
            entry.update(status='UNKNOWN' if submitted else 'FAILED', receipt={'relay_error': 'ACTION_VALIDATION_OR_RESPONSE_REJECTED'})
        except Exception:
            entry.update(receipt={'relay_error': 'ACTION_OUTCOME_UNKNOWN_DO_NOT_RETRY'})
        self.journal.save()

    def commands(self):
        if not self.config.get('commands_enabled', False):
            return
        # Resume result polling after process restart; never resubmit local POSTs.
        for identifier, entry in list(self.journal.data['requests'].items()):
            if entry['status'] == 'QUEUED':
                remote = entry['remote_request_id']
                try:
                    code, receipt = self.local.call('GET', '/v1/requests/' + remote)
                    no_secrets(receipt)
                    if code == 200 and receipt.get('request_id') == remote and receipt.get('operation') == entry['operation'] and receipt.get('state') in ('SUCCEEDED', 'FAILED') and type(receipt.get('ok')) is bool:
                        state = receipt['state']
                        if receipt['ok'] == (state == 'SUCCEEDED'):
                            entry.update(status=state, receipt=receipt, reported=False)
                    elif code == 404:
                        entry.update(status='UNKNOWN', receipt=receipt, reported=False)
                except Exception:
                    pass
                if entry['status'] == 'QUEUED' and time.time() >= entry['deadline']:
                    entry.update(status='UNKNOWN', receipt={'relay_error': 'COMPLETION_TIMEOUT_NO_SUCCESS_INFERRED'}, reported=False)
                self.journal.save()
            if not entry.get('reported'):
                self.report(identifier, entry['status'], entry['receipt'], entry.get('remote_request_id'))
                entry['reported'] = True
                self.journal.save()
        value = self.publish('/poll', self.scope)
        requests = value.get('requests', [])
        if not isinstance(requests, list) or len(requests) > 32:
            raise ValueError('Invalid bounded action poll response')
        for request in requests:
            if isinstance(request, dict):
                self.execute_once(request)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, help='Path to owner-only JSON configuration; never supply credentials on the command line')
    parser.add_argument('--once', action='store_true', help='Publish one read-only snapshot and exit; never fetch or execute actions')
    args = parser.parse_args()
    try:
        relay = Relay(private_json(args.config))
    except Exception:
        print('Relay configuration refused; inspect private file ownership, TLS and required fields.', file=sys.stderr)
        return 2
    running = True
    def stop(*_):
        nonlocal running
        running = False
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    interval = relay.config.get('snapshot_interval', 1)
    while running:
        started = time.monotonic()
        try:
            relay.snapshot()
            if not args.once:
                relay.commands()
            print('Relay cycle accepted.', flush=True)
        except Exception:
            # Do not print response bodies, URLs, tracebacks, bearer tokens or action nonces.
            print('Relay cycle unavailable; reconnecting without repeating mapping actions.', file=sys.stderr, flush=True)
        if args.once:
            break
        deadline = started + interval
        while running and time.monotonic() < deadline:
            time.sleep(min(.2, max(0, deadline - time.monotonic())))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
