#!/bin/sh
# Run as root, once per machine that takes jobs: docs/setup-user.sh <owner>
# Makes the user that jobs run as, and lets the owner start bleet's own helpers as that user. Nothing else.
set -eu
owner=$1 bleet=/usr/local/bin/bleet
id bleet-jobs >/dev/null 2>&1 || useradd --system --create-home --home-dir /home/bleet-jobs --shell /bin/sh bleet-jobs
chmod 700 /home/bleet-jobs
printf '%s ALL=(bleet-jobs) NOPASSWD: SETENV: %s __hands, %s __as *, %s __signal *\n' "$owner" "$bleet" "$bleet" "$bleet" > /etc/sudoers.d/bleet.new
visudo -qcf /etc/sudoers.d/bleet.new
chmod 440 /etc/sudoers.d/bleet.new
mv /etc/sudoers.d/bleet.new /etc/sudoers.d/bleet
