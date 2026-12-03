from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

from . import throttle


class EmailOrUsernameBackend(ModelBackend):
    """Girilen değer '@' içeriyorsa e-posta, içermiyorsa kullanıcı adı (harf duyarsız) olarak arar."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        identifier = username if username is not None else kwargs.get(UserModel.USERNAME_FIELD)
        if identifier is None or password is None:
            return None

        identifier = identifier.strip()
        # Kaba kuvvet koruması: kilitliyse parolaya hiç bakma (admin girişi de bu yoldan geçer).
        if throttle.login_locked(request, identifier):
            return None

        user = self._authenticate(identifier, password)
        if user is None:
            throttle.record_login_failure(request, identifier)
        else:
            throttle.clear_login_failures(identifier)
        return user

    def _authenticate(self, identifier, password):
        UserModel = get_user_model()
        if "@" in identifier:
            lookup = {"email__iexact": identifier}
        else:
            lookup = {"username__iexact": identifier}

        try:
            user = UserModel._default_manager.get(**lookup)
        except UserModel.DoesNotExist:
            # Zamanlama farkıyla kullanıcı varlığı sızmasın diye parola hash'ini yine de çalıştır.
            UserModel().set_password(password)
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
