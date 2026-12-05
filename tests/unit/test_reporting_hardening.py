"""Regression tests for diskbench.utils.reporting hardening (Wave 56)."""

import pytest

from diskbench.utils import reporting


class TestDecodeReportHardening:
    @pytest.mark.parametrize("bad_content", [None, 123, ["{}"], {"jobs": []}])
    def test_decode_report_rejects_non_string_or_bytes_with_value_error(self, bad_content):
        with pytest.raises(ValueError, match="str or bytes"):
            reporting.decode_report(bad_content)

    def test_decode_report_rejects_oversized_payload(self):
        oversized = "{" + (" " * (16 * 1024 * 1024)) + "}"
        with pytest.raises(ValueError, match="maximum allowed size"):
            reporting.decode_report(oversized)

    @pytest.mark.parametrize("non_object_json", ["[]", "null", "123", '"ok"', "true"])
    def test_decode_report_rejects_non_object_json_root(self, non_object_json):
        with pytest.raises(ValueError, match="JSON object"):
            reporting.decode_report(non_object_json)


class TestReportTargetHardening:
    @pytest.mark.parametrize("bad_output", [None, 123, b"report.json"])
    def test_report_target_rejects_non_pathlike_output_with_value_error(self, bad_output):
        with pytest.raises(ValueError, match="path-like"):
            reporting.report_target(bad_output)

    @pytest.mark.parametrize("blank_output", ["", "   ", "\t\n"])
    def test_report_target_rejects_empty_or_whitespace_output(self, blank_output):
        with pytest.raises(ValueError, match="must not be empty"):
            reporting.report_target(blank_output)

    def test_report_target_tolerates_nonexistent_config_file(self, tmp_path):
        existing = tmp_path / "report.json"
        existing.write_text("{}", encoding="utf-8")
        missing_cfg = tmp_path / "deleted.fio"
        resolved = reporting.report_target(existing, config_file=missing_cfg)
        assert resolved == existing.resolve()


class TestSaveResultsHardening:
    @pytest.mark.parametrize("bad_result", [None, [1, 2], "ok", 42, True])
    def test_save_results_rejects_non_dict_result_without_overwriting_existing_report(self, tmp_path, bad_result):
        output = tmp_path / "report.json"
        output.write_text('{"previous": true}', encoding="utf-8")
        with pytest.raises(ValueError, match="JSON object"):
            reporting.save_results(output, bad_result)
        assert output.read_text(encoding="utf-8") == '{"previous": true}'
        assert list(tmp_path.iterdir()) == [output]
