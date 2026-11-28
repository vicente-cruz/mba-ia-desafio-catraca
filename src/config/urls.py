"""URLs raiz. Cada app de feature expõe `urls.py`; ele é incluído automaticamente se existir.
O fallback da home só atende `/` quando nenhuma feature (storefront) a reivindicou."""
from importlib.util import find_spec

from django.conf import settings
from django.urls import include, path

from common import views as common_views

urlpatterns = [path("healthz", common_views.healthz, name="healthz")]
for _app in settings.FEATURE_APPS:
    if _app in settings.INSTALLED_APPS and find_spec(f"{_app}.urls"):
        urlpatterns.append(path("", include(f"{_app}.urls")))
urlpatterns.append(path("", common_views.fallback_home, name="fallback-home"))
