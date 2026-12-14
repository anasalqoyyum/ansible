#!/bin/bash
set -eu
cd "$(dirname "$0")/.."

sleep() {
    if [[ $1 == 270 ]]; then
        echo cooldown
        return
    fi
    (( $# == 1 && $1 == 30 )) || exit 1
    [[ -n $checks ]] || return 1
    check=${checks:0:1}
    checks=${checks:1}
}

ip() {
    if [[ $1 == link ]]; then
        echo "$*"
    elif [[ $check == E ]]; then
        echo "default via 10.0.0.1 dev eth0"
    elif [[ $check != D ]]; then
        echo "default via 10.0.0.1 dev wlan0"
    fi
}

nmcli() {
    case "$*" in
        "radio wifi") if [[ $check == O ]]; then echo disabled; else echo enabled; fi ;;
        "-g IP4.GATEWAY"* ) if [[ $check != D ]]; then echo 10.0.0.1; fi ;;
        "-g GENERAL.CON-UUID"*) if [[ $check != D ]]; then echo home; fi ;;
        --wait*) echo "$*" ;;
        *) exit 1 ;;
    esac
}

ping() {
    [[ $* == "-n -q -I wlan0 -c 1 -W 2 10.0.0.1" && $check == H ]]
}

run_checks() {
    local checks=$1
    source files/devbox/wifi-recovery wlan0
}

# F fails, H succeeds, D has no profile, E uses Ethernet, O has Wi-Fi off.
output=$(run_checks FFHFFEEEFFOOOFFH)
[[ $output != *--wait* ]]
output=$(run_checks FFFH)
[[ $output == *"connection up uuid home ifname wlan0"* && $output != *"link set"* ]]
output=$(run_checks DDDH)
[[ $output == *"device connect wlan0"* && $output != *"link set"* ]]
output=$(run_checks FFFFF)
[[ $output == *"connection up"*"device disconnect"*"link set wlan0 down"*"link set wlan0 up"*"device connect"*"cooldown"* ]]
