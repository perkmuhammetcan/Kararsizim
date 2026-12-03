"""Django'nun createsuperuser komutu; çevrilmemiş "That ... is already taken" mesajı Türkçe."""

from django.contrib.auth.management.commands import createsuperuser


class Command(createsuperuser.Command):
    def _validate_username(self, username, verbose_field_name, database):
        error = super()._validate_username(username, verbose_field_name, database)
        if error and error.startswith("Error: That "):
            return f"Hata: Bu {verbose_field_name} zaten kayıtlı. Başka bir {verbose_field_name} dener misin?"
        return error
