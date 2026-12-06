#!/usr/bin/env bash
# Run as root: bash install-web-publisher.sh PROJECT PUBLIC_KEY_FILE
set -euo pipefail
[[ $EUID == 0 && $# == 2 ]]
project=$1
[[ $project =~ ^[a-z][a-z0-9-]{0,19}$ ]]
account=$project-web-deploy
web=/srv/$project-web
home=/var/lib/$account
receiver=/usr/local/libexec/$project-receive-web
source_dir=$(cd "$(dirname "$0")" && pwd)
[[ -L "$web/current" && -s "$web/current/index.html" ]]
read -r key_type key_data _ < "$2"
[[ $key_type == ssh-ed25519 && $key_data =~ ^[A-Za-z0-9+/=]+$ ]]
ssh-keygen -lf "$2" >/dev/null

if ! id "$account" >/dev/null 2>&1; then
    useradd --system --user-group --no-create-home --home-dir "$home" --shell /bin/sh "$account"
fi
[[ $(getent passwd "$account" | cut -d: -f6) == "$home" ]]
install -d -o root -g root -m 755 "$home" "$home/.ssh"
mkdir -p "$(dirname "$receiver")"
install -o root -g root -m 755 "$source_dir/receive-web.py" "$receiver"
install -d -o "$account" -g "$account" -m 755 "$web/actions"
# Preserve the active content when delegating future switches to the publisher.
if [[ $(readlink "$web/current") != "$web/actions/live" ]]; then
    old=$(readlink -f "$web/current")
    ln -sfnT "$old" "$web/actions/live"
    scratch=$(mktemp -d "$web/.publisher-XXXXXXXX")
    trap 'rmdir "$scratch"' EXIT
    ln -s "$web/actions/live" "$scratch/current"
    mv -Tf "$scratch/current" "$web/current"
fi
key_file=$(mktemp "$home/.ssh/.key-XXXXXXXX")
printf 'restrict,command="%s %s" %s %s\n' "$receiver" "$web/actions" "$key_type" "$key_data" > "$key_file"
chmod 644 "$key_file"
mv -Tf "$key_file" "$home/.ssh/authorized_keys"
