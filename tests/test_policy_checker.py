"""Tests for PolicyChecker."""

import json

import pytest

from infra_guide import cli
from infra_guide.policy_checker import PolicyChecker
from infra_guide.ui import InfraGuideUI


def _plan_json(resource_changes):
    return json.dumps({"resource_changes": resource_changes})


def _change(resource_type, name, after_values, action="create"):
    return {
        "type": resource_type,
        "name": name,
        "change": {"actions": [action], "after": after_values},
        "provider_name": "registry.terraform.io/hashicorp/aws",
    }


# ── basic wiring ──────────────────────────────────────────────────────────────


def test_check_plan_returns_success_structure():
    checker = PolicyChecker()
    result = checker.check_plan(_plan_json([]))
    assert result["success"] is True
    assert result["total_checks"] == 0
    assert result["violations"] == 0


def test_check_plan_invalid_json_returns_failure():
    checker = PolicyChecker()
    result = checker.check_plan("not-json")
    assert result["success"] is False
    assert "error" in result


# ── no-public-s3 policy ───────────────────────────────────────────────────────


def test_public_s3_bucket_triggers_violation():
    checker = PolicyChecker()
    plan = _plan_json([_change("aws_s3_bucket", "assets", {"acl": "public-read"})])
    result = checker.check_plan(plan)
    ids = [v["policy_id"] for v in result["violation_details"]]
    assert "no-public-s3" in ids


def test_private_s3_bucket_passes_no_public_s3_policy():
    checker = PolicyChecker()
    plan = _plan_json([_change("aws_s3_bucket", "logs", {"acl": "private"})])
    result = checker.check_plan(plan)
    ids = [v["policy_id"] for v in result["violation_details"]]
    assert "no-public-s3" not in ids


# ── no-public-ingress policy ──────────────────────────────────────────────────


def test_open_security_group_triggers_violation():
    checker = PolicyChecker()
    plan = _plan_json(
        [
            _change(
                "aws_security_group",
                "wide_open",
                {"ingress": [{"cidr_blocks": ["0.0.0.0/0"], "from_port": 0}]},
            )
        ]
    )
    result = checker.check_plan(plan)
    ids = [v["policy_id"] for v in result["violation_details"]]
    assert "no-public-ingress" in ids


def test_restricted_security_group_passes():
    checker = PolicyChecker()
    plan = _plan_json(
        [
            _change(
                "aws_security_group",
                "office_only",
                {"ingress": [{"cidr_blocks": ["10.0.0.0/8"], "from_port": 443}]},
            )
        ]
    )
    result = checker.check_plan(plan)
    ids = [v["policy_id"] for v in result["violation_details"]]
    assert "no-public-ingress" not in ids


# ── require-tags policy ───────────────────────────────────────────────────────


def test_resource_without_required_tags_triggers_violation():
    checker = PolicyChecker()
    plan = _plan_json([_change("aws_instance", "web", {"tags": {}})])
    result = checker.check_plan(plan)
    ids = [v["policy_id"] for v in result["violation_details"]]
    assert "require-tags" in ids


def test_resource_with_required_tags_passes():
    checker = PolicyChecker()
    plan = _plan_json(
        [
            _change(
                "aws_instance",
                "web",
                {"tags": {"Environment": "prod", "Owner": "platform"}},
            )
        ]
    )
    result = checker.check_plan(plan)
    ids = [v["policy_id"] for v in result["violation_details"]]
    assert "require-tags" not in ids


# ── update actions are also checked ──────────────────────────────────────────


def test_update_actions_are_checked():
    checker = PolicyChecker()
    plan = _plan_json(
        [_change("aws_s3_bucket", "logs", {"acl": "public-read-write"}, action="update")]
    )
    result = checker.check_plan(plan)
    ids = [v["policy_id"] for v in result["violation_details"]]
    assert "no-public-s3" in ids


# ── delete actions are skipped ────────────────────────────────────────────────


def test_delete_actions_are_not_checked():
    checker = PolicyChecker()
    plan = _plan_json(
        [_change("aws_s3_bucket", "old", {"acl": "public-read"}, action="delete")]
    )
    result = checker.check_plan(plan)
    assert result["total_checks"] == 0


# ── violation severity ────────────────────────────────────────────────────────


def test_open_sg_violation_is_critical():
    checker = PolicyChecker()
    plan = _plan_json(
        [
            _change(
                "aws_security_group",
                "wide",
                {"ingress": [{"cidr_blocks": ["0.0.0.0/0"]}]},
            )
        ]
    )
    result = checker.check_plan(plan)
    sg_violations = [v for v in result["violation_details"] if v["policy_id"] == "no-public-ingress"]
    assert sg_violations[0]["severity"] == "critical"


# ── regressions: cases that used to pass silently ─────────────────────────────


def _ids(resource_type, after, actions=("create",), after_unknown=None):
    change = {"actions": list(actions), "after": after, "after_unknown": after_unknown or {}}
    plan = _plan_json([{"type": resource_type, "name": "x", "change": change}])
    result = PolicyChecker().check_plan(plan)
    assert result["success"] is True
    return {v["policy_id"] for v in result["violation_details"]}


