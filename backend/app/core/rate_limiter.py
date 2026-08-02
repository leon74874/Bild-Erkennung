"""
Gemeinsame slowapi-Limiter-Instanz.

Die Instanz wird sowohl in main.py (zur Registrierung bei der FastAPI-App
und des Exception-Handlers) als auch in den Routen (zur Dekoration
einzelner Endpunkte mit @limiter.limit(...)) benötigt. Um einen
zirkulären Import zwischen main.py und den Routen-Modulen zu vermeiden,
lebt die Instanz in einem eigenen, abhängigkeitsfreien Modul.
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

# key_func=get_remote_address: Rate-Limiting erfolgt pro Client-IP-Adresse.
# Hinweis: In einem Multi-Instanz-Deployment (mehrere Backend-Container)
# müsste ein gemeinsamer Speicher (z.B. Redis) via storage_uri konfiguriert
# werden, da der Standard-Speicher In-Memory und damit pro Prozess ist.
limiter = Limiter(key_func=get_remote_address)
