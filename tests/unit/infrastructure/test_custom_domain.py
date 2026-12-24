import importlib.util
from pathlib import Path

import pytest
from faker import Faker

_MODULE_PATH = (
    Path(__file__).resolve().parents[3] / "template" / "infrastructure" / "src" / "infrastructure" / "custom_domain.py"
)
_spec = importlib.util.spec_from_file_location("custom_domain", _MODULE_PATH)
assert _spec is not None
assert _spec.loader is not None
custom_domain = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(custom_domain)


class TestGetCustomDomain:
    """Tests for get_custom_domain directly.

    Only a deployed stack exposes what it decides, and this repository deploys none.
    """

    @pytest.fixture(autouse=True)
    def _setup(self, faker: Faker) -> None:
        self.faker = faker
        self.domain_name_without_www = faker.domain_name()
        self.www_domain_name = f"www.{self.domain_name_without_www}"

    def _get_custom_domain(self, **overrides: object):  # noqa: ANN202 # the module is loaded by path, so its CustomDomain type can't be imported here
        return custom_domain.get_custom_domain(
            **{
                "app_domain_name": self.faker.random_element([self.www_domain_name, self.domain_name_without_www]),
                "redirect_bare_domain_to_app_domain": False,
                "attach_production_acm_cert": self.faker.boolean(),
                "attach_staging_acm_cert": self.faker.boolean(),
                "use_staging_custom_domain": self.faker.boolean(),
                **overrides,
            }
        )

    @pytest.mark.parametrize("env", [pytest.param("staging", id="full-name"), pytest.param("stag", id="short-name")])
    def test_When_staging_does_not_use_a_custom_domain__Then_there_is_none(self, env: str) -> None:
        domain = self._get_custom_domain(env=env, use_staging_custom_domain=False)

        assert domain is None

    def test_When_neither_staging_nor_production__Then_there_is_none(self) -> None:
        domain = self._get_custom_domain(env=self.faker.random_element(["dev", "modl", "test"]))

        assert domain is None

    @pytest.mark.parametrize("env", [pytest.param("production", id="full-name"), pytest.param("prod", id="short-name")])
    def test_When_production__Then_the_app_domain_is_served_with_a_wildcard_certificate(self, env: str) -> None:
        domain = self._get_custom_domain(env=env, app_domain_name=self.www_domain_name)

        assert domain.app_hostname == self.www_domain_name
        assert domain.certificate_domain_name == f"*.{self.domain_name_without_www}"

    def test_When_staging_uses_a_custom_domain_for_an_app_domain_without_www__Then_the_hostname_is_under_the_app_domain(
        self,
    ) -> None:
        domain = self._get_custom_domain(
            env="staging", app_domain_name=self.domain_name_without_www, use_staging_custom_domain=True
        )

        assert domain.app_hostname == f"staging.{self.domain_name_without_www}"

    def test_When_staging_uses_a_custom_domain_for_a_www_app_domain__Then_staging_takes_the_place_of_www_in_the_hostname_and_certificate(
        self,
    ) -> None:
        domain = self._get_custom_domain(
            env="staging", app_domain_name=self.www_domain_name, use_staging_custom_domain=True
        )

        assert domain.app_hostname == f"staging.{self.domain_name_without_www}"
        assert domain.certificate_domain_name == f"staging.{self.domain_name_without_www}"

    @pytest.mark.parametrize(
        "is_issued", [pytest.param(True, id="issued"), pytest.param(False, id="pending-validation")]
    )
    def test_When_production__Then_its_certificate_is_attached_only_once_issued(self, is_issued: bool) -> None:
        domain = self._get_custom_domain(
            env="prod", attach_production_acm_cert=is_issued, attach_staging_acm_cert=not is_issued
        )

        assert domain.is_certificate_ready_to_attach is is_issued

    @pytest.mark.parametrize(
        "is_issued", [pytest.param(True, id="issued"), pytest.param(False, id="pending-validation")]
    )
    def test_When_staging_uses_a_custom_domain__Then_its_certificate_is_attached_only_once_issued(
        self, is_issued: bool
    ) -> None:
        domain = self._get_custom_domain(
            env="staging",
            use_staging_custom_domain=True,
            attach_staging_acm_cert=is_issued,
            attach_production_acm_cert=not is_issued,
        )

        assert domain.is_certificate_ready_to_attach is is_issued

    def test_When_production_redirects_its_bare_domain__Then_its_certificate_also_covers_the_bare_domain(
        self,
    ) -> None:
        domain = self._get_custom_domain(
            env="prod", app_domain_name=self.www_domain_name, redirect_bare_domain_to_app_domain=True
        )

        assert domain.bare_domain_to_redirect == self.domain_name_without_www
        assert domain.certificate_subject_alternative_names == [self.domain_name_without_www]

    def test_When_production_does_not_redirect_its_bare_domain__Then_its_certificate_only_covers_the_wildcard(
        self,
    ) -> None:
        domain = self._get_custom_domain(
            env="prod", app_domain_name=self.www_domain_name, redirect_bare_domain_to_app_domain=False
        )

        assert domain.bare_domain_to_redirect is None
        assert domain.certificate_subject_alternative_names is None

    def test_When_production_serves_an_app_domain_without_www__Then_only_the_app_domain_is_served_and_its_certificate_covers_it(
        self,
    ) -> None:
        domain = self._get_custom_domain(env="prod", app_domain_name=self.domain_name_without_www)

        assert domain.app_hostname == self.domain_name_without_www
        assert domain.bare_domain_to_redirect is None
        assert domain.certificate_subject_alternative_names == [self.domain_name_without_www]

    def test_When_staging_uses_a_custom_domain_and_the_bare_domain_is_redirected__Then_the_bare_domain_is_left_to_production(
        self,
    ) -> None:
        domain = self._get_custom_domain(
            env="staging",
            app_domain_name=self.www_domain_name,
            redirect_bare_domain_to_app_domain=True,
            use_staging_custom_domain=True,
        )

        assert domain.bare_domain_to_redirect is None
        assert domain.certificate_subject_alternative_names is None
