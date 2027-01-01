#!/bin/sh
# Installs burst, or updates it, for the current user only. No root, nothing of the system is touched:
#   curl -fsSL https://raw.githubusercontent.com/Vitrixxl/burst/main/install.sh | sh
#
# It goes to ~/.local/share/burst (about 800 MB) and is turned on. `burst off` goes back to the Rust you had, `burst uninstall` removes it.
#   BURST_VERSION=v10   this version rather than the latest
#   BURST_OFF=1         install without turning it on
set -eu

repo=https://github.com/Vitrixxl/burst
home=${BURST_HOME:-${HOME:?}/.local/share/burst}
bin=${BURST_BIN:-${HOME:?}/.local/bin}

stop() { printf 'burst: %s\n' "$1" >&2; exit 1; }
has() { command -v "$1" > /dev/null 2>&1; }

# What to type to get a missing package, with the package manager found here
get_it() {
    if has apt-get; then echo "sudo apt install $1"; elif has dnf; then echo "sudo dnf install $1"; elif has pacman; then echo "sudo pacman -S $1"
    elif has zypper; then echo "sudo zypper install $1"; else echo "install $1"; fi
}

fits() {
    [ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ] || stop "only Linux on x86-64 is supported, this is $(uname -s) on $(uname -m)"
    glibc=$(getconf GNU_LIBC_VERSION 2> /dev/null | awk '{print $2}') || glibc=
    [ -n "$glibc" ] || stop "this system does not use glibc (Alpine and other musl systems are not supported)"
    echo "$glibc" | awk -F. '{exit !($1 > 2 || ($1 == 2 && $2 >= 39))}' ||
        stop "glibc 2.39 or later is needed, this is $glibc. Ubuntu 24.04, Debian 13, Fedora 40, or later, are fine"
    for flag in avx2 bmi1 bmi2 fma movbe; do
        grep -qm1 "^flags.*[[:space:]]$flag\([[:space:]]\|\$\)" /proc/cpuinfo || stop "this processor is too old: it lacks $flag (Intel since 2013 and AMD since 2015 have it)"
    done
    has zstd || stop "zstd is needed to unpack it: $(get_it zstd)"
    has tar || stop "tar is needed to unpack it: $(get_it tar)"
    has curl || has wget || stop "curl or wget is needed: $(get_it curl)"
    has cc || stop "a C compiler is needed, as for any Rust: $(get_it gcc)"
}

fetch() { # <url> <file>
    if has curl; then if [ -t 2 ]; then curl -fL --retry 3 --progress-bar -o "$2" "$1"; else curl -fsSL --retry 3 -o "$2" "$1"; fi
    else wget -q -O "$2" "$1"; fi
}

latest() { # the address that `releases/latest` leads to ends with the version; no call to the API, which refuses after 60 an hour
    if has curl; then curl -fsSLI -o /dev/null -w '%{url_effective}' "$repo/releases/latest"
    else wget -S --spider "$repo/releases/latest" 2>&1 | awk 'tolower($1) == "location:" {u = $2} END {print u}'; fi | sed 's#.*/##'
}

main() {
    fits
    # Two installations would fight for the same links
    if [ -e "$HOME/.local/share/apps/burst/app.json" ]; then stop "already installed by Software. Update it there, or with: pkg update burst"; fi
    version=${BURST_VERSION:-$(latest)} || version=
    case "$version" in v[0-9]*) ;; *) stop "the latest version was not found at $repo/releases. Is the network up?";; esac
    number=${version#v}
    if [ -x "$home/$number/burst/bin/burst" ] && [ "$(readlink "$home/current" 2> /dev/null)" = "$number" ]; then
        echo "burst $number is already installed."
    else
        mkdir -p "$home" "$bin"
        free=$(df -Pk "$home" | awk 'NR == 2 {print int($4 / 1024)}')
        [ "$free" -ge 1100 ] || stop "1.1 GB of free space is needed in $home, $free MB are left"
        work=$(mktemp -d "$home/.new.XXXXXX"); trap 'rm -rf "${work:?}"' EXIT; trap 'exit 1' HUP INT TERM
        file=burst-$version-x86_64-linux-gnu.tar.zst
        echo "Downloading burst $number..."
        from=${BURST_FROM:-$repo/releases/download/$version}
        fetch "$from/$file.sha256" "$work/sum" || stop "$from/$file.sha256 could not be downloaded"
        fetch "$from/$file" "$work/$file" || stop "$from/$file could not be downloaded"
        want=$(awk '{print $1; exit}' "$work/sum"); got=$(sha256sum "$work/$file" | awk '{print $1}')
        [ -n "$want" ] && [ "$want" = "$got" ] || stop "the download is damaged (sha256 $got, expected $want): nothing was changed, try again"
        mkdir "$work/to"; zstd -dcq "$work/$file" | tar -xf - -C "$work/to"
        "$work/to/burst/bin/burst" check > /dev/null || stop "it does not work on this system: nothing was changed"
        # The version in use until now stays until the next update: a build may be running with it
        before=$(readlink "$home/current" 2> /dev/null) || before=
        for old in "$home"/[0-9]*; do
            if [ -x "$old/burst/bin/burst" ] && [ "${old##*/}" != "$before" ]; then rm -rf "${home:?}/${old##*/}"; fi
        done
        mv "$work/to" "$home/$number"
        ln -s "$number" "$work/current"; mv -fT "$work/current" "$home/current"
        echo "burst $number is installed in $home"
    fi
    if [ -e "$bin/burst" ] && [ ! -L "$bin/burst" ]; then stop "$bin/burst exists and is not ours: turn burst on with $home/current/burst/bin/burst on"; fi
    ln -sfn "$home/current/burst/bin/burst" "$bin/burst"
    if [ -n "${BURST_OFF:-}" ]; then echo "Turn it on with: $bin/burst on"; else "$bin/burst" on; fi
}

# Everything is read before anything runs: a download cut in the middle does nothing
main
