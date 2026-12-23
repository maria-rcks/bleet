#!/bin/bash
# Makes two throwaway Ubuntu machines ready for bench/compare.py. Never run it on a machine you care about.
#   bench/setup.sh caller|worker <caller address> <worker address>
# The caller first. Then its ~/bench/key and ~/bench/hq-access.tgz go to the same place on the worker.
# Servers run on the caller and agents on the worker, so that a dead worker has somebody to notice it.
# bleet itself, its key and its list are not set up here. See the README.
set -eu
role=$1 caller=$2 worker=$3
nomad=2.1.1 beszel=0.21.2 netdata=2.13.1 hq=0.27.0 mutagen=0.18.1
netdata_sum=515f5d1d25061 beszel_sum=7d0b8d9547e36 agent_sum=0359a4c3b9d80 hq_sum=919af81ff78e
stream=11111111-2222-3333-4444-555555555555
own=$([ "$role" = caller ] && echo "$caller" || echo "$worker")
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq rsync parallel zstd openssh-server iproute2 unzip jq >/dev/null 2>&1
mkdir -p ~/bench ~/.ssh && cd ~/bench
sudo systemctl stop bench-nomad bench-agent bench-beszel 2>/dev/null || true
systemctl --user stop bench-hq 2>/dev/null || true
sudo systemctl reset-failed "bench-*" 2>/dev/null || true

get() { [ -f "$1" ] || { curl -fsSL -o "$1.part" "$2" && mv "$1.part" "$1"; }; }
starts() { sha256sum "$1" | grep -q "^$2" || { echo "$1 is not what it should be"; exit 1; }; }
unit() { local name=$1; shift; sudo systemd-run -q --unit="$name" --collect "$@"; }

get nomad.zip "https://releases.hashicorp.com/nomad/$nomad/nomad_${nomad}_linux_amd64.zip"
get nomad.sums "https://releases.hashicorp.com/nomad/$nomad/nomad_${nomad}_SHA256SUMS"
starts nomad.zip "$(awk '/_linux_amd64.zip/{print $1}' nomad.sums)"
unzip -oq nomad.zip nomad
{
  echo "data_dir = \"/opt/nomad\""
  echo "bind_addr = \"$own\""
  if [ "$role" = caller ]; then echo 'server { enabled = true, bootstrap_expect = 1 }'
  else printf 'client { enabled = true, servers = ["%s"]\ngc_max_allocs = 2000 }\nplugin "raw_exec" { config { enabled = true } }\n' "$caller"; fi
} | sed 's/{ \(.*\), \(.*\) }$/{\n\1\n\2\n}/' > nomad.hcl
unit bench-nomad "$PWD/nomad" agent -config "$PWD/nomad.hcl"

get netdata.run "https://github.com/netdata/netdata/releases/download/v$netdata/netdata-x86_64-v$netdata.gz.run"
starts netdata.run $netdata_sum
[ -f /opt/netdata/bin/netdata ] && [ -d /opt/netdata/etc/netdata ] || sudo sh netdata.run --nox11 --quiet --accept -- --dont-start-it --disable-telemetry >/dev/null 2>&1
if [ "$role" = caller ]; then printf '[%s]\n  enabled = yes\n' $stream; else printf '[stream]\n  enabled = yes\n  destination = %s:19999\n  api key = %s\n' "$caller" $stream; fi | sudo tee /opt/netdata/etc/netdata/stream.conf >/dev/null
sudo systemctl restart netdata

get hq.tgz "https://github.com/It4innovations/hyperqueue/releases/download/v$hq/hq-v$hq-linux-x64.tar.gz"
starts hq.tgz $hq_sum
tar xzf hq.tgz

get beszel-agent.tgz "https://github.com/henrygd/beszel/releases/download/v$beszel/beszel-agent_linux_amd64.tar.gz"
starts beszel-agent.tgz $agent_sum
tar xzf beszel-agent.tgz beszel-agent
if [ "$role" = caller ]; then
  get beszel.tgz "https://github.com/henrygd/beszel/releases/download/v$beszel/beszel_linux_amd64.tar.gz"
  starts beszel.tgz $beszel_sum
  tar xzf beszel.tgz beszel
  unit bench-beszel --uid="$USER" --working-directory="$PWD" -E USER_EMAIL=bench@example.test -E USER_PASSWORD=bench-only "$PWD/beszel" serve --http "$caller:8190"
  for _ in $(seq 40); do curl -fs "http://$caller:8190/api/health" >/dev/null && break; sleep 0.5; done
  api() { curl -fsS -H "Authorization: ${token:-}" -H 'Content-Type: application/json' "$@"; }
  auth=$(api -d '{"identity":"bench@example.test","password":"bench-only"}' "http://$caller:8190/api/collections/users/auth-with-password")
  token=$(jq -r .token <<< "$auth") user=$(jq -r .record.id <<< "$auth")
  hub=$(api "http://$caller:8190/api/beszel/info" | jq -r .key)
  if [ "$(api "http://$caller:8190/api/collections/systems/records" | jq .totalItems)" = 0 ]; then
    for m in "caller $caller" "worker $worker"; do
      api -d "{\"name\":\"${m% *}\",\"host\":\"${m#* }\",\"port\":\"45876\",\"users\":[\"$user\"]}" "http://$caller:8190/api/collections/systems/records" >/dev/null
    done
  fi
  [ -f ~/.ssh/bench ] || ssh-keygen -q -t ed25519 -N '' -f ~/.ssh/bench
  cat > ~/.ssh/config <<E
Host worker
  HostName $worker
  User $USER
  IdentityFile ~/.ssh/bench
  StrictHostKeyChecking accept-new
  ControlMaster auto
  ControlPath ~/.ssh/cm-%r@%h
  ControlPersist 10m
E
  { echo "$hub"; cat ~/.ssh/bench.pub; } > key
  get mutagen.tgz "https://github.com/mutagen-io/mutagen/releases/download/v$mutagen/mutagen_linux_amd64_v$mutagen.tar.gz"
  get mutagen.sums "https://github.com/mutagen-io/mutagen/releases/download/v$mutagen/SHA256SUMS"
  starts mutagen.tgz "$(awk '/ mutagen_linux_amd64_v/{print $1}' mutagen.sums)"
  tar xzf mutagen.tgz
  rm -rf ~/.hq-server
  systemd-run --user -q --collect --unit=bench-hq "$PWD/hq" server start --host "$caller"
  for _ in $(seq 40); do [ -e ~/.hq-server/hq-current/access.json ] && break; sleep 0.25; done
  tar -C ~ -czhf hq-access.tgz .hq-server
else
  hub=$(sed -n 1p key)
  grep -qF "$(sed -n 2p key)" ~/.ssh/authorized_keys 2>/dev/null || sed -n 2p key >> ~/.ssh/authorized_keys
  chmod 600 ~/.ssh/authorized_keys
  sudo systemctl start ssh
  rm -rf ~/.hq-server && tar -C ~ -xzf hq-access.tgz
  systemd-run --user -q --collect --unit=bench-hq -p Restart=always "$PWD/hq" worker start
fi
unit bench-agent --uid="$USER" -E "KEY=$hub" -E "LISTEN=$own:45876" "$PWD/beszel-agent"
echo "$role is ready"
