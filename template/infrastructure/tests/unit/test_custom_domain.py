from functools import partial

import pytest
from faker import Faker
from infrastructure.custom_domain import get_custom_domain


class TestGetCustomDomain:
    """Tests for get_custom_domain directly.

    Only a deployed stack exposes what it decides.
    """

    @pytest.fixture(autouse=True)
    def _setup(self, faker: Faker) -> None:
        self.faker = faker
        self.domain_name_without_www = faker.domain_name()
        self.www_domain_name = f"www.{self.domain_name_without_www}"
        self.get_custom_domain = partial(
            get_custom_domain,
            app_domain_name=faker.random_element([self.www_domain_name, self.domain_name_without_www]),
            redirect_bare_domain_to_app_domain=False,
            attach_production_acm_cert=faker.boolean(),
            attach_staging_acm_cert=faker.boolean(),
            use_staging_custom_domain=faker.boolean(),
        )

    @pytest.mark.parametrize("env", [pytest.param("staging", id="full-name"), pytest.param("stag", id="short-name")])
    def test_When_staging_does_not_use_a_custom_domain__Then_there_is_none(self, env: str) -> None:
        domain = self.get_custom_domain(env=env, use_staging_custom_domain=False)

        assert domain is None

    def test_When_neither_staging_nor_production__Then_there_is_none(self) -> None:
        domain = self.get_custom_domain(env=self.faker.random_element(["dev", "modl", "test"]))

        assert domain is None

    @pytest.mark.parametrize("env", [pytest.param("production", id="full-name"), pytest.param("prod", id="short-name")])
    def test_When_production__Then_the_app_domain_is_served_with_a_wildcard_certificate(self, env: str) -> None:
        domain = self.get_custom_domain(env=env, app_domain_name=self.www_domain_name)

        assert domain is not None
        assert domain.app_hostname == self.www_domain_name
        assert domain.certificate_domain_name == f"*.{self.domain_name_without_www}"

    def test_When_staging_uses_a_custom_domain_for_an_app_domain_without_www__Then_the_hostname_is_under_the_app_domain(
        self,
    ) -> None:
        domain = self.get_custom_domain(
            env="staging", app_domain_name=self.domain_name_without_www, use_staging_custom_domain=True
        )

        assert domain is not None
        assert domain.app_hostname == f"staging.{self.domain_name_without_www}"

    def test_When_staging_uses_a_custom_domain_for_a_www_app_domain__Then_staging_takes_the_place_of_www_in_the_hostname_and_certificate(
        self,
    ) -> None:
        domain = self.get_custom_domain(
            env="staging", app_domain_name=self.www_domain_name, use_staging_custom_domain=True
        )

        assert domain is not None
        assert domain.app_hostname == f"staging.{self.domain_name_without_www}"
        assert domain.certificate_domain_name == f"staging.{self.domain_name_without_www}"

    @pytest.mark.parametrize(
        "is_issued", [pytest.param(True, id="issued"), pytest.param(False, id="pending-validation")]
    )
    def test_When_production__Then_its_certificate_is_attached_only_once_issued(self, is_issued: bool) -> None:
        domain = self.get_custom_domain(
            env="prod", attach_production_acm_cert=is_issued, attach_staging_acm_cert=not is_issued
        )

        assert domain is not None
        assert domain.is_certificate_ready_to_attach is is_issued

    @pytest.mark.parametrize(
        "is_issued", [pytest.param(True, id="issued"), pytest.param(False, id="pending-validation")]
    )
    def test_When_staging_uses_a_custom_domain__Then_its_certificate_is_attached_only_once_issued(
        self, is_issued: bool
    ) -> None:
        domain = self.get_custom_domain(
            env="staging",
            use_staging_custom_domain=True,
            attach_staging_acm_cert=is_issued,
            attach_production_acm_cert=not is_issued,
        )

        assert domain is not None
        assert domain.is_certificate_ready_to_attach is is_issued

    def test_When_production_redirects_its_bare_domain__Then_its_certificate_also_covers_the_bare_domain(
        self,
    ) -> None:
        domain = self.get_custom_domain(
            env="prod", app_domain_name=self.www_domain_name, redirect_bare_domain_to_app_domain=True
        )

        assert domain is not None
        assert domain.bare_domain_to_redirect == self.domain_name_without_www
        assert domain.certificate_subject_alternative_names == [self.domain_name_without_www]

    def test_When_production_does_not_redirect_its_bare_domain__Then_its_certificate_only_covers_the_wildcard(
        self,
    ) -> None:
        domain = self.get_custom_domain(
            env="prod", app_domain_name=self.www_domain_name, redirect_bare_domain_to_app_domain=False
        )

        assert domain is not None
        assert domain.bare_domain_to_redirect is None
        assert domain.certificate_subject_alternative_names is None

    def test_When_production_serves_an_app_domain_without_www__Then_only_the_app_domain_is_served_and_its_certificate_covers_it(
        self,
    ) -> None:
        domain = self.get_custom_domain(env="prod", app_domain_name=self.domain_name_without_www)

        assert domain is not None
        assert domain.app_hostname == self.domain_name_without_www
        assert domain.bare_domain_to_redirect is None
        assert domain.certificate_subject_alternative_names == [self.domain_name_without_www]

    def test_When_staging_uses_a_custom_domain_and_the_bare_domain_is_redirected__Then_the_bare_domain_is_left_to_production(
        self,
    ) -> None:
        domain = self.get_custom_domain(
            env="staging",
            app_domain_name=self.www_domain_name,
            redirect_bare_domain_to_app_domain=True,
            use_staging_custom_domain=True,
        )

        assert domain is not None
        assert domain.bare_domain_to_redirect is None
        assert domain.certificate_subject_alternative_names is None
