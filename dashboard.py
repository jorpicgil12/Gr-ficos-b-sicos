"""Dashboard web para el seguimiento del plan cuantitativo."""
import datetime as dt
import pandas as pd
import streamlit as st
import yaml
import planner as pl

st.set_page_config(page_title="Plan cuantitativo", page_icon="📚", layout="wide")
LOG = pl.ROOT / "progress.csv"
STATUS = pl.ROOT / "status.csv"
COLS = ["date", "topic", "hours", "score", "tipo"]
TRACKS = {"mat": "Matemáticas", "est": "Estadística", "prog": "Programación"}
COLORS = {"blanco": "⬜ Blanco", "amarillo": "🟨 Amarillo", "verde": "🟩 Verde"}
REVIEW_DAYS = [7, 30, 90]
cfg, curriculum = pl.load()
today = dt.date.today()
topics = pd.DataFrame(curriculum).set_index("id")

def read_log():
    if LOG.exists() and LOG.stat().st_size:
        df = pd.read_csv(LOG)
    else:
        df = pd.DataFrame(columns=COLS)
    if len(df):
        df["date"] = pd.to_datetime(df["date"]).dt.date
        df["hours"] = pd.to_numeric(df["hours"], errors="coerce").fillna(0)
        df["score"] = pd.to_numeric(df["score"], errors="coerce")
    return df

if not (pl.ROOT / "baseline.csv").exists() or not (pl.ROOT / "schedule.csv").exists():
    pl.run()
log = read_log()
study = log[log["tipo"].fillna("estudio") == "estudio"].copy() if len(log) else log.copy()
schedule = pd.read_csv(pl.ROOT / "schedule.csv", parse_dates=["date"])
baseline = pd.read_csv(pl.ROOT / "baseline.csv", parse_dates=["date"])

topics["logged"] = study.groupby("topic")["hours"].sum().reindex(topics.index).fillna(0)
topics["status"] = [
    "Completado" if h >= target else "En curso" if h > 0 else "Pendiente"
    for h, target in zip(topics.logged, topics.hours)
]
topics["planned_end"] = schedule.groupby("topic")["date"].max().reindex(topics.index)
topics["avg_score"] = log.groupby("topic")["score"].mean().reindex(topics.index).round(1) if len(log) else float("nan")

st.title("📚 Plan cuantitativo")
st.caption("Seguimiento de matemáticas, estadística y programación para la preparación del máster de Economía.")
tab_progress, tab_plan, tab_topics, tab_books = st.tabs(["Progreso", "Plan", "Temas", "Bibliografía"])

with st.sidebar:
    st.header("Registrar sesión")
    with st.form("session_form", clear_on_submit=True):
        session_date = st.date_input("Fecha", today, format="DD/MM/YYYY")
        topic_id = st.selectbox("Tema", topics.index.tolist(),
                                format_func=lambda key: f"{key} · {topics.loc[key, 'name']}")
        hours = st.number_input("Horas", min_value=0.25, max_value=12.0, value=1.0, step=0.25)
        kind = st.radio("Tipo", ["estudio", "repaso"], horizontal=True)
        has_score = st.checkbox("Añadir nota de autotest")
        score = st.number_input("Nota (0–10)", min_value=0.0, max_value=10.0, value=7.0, step=0.5) if has_score else None
        save = st.form_submit_button("Guardar sesión", type="primary", use_container_width=True)
        if save:
            row = pd.DataFrame([[session_date, topic_id, hours, score, kind]], columns=COLS)
            row.to_csv(LOG, mode="a", header=not (LOG.exists() and LOG.stat().st_size), index=False)
            pl.run()
            st.success("Sesión guardada.")
            st.rerun()
    if st.button("Replanificar desde hoy", use_container_width=True):
        pl.run()
        st.rerun()
    st.caption("El plan se recalcula al registrar sesiones o replanificar.")

with tab_progress:
    total = float(study["hours"].sum()) if len(study) else 0
    due_plan = float(baseline.loc[baseline.date.dt.date <= today, "minutes"].sum() / 60)
    core = topics[topics.tier == "core"]
    core_pct = float(core.logged.clip(upper=core.hours).sum() / core.hours.sum()) if len(core) else 0
    next_up = schedule[schedule.date.dt.date >= today].head(1)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Horas registradas", f"{total:.1f} h", f"{total-due_plan:+.1f} h frente al plan")
    c2.metric("Núcleo cubierto", f"{core_pct:.0%}")
    c3.metric("Temas completados", f"{(topics.status == 'Completado').sum()} / {len(topics)}")
    c4.metric("Próxima sesión", next_up.date.iloc[0].strftime("%d/%m/%Y") if len(next_up) else "—")
    cols = st.columns(3)
    for col, (key, label) in zip(cols, TRACKS.items()):
        group = topics[topics.track == key]
        pct = float(group.logged.clip(upper=group.hours).sum() / group.hours.sum()) if len(group) else 0
        col.progress(pct, text=f"{label}: {pct:.0%}")
    st.subheader("Horas por semana: plan frente a realidad")
    base_week = baseline.assign(week=baseline.date.dt.to_period("W").dt.start_time).groupby("week")["minutes"].sum()/60
    real_week = study.assign(week=pd.to_datetime(study.date).dt.to_period("W").dt.start_time).groupby("week")["hours"].sum() if len(study) else pd.Series(dtype=float)
    weekly = pd.concat([base_week.rename("Plan"), real_week.rename("Real")], axis=1).fillna(0).rename_axis("Semana").reset_index()
    # Tabla semanal sin st.bar_chart: evita cargar Altair en tiempo de ejecución.
    weekly["Semana"] = weekly["Semana"].dt.strftime("%d/%m/%Y")
    st.dataframe(weekly[["Semana", "Plan", "Real"]].round(1),
                 hide_index=True, use_container_width=True)
    if len(weekly):
        last_week = weekly.iloc[-1]
        st.caption(
            f"Última semana del plan mostrado: {last_week['Plan']:.1f} h planificadas "
            f"y {last_week['Real']:.1f} h registradas."
        )
    st.subheader("Repasos pendientes (próximos 14 días)")
    review_rows = []
    completed = topics[topics.status == "Completado"]
    for key, row in completed.iterrows():
        entries = study[study.topic == key].sort_values("date")
        finished = entries.loc[entries.hours.cumsum() >= row.hours, "date"]
        if finished.empty:
            continue
        n = int(((log.topic == key) & (log.tipo == "repaso")).sum())
        if n < len(REVIEW_DAYS):
            due = finished.iloc[0] + dt.timedelta(days=REVIEW_DAYS[n])
            if today <= due <= today + dt.timedelta(days=14):
                review_rows.append({"Tema": f"{key} · {row['name']}", "Repaso": n+1, "Fecha": due.strftime("%d/%m/%Y")})
    st.dataframe(pd.DataFrame(review_rows, columns=["Tema", "Repaso", "Fecha"]), hide_index=True, use_container_width=True)

