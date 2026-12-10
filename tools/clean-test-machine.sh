#!/usr/bin/env bash
# Return a Linux (Debian/Ubuntu/Mint) machine to the state of one that never had PIPanel, to test a fresh install.
#
#   tools/clean-test-machine.sh          # shows what it will remove and asks first
#   tools/clean-test-machine.sh --yes    # no question
#
# Unlike uninstall.sh this removes EVERYTHING PIPanel installed: its data, the apt packages it pulled in (Nginx,
# PHP, dnsmasq, mkcert, MariaDB/MySQL cores, Redis), the ondrej/php repository and the mkcert certificate
# authority. Other tools that use any of these (ddev, Docker projects with mkcert certificates) lose them too.
# Your project folders and the downloaded .deb are not touched.
#
# Run it as your own user; it asks for sudo once.
set -uo pipefail
[ "$(id -u)" -ne 0 ] || { echo "run it as your user, not root (it uses sudo where needed)" >&2; exit 1; }

PKG_RE='^(pipanel|nginx|nginx-common|php[0-9.]*-[a-z0-9-]+|php-common|dnsmasq-base|mkcert|libnss3-tools|mariadb-(server-core|client-core|client)|mysql-(server|client)-core-8\.0|redis-server|redis-tools)$'
mapfile -t PKGS < <(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' 2>/dev/null | awk '$1 ~ /^(ii|rc|iU|iF)/ {print $2}' | grep -E "$PKG_RE" || true)
DIRS=("$HOME/.config/pipanel" "$HOME/.config/devpanel" "$HOME/.local/share/pipanel" "$HOME/.local/share/devpanel"
      "$HOME/.local/state/pipanel" "$HOME/.local/state/devpanel" "$HOME/.cache/pipanel" "$HOME/.cache/devpanel"
      "$HOME/.local/share/mkcert")

echo "Will remove:"
echo "  apt packages : ${PKGS[*]:-(none)}"
echo "  repository   : ondrej/php"
echo "  user data    : ${DIRS[*]}"
echo "  also         : user services, shell blocks (.bashrc .zshrc .profile), autostart, mkcert CA (system + browser)"
if [ "${1:-}" != "--yes" ]; then
  read -r -p "Continue? [y/N] " ans
  [ "$ans" = "y" ] || [ "$ans" = "Y" ] || { echo "Nothing changed."; exit 0; }
fi
sudo -v || exit 1

echo "==> User services"
systemctl --user disable --now pipanel-watch.path pipanel-watch.service 2>/dev/null
for u in "$HOME"/.config/systemd/user/pipanel-*.service; do
  [ -e "$u" ] || continue
  systemctl --user disable --now "$(basename "$u")" 2>/dev/null
  rm -f "$u"
done
rm -f "$HOME"/.config/systemd/user/pipanel-*.path
rm -f "$HOME"/.config/systemd/user/default.target.wants/pipanel-* 2>/dev/null
systemctl --user daemon-reload
systemctl --user reset-failed 2>/dev/null

echo "==> Shell blocks, autostart, menu entries"
for f in "$HOME/.bashrc" "$HOME/.zshrc" "$HOME/.profile" "$HOME/.bash_profile"; do
  [ -f "$f" ] && sed -i '/^# >>> pipanel >>>$/,/^# <<< pipanel <<<$/d' "$f"
done
rm -f "$HOME/.config/autostart/pipanel.desktop" "$HOME/.local/share/applications/pipanel.desktop" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/pipanel.svg"

echo "==> mkcert CA in the browser store"
if command -v certutil >/dev/null && [ -d "$HOME/.pki/nssdb" ]; then
  certutil -d "sql:$HOME/.pki/nssdb" -L 2>/dev/null | sed -n 's/^\(mkcert development CA [0-9]*\) .*/\1/p' |
    while read -r nick; do certutil -d "sql:$HOME/.pki/nssdb" -D -n "$nick"; done
fi

echo "==> User data"
rm -rf "${DIRS[@]}"

echo "==> System (sudo)"
sudo systemctl disable --now nginx 2>/dev/null
for v in $(ls /etc/php 2>/dev/null); do sudo systemctl disable --now "php$v-fpm" 2>/dev/null; done
[ "${#PKGS[@]}" -gt 0 ] && sudo DEBIAN_FRONTEND=noninteractive apt-get purge -y "${PKGS[@]}"
sudo rm -rf /opt/pipanel /usr/lib/pipanel /etc/php /etc/nginx \
  /usr/share/polkit-1/actions/com.pipanel.helper.policy /usr/share/applications/pipanel.desktop \
  /usr/share/icons/hicolor/*/apps/pipanel.* /etc/apparmor.d/local/usr.sbin.mysqld /etc/apparmor.d/local/usr.sbin.mariadbd \
  /etc/sysctl.d/60-pipanel.conf /etc/systemd/resolved.conf.d/pipanel.conf
sudo rm -f /usr/local/share/ca-certificates/mkcert_development_CA_*.crt /usr/local/share/ca-certificates/pipanel-mkcert.crt
sudo update-ca-certificates --fresh >/dev/null 2>&1
sudo rm -f /etc/apt/sources.list.d/ondrej-* /etc/apt/keyrings/ondrej-*
sudo apt-get update -qq
sudo sysctl -w net.ipv4.ip_unprivileged_port_start=1024 >/dev/null
sudo systemctl restart systemd-resolved 2>/dev/null
sudo gtk-update-icon-cache -q /usr/share/icons/hicolor 2>/dev/null
sudo update-desktop-database -q 2>/dev/null

echo "Done. Log out and in (or reboot) before the next test, then:  sudo apt install ./pipanel_*.deb"
