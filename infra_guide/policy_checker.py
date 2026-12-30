"""
Policy-as-code checker - validates infrastructure against defined policies.
"""

import json
import re
from typing import Any, Dict, List, Set
from rich.console import Console
from rich.markup import escape
from rich.table import Table
from rich.panel import Panel
from rich import box

# Attribute that must be true for each type that supports encryption at rest.
ENCRYPTION_ATTRIBUTES = {
    "aws_db_instance": "storage_encrypted",
    "aws_docdb_cluster": "storage_encrypted",
    "aws_ebs_volume": "encrypted",
    "aws_efs_file_system": "encrypted",
    "aws_elasticache_replication_group": "at_rest_encryption_enabled",
    "aws_neptune_cluster": "storage_encrypted",
    "aws_rds_cluster": "storage_encrypted",
    "aws_redshift_cluster": "encrypted",
}
REQUIRED_TAGS = ("Environment", "Owner")
INSTANCE_KEY_RE = re.compile(r'\[(?:\d+|"(?:[^"\\]|\\.)*")\]')


def _blocks(value: Any) -> List[Dict[str, Any]]:
    """Normalize a nested block, which plan JSON represents as a list of objects."""
    if isinstance(value, dict):
        return [value]
    return [item for item in value or [] if isinstance(item, dict)]


def _is_true(value: Any) -> bool:
    """Accept real booleans and the string form some providers use."""
    return value is True or value == "true"


def _has_public_acl(values: Dict[str, Any]) -> bool:
    return str(values.get("acl") or "").startswith("public")


def _is_encrypted(resource_type: str, values: Dict[str, Any]) -> bool:
    if resource_type == "aws_instance":
        root = _blocks(values.get("root_block_device"))
        disks = root + _blocks(values.get("ebs_block_device"))
        return bool(root) and all(_is_true(disk.get("encrypted")) for disk in disks)
    return _is_true(values.get(ENCRYPTION_ATTRIBUTES[resource_type]))


def _has_required_tags(values: Dict[str, Any]) -> bool:
    # tags_all also contains the provider's default_tags.
    tags = {**(values.get("tags_all") or {}), **(values.get("tags") or {})}
    return all(tags.get(name) for name in REQUIRED_TAGS)


def _allows_public_ingress(resource_type: str, values: Dict[str, Any]) -> bool:
    if resource_type == "aws_security_group_rule":
        rules = [values] if values.get("type") == "ingress" else []
    elif resource_type == "aws_vpc_security_group_ingress_rule":
        rules = [{"cidr_blocks": [values.get("cidr_ipv4"), values.get("cidr_ipv6")]}]
    else:
        rules = _blocks(values.get("ingress"))
    return any(
        str(cidr or "").endswith("/0")
        for rule in rules
        for key in ("cidr_blocks", "ipv6_cidr_blocks")
        for cidr in rule.get(key) or []
    )


def _has_versioning(resource_type: str, values: Dict[str, Any]) -> bool:
    if resource_type == "aws_s3_bucket_versioning":
        blocks = _blocks(values.get("versioning_configuration"))
        return any(block.get("status") == "Enabled" for block in blocks)
    return any(_is_true(block.get("enabled")) for block in _blocks(values.get("versioning")))


def _versioning_references(data: Dict[str, Any]) -> Dict[str, List[str]]:
    """Map each aws_s3_bucket_versioning config address to what its bucket refers to."""
    found = {}
    modules = [("", (data.get("configuration") or {}).get("root_module") or {})]
    while modules:
        prefix, module = modules.pop()
        for name, call in (module.get("module_calls") or {}).items():
            modules.append((f"{prefix}module.{name}.", call.get("module") or {}))
        for item in module.get("resources") or []:
            if item.get("type") != "aws_s3_bucket_versioning":
                continue
            bucket = (item.get("expressions") or {}).get("bucket") or {}
            references = list(bucket.get("references") or [])
            if "each.value" in references:
                references += (item.get("for_each_expression") or {}).get("references") or []
            found[f"{prefix}{item['type']}.{item.get('name', '')}"] = references
    return found


