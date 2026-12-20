#!/usr/bin/env python3
"""Read-only backend/DNS/TLS/auth diagnostics; never sends hardware telemetry."""
from __future__ import annotations

import argparse
import getpass
import ipaddress
import json
import os
from pathlib import Path
import socket
import ssl
import stat
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener


def validate_origin(value):
    parsed = urlsplit(value)
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password
            or parsed.path not in ('', '/') or parsed.query or parsed.fragment or any(c.isspace() for c in value)):
        raise ValueError('Use an HTTP(S) origin without a path, query, fragment or credentials.')
    try:
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
    except ValueError:
        raise ValueError('Invalid origin port.') from None
    if not 1 <= port <= 65535:
        raise ValueError('Invalid origin port.')
    try:
        loopback = ipaddress.ip_address(parsed.hostname).is_loopback
    except ValueError:
        loopback = parsed.hostname == 'localhost'
    if parsed.scheme != 'https' and not loopback:
        raise ValueError('Remote connections require HTTPS with certificate and hostname verification.')
    return value.rstrip('/'), parsed.hostname, port


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, origin, *, ca_file=None, timeout=5):
        self.origin, self.hostname, self.port = validate_origin(origin)
        context = ssl.create_default_context()
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        if ca_file:
            context.load_verify_locations(cafile=ca_file)
        # Diagnose the direct configured path, not a shell HTTP(S)_PROXY tunnel.
        self.opener = build_opener(ProxyHandler({}), HTTPSHandler(context=context), NoRedirect)
        self.timeout = timeout

    def request(self, path, *, token=None, payload=None):
        if path not in ('/api/v1/health', '/api/v1/auth/login', '/api/v1/auth/me', '/api/v1/auth/logout'):
            raise ValueError('Diagnostics are restricted to existing health/authentication APIs.')
        headers = {'Accept': 'application/json', 'X-ReInspect-Application': 'integration'}
        if token:
            if any(character.isspace() for character in token):
                raise ValueError('Invalid bearer token format.')
            headers['Authorization'] = 'Bearer ' + token
        body = None if payload is None else json.dumps(payload).encode()
        if body is not None:
            headers['Content-Type'] = 'application/json'
        start = time.perf_counter()
        with self.opener.open(Request(self.origin + path, data=body, headers=headers), timeout=self.timeout) as response:
            data = response.read(1024 * 1024 + 1)
            if len(data) > 1024 * 1024:
                raise ValueError('Unexpectedly large diagnostics response.')
            return json.loads(data), round((time.perf_counter() - start) * 1000, 2)


