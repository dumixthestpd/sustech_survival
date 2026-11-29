"""CLI forwarding and fail-closed behavior for combined file/text submissions."""

from unittest.mock import Mock, patch
import pytest
from click.testing import CliRunner
from sustech_survival.bb.cli import cli


@pytest.mark.parametrize("mode", ["preview", "apply"])
def test_cli_forwards_submission_body_and_comment(mode, tmp_path):
    pdf = tmp_path / "test.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    plan = {
        "assignment_name": "Example",
        "content_id": "123",
        "course_id": "456",
        "action": "create",
        "attempts_so_far": 0,
        "file_name": "test.pdf",
        "size_bytes": len(pdf.read_bytes()),
        "sha256": "a" * 64,
        "text": "body",
        "text_field": "studentSubmission.text",
        "comment": "note",
        "comment_field": "student_commentstext",
    }
    result = Mock()
    result.to_tuple.return_value = (True, "confirmed")
    args = ["submit", mode, "123", str(pdf), "--text", "body", "--comment", "note"]
    if mode == "apply":
        args += ["--expected-sha256", "a" * 64, "--confirm"]
    with patch("sustech_survival.bb.cli.load_session_or_exit"), patch(
        "sustech_survival.bb.submit.preview_submission", return_value=plan
    ) as preview, patch(
        "sustech_survival.bb.submit.apply_submission", return_value=result
    ) as apply:
        response = CliRunner().invoke(cli, args)
    assert response.exit_code == 0, response.output
    call = (preview if mode == "preview" else apply).call_args
    assert call.kwargs["text"] == "body" and call.kwargs["comment"] == "note"
    if mode == "preview":
        apply.assert_not_called()
        assert "same --text / --comment" in response.output


@pytest.mark.parametrize("option", ["--text", "--comment"])
def test_legacy_command_rejects_fields_instead_of_dropping_them(option):
    with patch("sustech_survival.bb.cli.load_session_or_exit") as auth:
        response = CliRunner().invoke(cli, ["submit", "123", "unused.pdf", option, "body"])
    assert response.exit_code == 2
    assert "preview/apply" in response.output
    auth.assert_not_called()