def _separately_versioned_buckets(data: Dict[str, Any], resources: List[Dict]) -> Set[str]:
    """
    Return addresses of buckets versioned by an aws_s3_bucket_versioning resource.

    Buckets are matched by name, or by reference when the name is not known
    until apply. Anything that cannot be matched is left out, so it stays flagged.
    """
    references = _versioning_references(data)
    names = set()
    addresses = set()
    for item in resources:
        if item["type"] != "aws_s3_bucket_versioning" or not _has_versioning(
            item["type"], item["values"]
        ):
            continue
        if item["values"].get("bucket"):
            names.add(item["values"]["bucket"])
            continue
        # Split "module.m[0].aws_s3_bucket_versioning.v[1]" into module, name and key.
        module, _, tail = item["address"].rpartition("aws_s3_bucket_versioning.")
        key = INSTANCE_KEY_RE.search(tail)
        targets = set()
        for reference in references.get(INSTANCE_KEY_RE.sub("", item["address"]), []):
            match = re.match(r"aws_s3_bucket\.[\w-]+", reference)
            if match:
                explicit_key = INSTANCE_KEY_RE.match(reference, match.end())
                targets.add((match.group(), explicit_key.group() if explicit_key else ""))
        # "b[1]" is also listed as plain "b", so an explicit key takes priority.
        targets = {target for target in targets if target[1]} or targets
        if len(targets) != 1:
            continue
        bucket, explicit = targets.pop()
        if explicit:
            addresses.add(module + bucket + explicit)
        else:
            addresses.add(module + bucket)
            if key:
                addresses.add(module + bucket + key.group())
    return addresses | {
        item["address"]
        for item in resources
        if item["type"] == "aws_s3_bucket" and item["values"].get("bucket") in names
    }


