# -*- coding: utf-8 -*-
"""Filter used by the SSH guard (tasks/ssh_guard.yml).

``ufw_ssh_verdict`` walks the effective rule set in the order the role
applies it and returns the action of the first rule that matches the SSH
connection Ansible is using, the way UFW evaluates incoming packets.
Only the Python standard library is used.
"""

from __future__ import absolute_import, division, print_function

__metaclass__ = type

import ipaddress
import re
from itertools import product

from ansible.errors import AnsibleFilterError

# Field order and defaults, as in tasks/ufw_service.yml.
FIELDS = (
    ("rule", "allow"),
    ("proto", ""),
    ("src", "any"),
    ("from_port", ""),
    ("dest", "any"),
    ("port", ""),
    ("direction", ""),
    ("interface", ""),
    ("interface_in", ""),
    ("interface_out", ""),
    ("route", ""),
    ("name", ""),
    ("insert", ""),
    ("insert_relative_to", ""),
)

UNSET = (None, "")


def _as_list(value):
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _truthy(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "yes", "on", "1")


def _all(results):
    """Combine tri-state results: False wins, then None (unknown), then True."""
    if False in results:
        return False
    if None in results:
        return None
    return True


def _address_matches(spec, address):
    if spec in UNSET or str(spec).lower() == "any":
        return True
    try:
        network = ipaddress.ip_network(str(spec), strict=False)
    except ValueError:
        return False  # invalid addresses are rejected by the dry run
    return address.version == network.version and address in network


def _port_matches(spec, port):
    """Match a port spec such as 22, "22", "60000:61000" or "22,80:90"."""
    for part in str(spec).split(","):
        part = part.strip()
        try:
            if ":" in part:
                low, high = part.split(":", 1)
                if int(low) <= port <= int(high):
                    return True
            elif int(part) == port:
                return True
        except ValueError:
            continue
    return False


def _proto_matches(proto):
    return proto in UNSET or str(proto).lower() in ("any", "tcp")


def _profile_entries(info):
    """Port entries from the output of `ufw app info`, e.g. ["22/tcp"]."""
    match = re.search(r"^Ports?:\s*\n(.*)", info, re.MULTILINE | re.DOTALL)
    return match.group(1).split() if match else []


def _profile_matches(name, port, profiles):
    """Match an application profile; entries look like 22/tcp, 80,443/tcp, 53."""
    info = profiles.get(str(name))
    if info is None:
        return None
    for entry in _profile_entries(info):
        ports, _, proto = str(entry).partition("/")
        if _proto_matches(proto) and _port_matches(ports, port):
            return True
    return False


def _match(fields, conn):
    """Return True, False or None (cannot tell) for an incoming SSH packet."""
    if fields["route"] not in UNSET and _truthy(fields["route"]):
        return False
    direction = str(fields["direction"]).lower()
    if direction in ("out", "outgoing") or fields["interface_out"] not in UNSET:
        return False

    results = [
        _address_matches(fields["src"], conn["client"]),
        _address_matches(fields["dest"], conn["server"]),
    ]

    for iface in (fields["interface"], fields["interface_in"]):
        if iface not in UNSET:
            results.append(None if not conn["interface"] else str(iface) == conn["interface"])

    # The client's source port is ephemeral: a rule with from_port may or
    # may not match.
    if fields["from_port"] not in UNSET:
        results.append(None)

    if fields["name"] not in UNSET:
        results.append(_profile_matches(fields["name"], conn["port"], conn["profiles"]))
    else:
        results.append(_proto_matches(fields["proto"]))
        if fields["port"] not in UNSET:
            results.append(_port_matches(fields["port"], conn["port"]))

    return _all(results)


def _expand(rules):
    """Yield (service, fields) in the order the role applies the rules."""
    ordered = []
    for service, definition in rules.items():
        definition = definition or {}
        lists = [_as_list(definition.get(key, default)) for key, default in FIELDS]
        for combo in product(*lists):
            fields = dict(zip((key for key, _ in FIELDS), combo))
            entry = (service, fields)
            insert = fields["insert"]
            relative = fields["insert_relative_to"]
            # During a rebuild only `insert` relative to zero has an effect
            # (see README, "Rule order").
            if insert not in UNSET and relative in UNSET + ("zero",):
                try:
                    ordered.insert(max(int(insert) - 1, 0), entry)
                    continue
                except ValueError:
                    pass
            ordered.append(entry)
    return ordered


def _describe(service, fields):
    parts = [str(fields["rule"])]
    for key in ("src", "dest", "port", "proto", "name", "interface", "interface_in", "from_port"):
        if fields[key] not in UNSET and not (key in ("src", "dest") and str(fields[key]) == "any"):
            parts.append("%s=%s" % (key, fields[key]))
    return "%s: %s" % (service, " ".join(parts))


def ufw_ssh_verdict(rules, connection, interface="", profiles=None, default_policy="DROP"):
    """Decide whether ``rules`` keep the SSH connection open.

    connection     -- the value of SSH_CONNECTION on the target host:
                      "client_ip client_port server_ip server_port"
    interface      -- interface the client is reached through ('' if unknown)
    profiles       -- {profile name: output of `ufw app info <name>`}
    default_policy -- DEFAULT_INPUT_POLICY from /etc/default/ufw

    Returns a dict: allowed (bool), rule (str or None), reason (str).
    """
    try:
        client, _, server, port = str(connection).split()[:4]
        conn = {
            "client": ipaddress.ip_address(client.split("%")[0]),
            "server": ipaddress.ip_address(server.split("%")[0]),
            "port": int(port),
            "interface": interface or "",
            "profiles": profiles or {},
        }
    except ValueError as exc:
        raise AnsibleFilterError("ufw_ssh_verdict: cannot parse SSH_CONNECTION %r: %s" % (connection, exc))

    for service, fields in _expand(rules or {}):
        matched = _match(fields, conn)
        action = str(fields["rule"]).lower()
        if action in ("allow", "limit") and matched is True:
            return {
                "allowed": True,
                "rule": _describe(service, fields),
                "reason": "allowed by %s" % _describe(service, fields),
            }
        # A deny that may match is treated as a match: the guard errs on
        # the side of keeping access.
        if action in ("deny", "reject") and matched in (True, None):
            return {
                "allowed": False,
                "rule": _describe(service, fields),
                "reason": "%s by %s" % ("blocked" if matched else "possibly blocked", _describe(service, fields)),
            }

    allowed = str(default_policy).upper() == "ACCEPT"
    return {
        "allowed": allowed,
        "rule": None,
        "reason": "no rule matches; default incoming policy is %s" % str(default_policy).upper(),
    }


class FilterModule(object):
    def filters(self):
        return {"ufw_ssh_verdict": ufw_ssh_verdict}
