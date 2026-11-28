# Google Maps Reviews AI Bot

Bot en Python (FastAPI) integrado con Google Business Profile API y OpenAI para generar borradores de respuesta y publicarlos tras aprobación, con deduplicación en SQLite.

## Endpoints
- POST /reviews/sync-and-reply: consulta todas las páginas de reseñas y crea borradores; requiere X-Api-Secret.
- POST /reviews/draft: genera un borrador privado; requiere X-Api-Secret.

- POST /reviews/{review_id}/publish: publica un borrador aprobado; requiere X-Api-Secret.
- La publicación automática está desactivada; AUTO_PUBLISH_REPLIES=true la habilita.
## Instalación y uso
```bash
uv sync
cp .env.example .env
# Coloca token.json de Google OAuth2 (scope business.manage) y configura OPENAI_API_KEY
uv run uvicorn app:app --reload --port 8002
```

## Pruebas automatizadas
```bash
uv run pytest
```

## Seguridad y aprobación

API_SECRET es obligatorio para sincronizar reseñas y publicar borradores. La sincronización crea borradores y no publica respuestas por defecto. Publica una respuesta aprobada con POST /reviews/{review_id}/publish y el encabezado X-Api-Secret. AUTO_PUBLISH_REPLIES=true activa expresamente la publicación automática.

