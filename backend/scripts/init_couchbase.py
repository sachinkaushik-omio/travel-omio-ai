#!/usr/bin/env python3
"""
Initialize Couchbase cluster, bucket, and indexes.

Usage:
    python scripts/init_couchbase.py [--host HOST] [--username USER] [--password PASS]
"""

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


def make_auth_header(username: str, password: str) -> str:
    """Create Basic Auth header for proactive authentication."""
    credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
    return f"Basic {credentials}"


def wait_for_couchbase(host: str, port: int = 8091, max_retries: int = 60) -> bool:
    """Wait for Couchbase HTTP API to be available."""
    url = f"http://{host}:{port}/pools"
    print(f"Checking Couchbase at: {url}")

    for i in range(max_retries):
        try:
            req = urllib.request.urlopen(url, timeout=5)
            req.close()
            print("Couchbase responded successfully")
            return True
        except urllib.error.HTTPError as e:
            if e.code == 401:
                print("Couchbase is running (auth required)")
                return True
            print(f"Waiting for Couchbase... ({i + 1}/{max_retries})")
            time.sleep(3)
        except Exception:
            print(f"Waiting for Couchbase... ({i + 1}/{max_retries})")
            time.sleep(3)
    return False


def initialize_cluster(host: str, port: int, username: str, password: str) -> bool:
    """Initialize the Couchbase cluster using /clusterInit endpoint."""
    # Check if already initialized
    try:
        req = urllib.request.urlopen(f"http://{host}:{port}/pools/default", timeout=5)
        req.close()
        print("Cluster already initialized")
        return True
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print("Cluster already initialized")
            return True
        elif e.code != 404:
            raise
    except Exception:
        pass

    print("Initializing Couchbase cluster...")
    try:
        data = urllib.parse.urlencode({
            'hostname': '127.0.0.1',
            'username': username,
            'password': password,
            'port': 'SAME',
            'services': 'kv,n1ql,index',
            'memoryQuota': 256,
            'indexMemoryQuota': 256,
            'indexerStorageMode': 'forestdb',
            'sendStats': 'false',
        }).encode('utf-8')
        req = urllib.request.Request(f"http://{host}:{port}/clusterInit", data=data, method='POST')
        response = urllib.request.urlopen(req, timeout=60)
        print(f"Cluster initialized: {response.read().decode('utf-8')}")
        return True
    except Exception as e:
        print(f"Cluster init failed: {e}")
        return False


def create_bucket(host: str, port: int, username: str, password: str, bucket_name: str) -> bool:
    """Create the bucket if it doesn't exist."""
    auth = make_auth_header(username, password)

    # Check if bucket exists
    try:
        req = urllib.request.Request(f"http://{host}:{port}/pools/default/buckets/{bucket_name}")
        req.add_header('Authorization', auth)
        urllib.request.urlopen(req, timeout=10)
        print(f"Bucket '{bucket_name}' already exists")
        return True
    except urllib.error.HTTPError as e:
        if e.code != 404:
            return False
    except Exception:
        pass

    # Create bucket
    print(f"Creating bucket '{bucket_name}'...")
    try:
        data = urllib.parse.urlencode({
            'name': bucket_name,
            'bucketType': 'couchbase',
            'ramQuota': 256,
            'replicaNumber': 0,
            'flushEnabled': 1,
        }).encode('utf-8')
        req = urllib.request.Request(f"http://{host}:{port}/pools/default/buckets", data=data, method='POST')
        req.add_header('Authorization', auth)
        urllib.request.urlopen(req, timeout=30)
        print(f"Bucket '{bucket_name}' created")

        # Wait for default scope
        wait_for_scope(host, port, username, password, bucket_name)
        return True
    except Exception as e:
        print(f"Error creating bucket: {e}")
        return False


def wait_for_scope(host: str, port: int, username: str, password: str, bucket_name: str, max_retries: int = 30) -> bool:
    """Wait for _default scope to be available."""
    auth = make_auth_header(username, password)
    print("Waiting for _default scope...")

    for i in range(max_retries):
        try:
            req = urllib.request.Request(f"http://{host}:{port}/pools/default/buckets/{bucket_name}/scopes")
            req.add_header('Authorization', auth)
            response = urllib.request.urlopen(req, timeout=10)
            result = json.loads(response.read().decode('utf-8'))

            for scope in result.get('scopes', []):
                if scope.get('name') == '_default':
                    print("Scope '_default' is ready")
                    return True

            time.sleep(2)
        except Exception:
            time.sleep(2)

    print("Warning: _default scope may not be ready")
    return False


