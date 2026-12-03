#!/usr/bin/env python
"""Canlı (Supabase) veritabanına karşı yönetim komutu çalıştırır.

.env.production dosyasını yükler ve migration'a uygun Session pooler bağlantısını
(DATABASE_URL_MIGRATE, port 5432) kullanır. Örnekler:

    python manage_prod.py migrate
    python manage_prod.py createsuperuser
    python manage_prod.py showmigrations

.env.production commit'lenmez; içinde canlı veritabanı parolası vardır.
"""

import os
import sys
from pathlib import Path

from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent


def main():
    env_file = BASE_DIR / ".env.production"
    if not env_file.exists():
        sys.exit(".env.production bulunamadı. README'deki 'Canlıya alma' bölümüne bak.")

    values = dotenv_values(env_file)
    migrate_url = values.get("DATABASE_URL_MIGRATE") or values.get("DATABASE_URL")
    if not migrate_url:
        sys.exit(".env.production içinde DATABASE_URL_MIGRATE tanımlı değil.")

    os.environ["DATABASE_URL"] = migrate_url
    os.environ["DJANGO_SECRET_KEY"] = values.get("DJANGO_SECRET_KEY", "")
    os.environ["DJANGO_DEBUG"] = "False"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
