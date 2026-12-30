"""Tests for the HCL scanner and the checks that rely on it."""

import pytest

from infra_guide.hcl import attribute_names, find_blocks, has_remote_backend
from infra_guide.project_inspector import ProjectInspector
from infra_guide.validators import PreFlightValidator

TRICKY = r"""
# variable "commented" {}
// variable "slashed" {}
/* variable "block" {}
variable "block2" {} */
locals {
  a = "variable \"quoted\" {"
  b = "${lookup({ "k" = "}" }, "k")} $${ {"
  c = <<-EOT
    variable "heredoc" {}
    { unbalanced "
  EOT
}
variable "real" {
  type        = object({ default = string })
  description = "default = 1 # not a default"
  validation {
    condition = var.real == null
  }
}
variable "one_line" { default = "}" }
variable bare {}
"""


def test_find_blocks_ignores_comments_strings_and_heredocs():
    assert [label for label, _ in find_blocks(TRICKY, "variable")] == ["real", "one_line", "bare"]


def test_attribute_names_only_sees_the_top_level():
    bodies = dict(find_blocks(TRICKY, "variable"))
    assert attribute_names(bodies["real"]) == {"type", "description"}
    assert attribute_names(bodies["one_line"]) == {"default"}
    assert attribute_names('a = 1\nm = {\n  b = 2\n}\nl = [\n  "c = 3"\n]\n') == {"a", "m", "l"}


@pytest.mark.parametrize("text", ["", "variable \"x\" {", '"', "/*", "<<EOT\n", "}}}", '"${', "\\"])
def test_incomplete_input_does_not_crash(text):
    find_blocks(text, "variable")
    attribute_names(text)


@pytest.mark.parametrize(
    "text, expected",
    [
        ('terraform {\n  backend "s3" {\n  }\n}', True),
        ('terraform {\n  cloud {\n  }\n}', True),
        ('# terraform { backend "s3" {} }', False),
        ('terraform {\n  # backend "s3" {}\n}', False),
        ('resource "aws_lb" "backend" {\n  name = "backend"\n}', False),
    ],
)
def test_backend_detection(tmp_path, monkeypatch, text, expected):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "main.tf").write_text(text)
    assert has_remote_backend(text) is expected
    status = PreFlightValidator("tofu")._check_backend_config()["status"]
    assert status == ("pass" if expected else "warning")
    assert ProjectInspector("no-such-tool").inspect()["backend_configured"] is expected


def test_required_variables(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TF_VAR_from_env", "1")
    names = ["from_env", "from_tfvars", "from_auto", "from_json", "other_file", "unset"]
    config = "".join(f'variable "{name}" {{}}\n' for name in names)
    (tmp_path / "main.tf").write_text(config + 'variable "optional" {\n  default = null\n}\n')
    (tmp_path / "terraform.tfvars").write_text('from_tfvars = "x"\n# unset = 1\n')
    (tmp_path / "a.auto.tfvars").write_text("from_auto = 1\n")
    (tmp_path / "b.auto.tfvars.json").write_text('{"from_json": 1}')
    (tmp_path / "prod.tfvars").write_text("other_file = 1\n")
    validator = PreFlightValidator("tofu")

    result = validator._check_required_variables()
    assert result["status"] == "warning"
    assert "Not set: other_file, unset (" in result["message"]

    monkeypatch.setenv("TF_VAR_unset", "1")
    monkeypatch.setenv("TF_VAR_other_file", "1")
    assert validator._check_required_variables()["status"] == "pass"


def test_unreadable_variable_file_is_not_reported_as_set(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "main.tf").write_text('variable "x" {}\n')
    (tmp_path / "terraform.tfvars.json").write_text("{broken")
    assert PreFlightValidator("tofu")._check_required_variables()["status"] == "warning"