def ensure_rbac_admin(host: str, port: int, username: str, password: str) -> bool:
    """Ensure admin user exists in RBAC with Full Admin role."""
    auth = make_auth_header(username, password)
    print(f"Configuring RBAC for '{username}'...")

    try:
        data = urllib.parse.urlencode({
            'roles': 'admin',
            'password': password,
        }).encode('utf-8')
        req = urllib.request.Request(
            f"http://{host}:{port}/settings/rbac/users/local/{username}",
            data=data,
            method='PUT'
        )
        req.add_header('Authorization', auth)
        urllib.request.urlopen(req, timeout=30)
        print(f"RBAC configured for '{username}'")
        return True
    except Exception as e:
        print(f"RBAC setup error: {e}")
        return False


def create_indexes(host: str, port: int, username: str, password: str, bucket_name: str) -> bool:
    """Create required N1QL indexes."""
    auth = make_auth_header(username, password)

    print("Creating indexes...")

    indexes = [
        f"CREATE PRIMARY INDEX `idx_primary` IF NOT EXISTS ON `{bucket_name}`.`_default`.`_default`",
        f"""CREATE INDEX `idx_user_updated` IF NOT EXISTS
            ON `{bucket_name}`.`_default`.`_default`(`metadata`.`user_id`, `metadata`.`updated_at` DESC)
            WHERE `metadata`.`conversation_id` IS NOT MISSING""",
        f"""CREATE INDEX `idx_updated` IF NOT EXISTS
            ON `{bucket_name}`.`_default`.`_default`(`metadata`.`updated_at` DESC)
            WHERE `metadata`.`conversation_id` IS NOT MISSING""",
    ]

    success = True
    for idx_query in indexes:
        for attempt in range(10):
            try:
                data = urllib.parse.urlencode({'statement': idx_query}).encode('utf-8')
                req = urllib.request.Request(f"http://{host}:8093/query/service", data=data, method='POST')
                req.add_header('Authorization', auth)
                response = urllib.request.urlopen(req, timeout=60)
                result = json.loads(response.read().decode('utf-8'))

                if result.get('status') == 'success':
                    idx_name = idx_query.split('`')[1] if '`' in idx_query else 'index'
                    print(f"Created index: {idx_name}")
                    break

                errors = result.get('errors', [])
                if any('already exists' in str(e.get('msg', '')).lower() for e in errors):
                    print("Index already exists")
                    break
                if any('scope not found' in str(e.get('msg', '')).lower() for e in errors):
                    if attempt < 9:
                        print(f"Query service syncing, retry {attempt + 1}/10...")
                        time.sleep(3)
                        continue

                print(f"Index error: {result}")
                success = False
                break
            except urllib.error.HTTPError as e:
                if e.code == 500 and attempt < 9:
                    print(f"Query service starting, retry {attempt + 1}/10...")
                    time.sleep(3)
                    continue
                print(f"Index error: {e}")
                success = False
                break
            except urllib.error.URLError as e:
                # Connection refused = query service not started yet
                if attempt < 9:
                    print(f"Query service not ready, retry {attempt + 1}/10...")
                    time.sleep(3)
                    continue
                print(f"Index error: {e}")
                success = False
                break
            except Exception as e:
                if attempt < 9:
                    time.sleep(3)
                    continue
                print(f"Index error: {e}")
                success = False
                break

    return success


def main():
    parser = argparse.ArgumentParser(description="Initialize Couchbase")
    parser.add_argument("--host", default=os.environ.get("COUCHBASE_HOST", "localhost"))
    parser.add_argument("--port", type=int, default=8091)
    parser.add_argument("--username", default=os.environ.get("COUCHBASE_USERNAME", "admin"))
    parser.add_argument("--password", default=os.environ.get("COUCHBASE_PASSWORD", "password"))
    parser.add_argument("--bucket", default=os.environ.get("COUCHBASE_BUCKET", "travel_chat"))
    args = parser.parse_args()

    print(f"Connecting to Couchbase at {args.host}:{args.port}...")

    if not wait_for_couchbase(args.host, args.port):
        print("Couchbase not available")
        sys.exit(1)

    if not initialize_cluster(args.host, args.port, args.username, args.password):
        print("Failed to initialize cluster")
        sys.exit(1)

    if not create_bucket(args.host, args.port, args.username, args.password, args.bucket):
        print("Failed to create bucket")
        sys.exit(1)

    ensure_rbac_admin(args.host, args.port, args.username, args.password)

    if not create_indexes(args.host, args.port, args.username, args.password, args.bucket):
        print("Warning: Some indexes may not have been created")

    print("\n" + "=" * 40)
    print("Couchbase initialization complete!")
    print("=" * 40)
    print(f"  Bucket: {args.bucket}")
    print(f"  Web UI: http://{args.host}:8091")


if __name__ == "__main__":
    main()
