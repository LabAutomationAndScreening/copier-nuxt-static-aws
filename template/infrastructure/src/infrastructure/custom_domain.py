from pydantic import BaseModel
from pydantic import ConfigDict


class CustomDomain(BaseModel):
    """The domain names a stack is served from, besides the one CloudFront generates for its distribution.

    Production's certificate is for the wildcard `*.<app domain name without www.>`. A wildcard doesn't match the name it
    is built on, so that name is in `certificate_subject_alternative_names` whenever production has to serve it. Any other
    environment's certificate covers only its own hostname, so that its account never holds one valid for production's.
    """

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    app_hostname: str
    is_certificate_ready_to_attach: bool
    bare_domain_to_redirect: str | None
    certificate_domain_name: str
    certificate_subject_alternative_names: list[str] | None


def get_custom_domain(  # noqa: PLR0913 # keyword-only, and all but env are each one answer to a template question
    *,
    env: str,
    app_domain_name: str,
    redirect_bare_domain_to_app_domain: bool,
    attach_production_acm_cert: bool,
    use_staging_custom_domain: bool,
    attach_staging_acm_cert: bool,
) -> CustomDomain | None:
    """Decide which domain names a stack is served from.

    CloudFront allows a domain name on only one distribution across all AWS accounts, so no other environment gets any
    of production's. Returns None when the stack is only served from the domain name CloudFront generates.
    """
    domain_name_without_www = app_domain_name.removeprefix("www.")
    if env.startswith("stag"):
        if not use_staging_custom_domain:
            return None
        staging_hostname = f"staging.{domain_name_without_www}"
        return CustomDomain(
            app_hostname=staging_hostname,
            is_certificate_ready_to_attach=attach_staging_acm_cert,
            bare_domain_to_redirect=None,
            certificate_domain_name=staging_hostname,
            certificate_subject_alternative_names=None,
        )
    if not env.startswith("prod"):
        return None
    bare_domain_to_redirect: str | None = None
    subject_alternative_names: list[str] | None = None  # None rather than [] so stacks without any see no diff
    if redirect_bare_domain_to_app_domain:
        bare_domain_to_redirect = domain_name_without_www
        subject_alternative_names = [domain_name_without_www]
    elif app_domain_name == domain_name_without_www:
        subject_alternative_names = [app_domain_name]
    return CustomDomain(
        app_hostname=app_domain_name,
        is_certificate_ready_to_attach=attach_production_acm_cert,
        bare_domain_to_redirect=bare_domain_to_redirect,
        certificate_domain_name=f"*.{domain_name_without_www}",
        certificate_subject_alternative_names=subject_alternative_names,
    )
