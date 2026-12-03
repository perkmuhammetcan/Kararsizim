from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailOrUsernameBackend(ModelBackend):
    """Girilen değer '@' içeriyorsa e-posta, içermiyorsa kullanıcı adı (harf duyarsız) olarak arar."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        identifier = username if username is not None else kwargs.get(UserModel.USERNAME_FIELD)
        if identifier is None or password is None:
            return None

        identifier = identifier.strip()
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
