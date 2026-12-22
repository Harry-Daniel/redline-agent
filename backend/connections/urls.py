from django.urls import path
from .views import LinkedInConnectView, LinkedInCallbackView, LinkedInStatusView


urlpatterns = [
    path("linkedin/connect/", LinkedInConnectView.as_view(), name="linkedin-connect"),
    path("linkedin/callback/", LinkedInCallbackView.as_view(), name="linkedin-callback"),
    path("linkedin/status/", LinkedInStatusView.as_view(), name="linkedin-status"),
]