@pytest.mark.parametrize("actions", [("delete", "create"), ("create", "delete")])
def test_replaced_resources_are_checked(actions):
    assert "no-public-s3" in _ids("aws_s3_bucket", {"acl": "public-read"}, actions)


@pytest.mark.parametrize(
    "resource_type, after",
    [
        ("aws_security_group", {"ingress": [{"cidr_blocks": ["10.0.0.0/8", "0.0.0.0/0"]}]}),
        ("aws_security_group", {"ingress": [{"cidr_blocks": None, "ipv6_cidr_blocks": ["::/0"]}]}),
        ("aws_security_group_rule", {"type": "ingress", "cidr_blocks": ["0.0.0.0/0"]}),
        ("aws_vpc_security_group_ingress_rule", {"cidr_ipv4": "0.0.0.0/0"}),
        ("aws_vpc_security_group_ingress_rule", {"cidr_ipv4": None, "cidr_ipv6": "::/0"}),
    ],
)
def test_open_ingress_variants_are_flagged(resource_type, after):
    assert "no-public-ingress" in _ids(resource_type, after)


def test_open_egress_rule_is_allowed():
    after = {"type": "egress", "cidr_blocks": ["0.0.0.0/0"]}
    assert "no-public-ingress" not in _ids("aws_security_group_rule", after)


def test_null_and_unknown_tags_are_flagged():
    assert "require-tags" in _ids("aws_vpc", {"tags": None})
    assert "require-tags" in _ids("aws_vpc", {}, after_unknown={"tags": True})


def test_provider_default_tags_count():
    after = {"tags": None, "tags_all": {"Environment": "prod", "Owner": "platform"}}
    assert "require-tags" not in _ids("aws_vpc", after)


@pytest.mark.parametrize("after", [{}, {"tags": ["web"]}])
def test_types_without_key_value_tags_are_not_flagged(after):
    assert "require-tags" not in _ids("digitalocean_droplet", after)


@pytest.mark.parametrize("enabled, flagged", [(True, False), (False, True)])
def test_versioning_block_list(enabled, flagged):
    ids = _ids("aws_s3_bucket", {"acl": None, "versioning": [{"enabled": enabled}]})
    assert ("require-versioning" in ids) is flagged


@pytest.mark.parametrize("status, flagged", [("Enabled", False), ("Suspended", True)])
def test_versioning_resource(status, flagged):
    after = {"versioning_configuration": [{"status": status}]}
    assert ("require-versioning" in _ids("aws_s3_bucket_versioning", after)) is flagged


@pytest.mark.parametrize(
    "resource_type, after, flagged",
    [
        ("aws_iam_role", {}, False),
        ("aws_ebs_volume", {"encrypted": True}, False),
        ("aws_ebs_volume", {"encrypted": False, "kms_key_id": None}, True),
        ("aws_db_instance", {"storage_encrypted": True}, False),
        ("aws_db_instance", {"storage_encrypted": None}, True),
        ("aws_instance", {"root_block_device": [{"encrypted": True}]}, False),
        ("aws_instance", {}, True),
        (
            "aws_instance",
            {
                "root_block_device": [{"encrypted": True}],
                "ebs_block_device": [{"encrypted": False}],
            },
            True,
        ),
    ],
)
def test_encryption_applies_to_storage_only(resource_type, after, flagged):
    assert ("require-encryption" in _ids(resource_type, after)) is flagged


def test_state_json_is_checked_including_modules():
    bucket = {"type": "aws_s3_bucket", "name": "b", "values": {"acl": "public-read"}}
    module = {
        "resources": [
            dict(bucket, mode="managed", address="module.m.aws_s3_bucket.b"),
            dict(bucket, mode="data", address="module.m.data.aws_s3_bucket.b"),
        ]
    }
    state = {"values": {"root_module": {"child_modules": [module]}}}
    result = PolicyChecker().check_plan(json.dumps(state))
    assert {v["resource"] for v in result["violation_details"]} == {"module.m.aws_s3_bucket.b"}


def test_policy_evaluation_error_fails_the_check():
    checker = PolicyChecker()
    checker.policies[0]["check"] = lambda t, r: 1 / 0
    result = checker.check_plan(_plan_json([_change("aws_s3_bucket", "b", {})]))
    assert result["success"] is False


# ── CLI exit codes and messages ───────────────────────────────────────────────


class _Runner:
    def __init__(self, success, stdout):
        self.result = {"success": success, "stdout": stdout, "stderr": "boom"}

    def execute_capture(self, command, args):
        return self.result


@pytest.mark.parametrize(
    "success, stdout, plan_file, code, message",
    [
        (True, '{"format_version": "1.0"}', None, 0, "nothing checked"),
        (True, _plan_json([]), "tfplan", 0, "nothing checked"),
        (False, "", None, 1, "Could not read the current state"),
        (False, "", "tfplan", 1, "Could not read plan file"),
        (True, "not-json", "tfplan", 1, "Invalid JSON"),
    ],
)
def test_policy_command_never_claims_a_pass_without_checks(
    capsys, success, stdout, plan_file, code, message
):
    ui = InfraGuideUI("tofu", "v1", no_color=True)
    assert cli._do_policy_check(ui, _Runner(success, stdout), plan_file) == code
    output = capsys.readouterr().out
    assert message in output
    assert "all policy checks passed" not in output
