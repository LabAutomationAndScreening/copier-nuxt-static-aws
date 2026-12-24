from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class CustomDomain:
    """The domain names a stack is served from, besides the one CloudFront generates for its distribution.

    The certificate always covers `*.<app domain name without www.>`. A wildcard doesn't match the name it is built on,
    so that name is in `certificate_subject_alternative_names` whenever the stack has to serve it.
    """

    app_hostname: str
    is_certificate_ready_to_attach: bool
    bare_domain_to_redirect: str | None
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
        return CustomDomain(
            app_hostname=f"staging.{domain_name_without_www}",
            is_certificate_ready_to_attach=attach_staging_acm_cert,
            bare_domain_to_redirect=None,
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
        certificate_subject_alternative_names=subject_alternative_names,
    )
