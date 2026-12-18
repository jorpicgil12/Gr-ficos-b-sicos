# Plan cuantitativo — versión web

Dashboard Streamlit para seguir la preparación cuantitativa del máster de Economía.

## Publicarlo en Streamlit Community Cloud

1. Sube el contenido de esta carpeta a un repositorio de GitHub (puede ser privado).
2. Entra en https://share.streamlit.io/ e inicia sesión con GitHub.
3. Pulsa **Create app** y selecciona el repositorio, la rama `main` y el archivo `dashboard.py`.
4. En **Advanced settings**, selecciona Python 3.12 y pulsa **Deploy**.
5. Streamlit asignará una URL `*.streamlit.app`. Puedes cambiar el subdominio desde la configuración.

Documentación oficial: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app

## Importante: persistencia de los datos

Esta versión conserva la arquitectura original basada en CSV. En concreto, las sesiones se añaden a
`progress.csv` y los colores de los temas se guardan en `status.csv`.

En tu ordenador esos cambios quedan en disco. En Streamlit Community Cloud, los cambios hechos
a archivos durante la ejecución **no tienen persistencia garantizada**: pueden desaparecer al
reiniciar o volver a desplegar la aplicación. Por tanto, usa esta publicación como prueba visual,
pero no como registro definitivo de tus horas hasta conectar una base de datos persistente
(por ejemplo, Supabase/Postgres). No guardes datos importantes en esta versión cloud todavía.

## Ejecutar localmente

```bash
python -m pip install -r requirements.txt
python -m streamlit run dashboard.py
```

## Estructura

- `dashboard.py`: interfaz del dashboard.
- `planner.py`: planificador y replanificación automática.
- `config.yaml`: fechas, disponibilidad semanal, buffer y reparto por áreas.
- `curriculum.yaml`: temas, horas estimadas, nivel y prerrequisitos.
- `resources.yaml`: bibliografía.
- `progress.csv`: registro de sesiones.
- `baseline.csv`: plan de referencia.
- `schedule.csv` y `schedule.ics`: planificación y calendario exportable.
