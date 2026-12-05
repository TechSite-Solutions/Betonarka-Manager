#!/usr/bin/env bash
set -euo pipefail

backup() {
    local destination=$1 recipient=$2 archive pending stamp name cleanup
    umask 077
    exec 3>"$destination/.backup.lock"
    flock -n 3

    stamp=$(date -u +%Y%m%dT%H%M%SZ)
    pending=$(mktemp "$destination/.betonarka-$stamp.XXXXXX")
    printf -v cleanup 'rm -f -- %q' "$pending"
    trap "$cleanup" EXIT
    /usr/local/bin/betonarka-compose exec -T db pg_dump -U betonarka -d betonarka \
        --format=custom --no-owner --no-acl |
        age --encrypt --recipient "$recipient" > "$pending"
    test -s "$pending"
    name="${pending##*/}"
    archive="$destination/${name#.}.dump.age"
    mv -T -- "$pending" "$archive"
    trap - EXIT
    printf '%s\n' "${archive##*/}"
}

verify() {
    local archive=$1 container id attempt
    container="betonarka-restore-$(openssl rand -hex 8)"
    id=$(docker run --detach --rm --name "$container" --network none \
        --tmpfs /var/lib/postgresql/data:rw,nosuid,nodev \
        --env POSTGRES_HOST_AUTH_METHOD=trust --env POSTGRES_DB=betonarka_restore postgres:17)
    trap "docker stop '$id' >/dev/null" EXIT

    for ((attempt=0; attempt<30; attempt++)); do
        if docker exec "$id" pg_isready -h 127.0.0.1 -U postgres -d betonarka_restore >/dev/null; then
            age --decrypt --identity - "$archive" |
                docker exec -i "$id" pg_restore -U postgres -d betonarka_restore \
                    --exit-on-error --single-transaction --no-owner --no-acl
            docker exec "$id" psql -U postgres -d betonarka_restore -v ON_ERROR_STOP=1 \
                -c "SELECT (SELECT count(*) FROM django_migrations) AS migrations,
                           (SELECT count(*) FROM core_plant) AS plants,
                           (SELECT count(*) FROM orders_order) AS orders,
                           (SELECT count(*) FROM core_auditevent) AS audit_events;"
            return
        fi
        sleep 1
    done
    printf 'The temporary PostgreSQL server did not become ready.\n' >&2
    return 1
}

case "$1" in
    backup) backup "$2" "$3" ;;
    verify) verify "$2" ;;
    *) exit 2 ;;
esac