def read_token(path):
    token_path = Path(path).expanduser()
    if token_path.is_symlink() or not token_path.is_file():
        raise ValueError('Token file must be a regular file, not a symbolic link.')
    details = token_path.stat()
    if os.name == 'posix' and (stat.S_IMODE(details.st_mode) & 0o077 or details.st_uid != os.getuid()):
        raise ValueError('Token file must be owned by the current user and accessible only to that user (chmod 600).')
    if details.st_size > 8192:
        raise ValueError('Token file is too large.')
    token = token_path.read_text().strip()
    if not token or any(character.isspace() for character in token):
        raise ValueError('Token file must contain one nonempty bearer token.')
    return token


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--origin', default=os.environ.get('REINSPECT_BACKEND_ORIGIN', 'http://127.0.0.1:8790'))
    parser.add_argument('--ca-file', default=os.environ.get('REINSPECT_CA_FILE'), help='Additional trusted CA certificate file; verification stays enabled.')
    parser.add_argument('--token-file', default=os.environ.get('REINSPECT_INTEGRATION_TOKEN_FILE'), help='Private integration bearer token file; never pass a token on the command line.')
    parser.add_argument('--login', action='store_true', help='Prompt for integration credentials, verify a temporary session, and revoke that session on completion.')
    parser.add_argument('--require-auth', action='store_true', help='Fail if an integration credential has not been supplied.')
    parser.add_argument('--property-id', help='Require an active, unexpired integration membership in this property.')
    parser.add_argument('--timeout', type=float, default=5, help='Per-request timeout in seconds (1–30).')
    args = parser.parse_args(argv)
    client, token, temporary = None, None, False
    exit_code = 0
    try:
        if not 1 <= args.timeout <= 30:
            raise ValueError('Timeout must be between 1 and 30 seconds.')
        if args.login and args.token_file:
            raise ValueError('Choose --login or --token-file, not both.')
        client = Client(args.origin, ca_file=args.ca_file, timeout=args.timeout)
        started = time.perf_counter()
        resolved = socket.getaddrinfo(client.hostname, client.port, type=socket.SOCK_STREAM)
        print('DNS: resolved ' + str(len({item[4][0] for item in resolved})) + ' address(es); ' + str(round((time.perf_counter() - started) * 1000, 2)) + ' ms.')
        health, latency = client.request('/api/v1/health')
        if health.get('status') != 'ok' or health.get('physical_dispatch_enabled') is not False or health.get('allow_live_connection') is not False:
            raise ValueError('Backend health or physical-operation safety flags do not match.')
        print('Backend: healthy; measured HTTP round trip ' + str(latency) + ' ms (not robot/control latency).')
        print('Transport: ' + ('HTTPS; certificate and hostname verified.' if client.origin.startswith('https:') else 'HTTP on loopback only. Remote integration requires HTTPS.'))
        if args.token_file:
            token = read_token(args.token_file)
        elif args.login:
            username = input('Integration username: ').strip()
            password = getpass.getpass('Integration password: ')
            try:
                result, _ = client.request('/api/v1/auth/login', payload={'email': username, 'password': password, 'application': 'integration'})
            finally:
                password = None
            token = result.get('token')
            temporary = bool(token)
            if not token:
                raise ValueError('Authentication did not return a session token.')
        if token:
            identity, _ = client.request('/api/v1/auth/me', token=token)
            if identity.get('role') != 'integration' or identity.get('active') is not True:
                raise ValueError('An active dedicated integration account is required.')
            from datetime import datetime, timezone
            at = datetime.now(timezone.utc)
            def unexpired(membership):
                expiry = membership.get('expires_at')
                if not expiry:
                    return True
                try:
                    return datetime.fromisoformat(expiry.replace('Z', '+00:00')) > at
                except (ValueError, TypeError):
                    return False
            scopes = [m for m in identity.get('memberships', []) if m.get('state') == 'active' and m.get('access_granted') is True and unexpired(m)]
            if args.property_id and not any(m.get('property_id') == args.property_id for m in scopes):
                raise ValueError('Integration identity is not authorized for the requested property.')
            if not scopes:
                raise ValueError('Integration account has no active property scope.')
            print('Authentication: active integration role and ' + ('requested property scope' if args.property_id else 'active property scope') + ' verified. No token or personal account data printed.')
        elif args.require_auth or args.property_id:
            raise ValueError('Authentication was not checked. Supply --login or a private --token-file.')
        else:
            print('Authentication: not checked; use --login --require-auth to verify the dedicated account.')
        print('No telemetry, camera heartbeat, streaming session, map or physical command was sent.')
    except HTTPError as error:
        reasons = {301: 'Redirect refused.', 302: 'Redirect refused.', 307: 'Redirect refused.', 308: 'Redirect refused.',
                   401: 'Credential missing, invalid or expired.', 403: 'Role/application/origin denied.',
                   404: 'Expected API route not found.', 429: 'Authentication rate limit reached; wait before retrying.'}
        print(f'Connection validation failed: HTTP {error.code}. ' + reasons.get(error.code, 'Inspect the backend/proxy logs without exposing credentials.'), file=sys.stderr)
        exit_code = 1
    except (URLError, ssl.SSLError):
        print('Connection validation failed: DNS, TLS, firewall or connection failure. Check the configured origin, trusted CA, laptop reachability and private proxy configuration. TLS verification remains enabled.', file=sys.stderr)
        exit_code = 1
    except (OSError, ValueError) as error:
        print('Connection validation failed: ' + str(error), file=sys.stderr)
        exit_code = 1
    finally:
        if temporary and client and token:
            try:
                client.request('/api/v1/auth/logout', token=token, payload={})
                print('Temporary diagnostics login session revoked.')
            except Exception:
                print('Temporary session revocation could not be confirmed; revoke it locally or rotate the service credential before deployment.', file=sys.stderr)
                exit_code = 1
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