with tab_plan:
    st.subheader("Próximas 20 sesiones")
    upcoming = schedule[schedule.date.dt.date >= today].head(20).copy()
    upcoming["Fecha"] = upcoming.date.dt.strftime("%d/%m/%Y")
    st.dataframe(upcoming[["Fecha", "topic", "name", "minutes"]].rename(
        columns={"topic":"ID", "name":"Tema", "minutes":"Minutos"}), hide_index=True, use_container_width=True)
    st.download_button("Descargar calendario (.ics)", (pl.ROOT / "schedule.ics").read_bytes(),
                       file_name="plan-cuantitativo.ics", mime="text/calendar")

with tab_topics:
    st.caption("Filtra por asignatura, subgrupo y color. El color se puede editar directamente en la tabla.")
    groups = cfg.get("groups", {})
    topics["group"] = [f"{key.split('.')[0]} · {groups.get(key.split('.')[0], key.split('.')[0])}" for key in topics.index]
    a, b, c = st.columns(3)
    area_filter = a.multiselect("Asignatura", list(TRACKS.values()))
    selected_tracks = [k for k, v in TRACKS.items() if not area_filter or v in area_filter]
    group_filter = b.multiselect("Subgrupo", sorted(topics[topics.track.isin(selected_tracks)]["group"].unique()))
    color_filter = c.multiselect("Color", list(COLORS.values()))
    saved = {}
    if STATUS.exists() and STATUS.stat().st_size:
        saved = pd.read_csv(STATUS).set_index("topic")["color"].to_dict()
    view = topics[topics.track.isin(selected_tracks)].copy()
    if group_filter:
        view = view[view.group.isin(group_filter)]
    view["color"] = [COLORS.get(saved.get(key, "blanco"), COLORS["blanco"]) for key in view.index]
    if color_filter:
        view = view[view.color.isin(color_filter)]
    view["ID"] = view.index
    view["Tema"] = view["name"]
    view["Estado"] = view["status"]
    view["Horas registradas"] = view["logged"].round(1)
    view["Horas previstas"] = view["hours"]
    view["Bibliografía"] = view["resource"]
    edited = st.data_editor(view[["color","ID","Tema","Estado","Horas registradas","Horas previstas","Bibliografía"]],
        hide_index=True, use_container_width=True, disabled=["ID","Tema","Estado","Horas registradas","Horas previstas","Bibliografía"],
        column_config={"color": st.column_config.SelectboxColumn("Color", options=list(COLORS.values()), required=True)})
    changed = edited[edited.color != view["color"]]
    if len(changed):
        inverse = {v:k for k,v in COLORS.items()}
        saved.update({key: inverse[value] for key, value in zip(changed.ID, changed.color)})
        pd.DataFrame({"topic": list(saved), "color": list(saved.values())}).to_csv(STATUS, index=False)
        st.rerun()

with tab_books:
    resources = yaml.safe_load((pl.ROOT / "resources.yaml").read_text(encoding="utf-8"))
    for area, label in TRACKS.items():
        st.subheader(label)
        for subject in [s for s in resources["asignaturas"] if s["area"] == area]:
            rows = []
            for book in subject["libros"]:
                key = book.get("key")
                used = topics[topics.resource.str.contains(key, regex=False, na=False)] if key else topics.iloc[0:0]
                rows.append({"Libro":book["titulo"], "Autor":book["autor"], "Rol":book["rol"],
                             "Temas":", ".join(used.index) or "—", "Horas previstas":float(used.hours.sum()),
                             "Progreso":float(used.logged.clip(upper=used.hours).sum()/used.hours.sum()) if len(used) else 0,
                             "Enlace":book.get("url")})
            st.markdown(f"**{subject['nombre']}**")
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True,
                column_config={"Progreso":st.column_config.ProgressColumn("Progreso",min_value=0,max_value=1,format="percent"),
                               "Enlace":st.column_config.LinkColumn("Enlace")})
    st.subheader("Sin bibliografía asignada")
    st.markdown("\n".join(f"- {item}" for item in resources["huecos"]))
