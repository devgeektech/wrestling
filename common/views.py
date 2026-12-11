from django.shortcuts import redirect
from django.views.generic import TemplateView


def _request_host(request) -> str:
    return request.get_host().split(":")[0].lower()


def _is_api_host(request) -> bool:
    return _request_host(request).startswith("api.")


class LandingPageView(TemplateView):
    """Marketing home — canonical on visionquestsync.com."""

    template_name = "marketing/landing.html"

    def dispatch(self, request, *args, **kwargs):
        if _is_api_host(request):
            return redirect("https://visionquestsync.com/", permanent=True)
        return super().dispatch(request, *args, **kwargs)


class PrivacyPolicyView(TemplateView):
    """Privacy Policy — canonical on visionquestsync.com/privacy/."""

    template_name = "marketing/privacy.html"

    def dispatch(self, request, *args, **kwargs):
        if _is_api_host(request):
            return redirect("https://visionquestsync.com/privacy/", permanent=True)
        return super().dispatch(request, *args, **kwargs)


class TermsOfServiceView(TemplateView):
    """Terms — canonical on visionquestsync.com/terms/."""

    template_name = "marketing/terms.html"

    def dispatch(self, request, *args, **kwargs):
        if _is_api_host(request):
            return redirect("https://visionquestsync.com/terms/", permanent=True)
        return super().dispatch(request, *args, **kwargs)
