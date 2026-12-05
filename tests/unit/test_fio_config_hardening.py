"""Regression tests for diskbench.core.fio_config hardening (Wave 53)."""

import pytest

from diskbench.core.fio_config import validate_job_file


class TestFioConfigTypeSurrogateAndBounds:
    @pytest.mark.parametrize("bad_config", [None, b"[job]\nsize=1M", 123, ["[job]\nsize=1M"]])
    def test_rejects_non_string_config(self, bad_config):
        with pytest.raises(ValueError, match="string"):
            validate_job_file(bad_config)

    @pytest.mark.parametrize(
        "surrogate_config",
        [
            "# comment \ud800\n[job]\nsize=1M\n",
            "[job]\n# \udcff\nsize=1M\n",
        ],
    )
    def test_rejects_lone_utf16_surrogates(self, surrogate_config):
        with pytest.raises(ValueError, match="Invalid byte"):
            validate_job_file(surrogate_config)

    def test_rejects_oversized_config_file(self):
        padding = "# " + ("a" * 70_000) + "\n"
        with pytest.raises(ValueError, match="maximum allowed size"):
            validate_job_file(padding + "[job]\nsize=1M\n")

    def test_rejects_excessive_job_sections(self):
        cfg = "\n".join(f"[job_{i}]\nsize=1M" for i in range(65))
        with pytest.raises(ValueError, match="maximum job count"):
            validate_job_file(cfg)

    @pytest.mark.parametrize("bad_numjobs", ["257", "999999999"])
    def test_rejects_excessive_numjobs_fork_bomb(self, bad_numjobs):
        with pytest.raises(ValueError, match="numjobs"):
            validate_job_file(f"[job]\nsize=1M\nnumjobs={bad_numjobs}\n")

    def test_rejects_excessive_total_allocation(self):
        with pytest.raises(ValueError, match="total allocation"):
            validate_job_file("[job]\nsize=99999999999999999999E\n")


class TestFioConfigGlobalSectionHardening:
    @pytest.mark.parametrize("bad_global", ["[GLOBAL]", "[Global]", "[gLoBaL]"])
    def test_rejects_case_variant_global_section(self, bad_global):
        with pytest.raises(ValueError, match="unsafe fio job setting"):
            validate_job_file(f"{bad_global}\nsize=1M\n")

    def test_rejects_duplicate_global_section(self):
        cfg = "[global]\nsize=1M\n[global]\nsize=2M\n[job]\n"
        with pytest.raises(ValueError, match="global"):
            validate_job_file(cfg)

    def test_rejects_global_section_after_job(self):
        cfg = "[job1]\nsize=1M\n[global]\nsize=2M\n[job2]\n"
        with pytest.raises(ValueError, match="global"):
            validate_job_file(cfg)


class TestFioConfigSizeAndOptionValueValidation:
    @pytest.mark.parametrize("bad_size", ["1024ib", "1iB", "512IB"])
    def test_rejects_bare_ib_suffix_without_prefix(self, bad_size):
        with pytest.raises(ValueError, match="positive explicit byte size"):
            validate_job_file(f"[job]\nsize={bad_size}\n")

    @pytest.mark.parametrize(
        "bad_setting",
        [
            "direct=maybe",
            "direct=2",
            "time_based=yes",
            "group_reporting=2",
            "thread=-1",
            "rw=not_a_mode",
            "rw=---",
            "rwmixread=150",
            "rwmixread=-5",
            "rwmixread=abc",
            "iodepth=0",
            "iodepth=999999",
            "iodepth=-1",
            "runtime=0",
            "runtime=-10",
            "runtime=abc",
        ],
    )
    def test_rejects_invalid_option_values(self, bad_setting):
        with pytest.raises(ValueError, match="unsafe fio job setting"):
            validate_job_file(f"[job]\nsize=1M\n{bad_setting}\n")
