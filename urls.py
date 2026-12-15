from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .forms import LoginForm

app_name = "studio"
urlpatterns = [
    path("login/", LoginView.as_view(template_name="studio/login.html",
         authentication_form=LoginForm, next_page="studio:home"), name="login"),
    path("logout/", LogoutView.as_view(next_page="studio:login"), name="logout"),
    path("", views.dashboard, name="home"),
    path("<slug:section>/", views.dashboard, name="section"),
    path("<slug:section>/new/", views.dashboard, {"action": "new"}, name="new"),
    path("<slug:section>/<int:pk>/", views.dashboard, {"action": "edit"}, name="edit"),
    path("<slug:section>/<int:pk>/delete/", views.dashboard, {"action": "delete"}, name="delete"),
]