class PolicyChecker:
    """Validates infrastructure against security and compliance policies."""

    def __init__(self):
        """Initialize policy checker."""
        self.console = Console()
        self.policies = self._load_builtin_policies()

    def _load_builtin_policies(self) -> List[Dict[str, Any]]:
        """
        Load built-in security and compliance policies.

        Each policy lists the exact resource types it covers, or uses a
        "prefix*" pattern. Its check receives the resource type and values.

        Returns:
            List of policy rules
        """
        return [
            {
                "id": "no-public-s3",
                "name": "Prevent Public S3 Buckets",
                "severity": "high",
                "description": "S3 buckets should not be publicly accessible",
                "resource_types": ("aws_s3_bucket", "aws_s3_bucket_acl"),
                "check": lambda t, r: not _has_public_acl(r),
            },
            {
                "id": "require-encryption",
                "name": "Require Encryption at Rest",
                "severity": "high",
                "description": "Storage resources should have encryption enabled",
                "resource_types": ("aws_instance", *ENCRYPTION_ATTRIBUTES),
                "check": _is_encrypted,
            },
            {
                "id": "require-tags",
                "name": "Require Resource Tags",
                "severity": "medium",
                "description": "All taggable resources should have required tags",
                "resource_types": ("*",),
                "check": lambda t, r: _has_required_tags(r),
            },
            {
                "id": "no-public-ingress",
                "name": "Prevent Wide-Open Security Groups",
                "severity": "critical",
                "description": "Security groups should not allow ingress from any address",
                "resource_types": (
                    "aws_security_group",
                    "aws_default_security_group",
                    "aws_security_group_rule",
                    "aws_vpc_security_group_ingress_rule",
                ),
                "check": lambda t, r: not _allows_public_ingress(t, r),
            },
            {
                "id": "require-versioning",
                "name": "S3 Bucket Versioning",
                "severity": "medium",
                "description": "S3 buckets should have versioning enabled",
                "resource_types": ("aws_s3_bucket", "aws_s3_bucket_versioning"),
                "check": _has_versioning,
            },
            {
                "id": "no-default-vpc",
                "name": "Avoid Default VPC Usage",
                "severity": "low",
                "description": "Resources should not use default VPC",
                "resource_types": ("aws_*",),
                "check": lambda t, r: "default" not in str(r.get("vpc_id", "")).lower(),
            },
        ]

    def check_plan(self, plan_json: str) -> Dict[str, Any]:
        """
        Check a plan, or the current state, against policies.

        An error while evaluating a policy fails the whole check: a rule that
        could not run must never look like a rule that passed.

        Args:
            plan_json: JSON output from `terraform/tofu show -json`

        Returns:
            Dict with policy check results
        """
        try:
            resources = self._extract_resources(json.loads(plan_json))
            violations = []
            passed = 0

            for resource in resources:
                for policy in self.policies:
                    if not self._applies(policy, resource):
                        continue
                    if policy["check"](resource["type"], resource["values"]):
                        passed += 1
                        continue
                    violations.append(
                        {
                            "policy_id": policy["id"],
                            "policy_name": policy["name"],
                            "severity": policy["severity"],
                            "resource": resource["address"],
                            "description": policy["description"],
                        }
                    )

            return {
                "success": True,
                "total_checks": passed + len(violations),
                "passed": passed,
                "violations": len(violations),
                "violation_details": violations,
            }

        except json.JSONDecodeError:
            return {"success": False, "error": "Invalid JSON plan output"}
        except Exception as e:
            return {"success": False, "error": f"Policy check failed: {str(e)}"}

    def _extract_resources(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract the managed resources to check from plan or state JSON."""
        resources = []
        if "resource_changes" in data or "planned_values" in data:
            for item in data.get("resource_changes") or []:
                change = item.get("change") or {}
                resource = self._resource(item, change.get("after"), change.get("after_unknown"))
                # Replacements have both "create" and "delete" actions.
                resource["pending"] = bool({"create", "update"} & set(change.get("actions") or []))
                resources.append(resource)
        else:
            modules = [(data.get("values") or {}).get("root_module") or {}]
            while modules:
                module = modules.pop()
                modules.extend(module.get("child_modules") or [])
                for item in module.get("resources") or []:
                    if item.get("mode", "managed") == "managed":
                        resources.append(self._resource(item, item.get("values")))

        # Unchanged versioning resources still count, so match before dropping them.
        for address in _separately_versioned_buckets(data, resources):
            for resource in resources:
                if resource["address"] == address:
                    resource["values"] = {**resource["values"], "versioning": [{"enabled": True}]}
        return [resource for resource in resources if resource.get("pending", True)]

    def _resource(self, item: Dict[str, Any], values: Any, unknown: Any = None) -> Dict[str, Any]:
        """Normalize one plan or state resource."""
        resource_type = item.get("type", "")
        values = values or {}
        unknown = unknown if isinstance(unknown, dict) else {}
        return {
            "type": resource_type,
            "address": item.get("address") or f"{resource_type}.{item.get('name', '')}",
            "values": values,
            # Types without tag support have no such attribute, not even a null one.
            # Some providers use a plain list of tags, which cannot hold these keys.
            "taggable": ("tags" in values or "tags" in unknown)
            and isinstance(values.get("tags") or {}, dict),
        }

    def _applies(self, policy: Dict[str, Any], resource: Dict[str, Any]) -> bool:
        """Check if a policy applies to a resource."""
        if policy["id"] == "require-tags" and not resource["taggable"]:
            return False
        return any(
            (
                resource["type"].startswith(pattern[:-1])
                if pattern.endswith("*")
                else resource["type"] == pattern
            )
            for pattern in policy["resource_types"]
        )

    def show_policy_report(self, results: Dict[str, Any]):
        """
        Display policy check results.

        Args:
            results: Policy check results
        """
        if not results.get("success"):
            self.console.print(f"\n[bold red]❌ {escape(str(results.get('error')))}[/bold red]\n")
            return

        total = results.get("total_checks", 0)
        passed = results.get("passed", 0)
        violations = results.get("violations", 0)

        # Summary panel
        if total == 0:
            summary = Panel(
                "[yellow]Nothing was checked: no resources matched a policy.[/yellow]",
                title="Policy Validation Report",
                border_style="yellow",
                box=box.ROUNDED,
            )
        elif violations == 0:
            summary = Panel(
                f"[bold green]✅ All Policy Checks Passed![/bold green]\n\n"
                f"[white]Checks Passed: {passed}/{total}[/white]",
                title="Policy Validation Report",
                border_style="green",
                box=box.ROUNDED,
            )
        else:
            summary = Panel(
                f"[bold yellow]⚠️  Policy Violations Detected[/bold yellow]\n\n"
                f"[white]Passed: {passed}/{total}\n"
                f"Violations: {violations}/{total}[/white]",
                title="Policy Validation Report",
                border_style="yellow",
                box=box.ROUNDED,
            )

        self.console.print()
        self.console.print(summary)
        self.console.print()

        if violations > 0:
            # Violations table
            table = Table(
                title="Policy Violations",
                show_header=True,
                header_style="bold red",
                box=box.ROUNDED,
            )
            table.add_column("Severity", width=10)
            table.add_column("Policy", width=30)
            table.add_column("Resource", width=35)

            severity_colors = {
                "critical": "bold red",
                "high": "red",
                "medium": "yellow",
                "low": "blue",
            }

            for violation in results.get("violation_details", [])[:15]:
                severity = violation["severity"]
                color = severity_colors.get(severity, "white")

                table.add_row(
                    f"[{color}]{severity.upper()}[/{color}]",
                    violation["policy_name"],
                    escape(violation["resource"]),
                )

            self.console.print(table)
            self.console.print()
