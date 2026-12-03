from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("kayit/", views.signup, name="signup"),
    path("giris/", views.LoginView.as_view(), name="login"),
    path("cikis/", views.LogoutView.as_view(), name="logout"),
    path("u/<str:username>/", views.profile, name="profile"),
]
